"""Tests for the walking club service.

The tests build the real service with club.app.build() and send requests through the real HTTP
handler, without opening a socket. Each test gets its own DATA_DIR and moves the clock by writing
now.txt. Run them from the repository root with:  python3 -m unittest discover -s tests
"""

import io
import json
import os
import re
import shutil
import socket
import sys
import tempfile
import threading
import unittest
from types import SimpleNamespace

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))

from club.app import build  # noqa: E402
from club.clock import parse_time  # noqa: E402
from club.errors import StartupError  # noqa: E402
from club.web import ClubRequestHandler  # noqa: E402

ORGANISER = "boss@club.test"
START = "2027-05-01T10:00:00Z"          # 11:00 in London (BST)
EARLY = "2027-03-01T08:00:00Z"   # sessions last 90 days, so stay clear of the late dates
LATE = "2027-04-30T12:00:00Z"          # inside the last 24 hours before START
REMINDER_BEFORE = "2027-04-29T07:59:00Z"
REMINDER_TIME = "2027-04-29T08:00:00Z"   # 09:00 London on 29 April, two days before
ALERT_TIME = "2027-05-01T04:00:00Z"      # six hours before START
MESSAGE_KEY = re.compile(r"\b\w+_\w+\b")
LINK_REPLY_TEXT = "If that address belongs to a member of the club, a login link is on its way."


class Site:
    """One running club in a scratch folder, reached through the request handler."""

    def __init__(self, env=None, data_dir=None, clock=EARLY):
        self.dir = tempfile.mkdtemp(prefix="club-test-")
        self.data_dir = data_dir or os.path.join(self.dir, "data")
        os.makedirs(self.data_dir, exist_ok=True)
        self.set_now(clock)
        self.env = {"DATA_DIR": self.data_dir, "PORT": "8000", "ORGANISER_EMAIL": ORGANISER}
        self.env.update(env or {})
        self.reopen()

    def cleanup(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def set_now(self, text):
        with open(os.path.join(self.data_dir, "now.txt"), "w", encoding="utf-8") as handle:
            handle.write(text)

    def reopen(self):
        """Start the service again on the same data, as after a restart."""
        self.club, self.settings, self.warnings = build(self.env, ROOT)

    def call(self, method, path, body=None, token=None, member_email=None):
        headers = {"Content-Length": "0"}
        raw = b""
        if body is not None:
            raw = json.dumps(body).encode("utf-8")
            headers["Content-Length"] = str(len(raw))
        if token:
            headers["Authorization"] = f"Bearer {token}"
        if member_email:
            headers["X-Member-Email"] = member_email

        handler = ClubRequestHandler.__new__(ClubRequestHandler)
        handler.server = SimpleNamespace(club=self.club)
        handler.rfile = io.BytesIO(raw)
        handler.wfile = io.BytesIO()
        handler.headers = headers
        handler.path = path
        reply = {}
        handler._send = lambda status, payload: reply.update(status=status, body=payload)
        handler._dispatch(method)

        if 400 <= reply["status"] < 500:
            check_refusal_message(reply["body"]["message"])
        return reply["status"], reply["body"]

    def outbox(self):
        folder = os.path.join(self.data_dir, "outbox")
        if not os.path.isdir(folder):
            return []
        mails = []
        for name in sorted(os.listdir(folder)):
            if name.endswith(".json"):
                with open(os.path.join(folder, name), encoding="utf-8") as handle:
                    mails.append(json.load(handle))
        return mails

    def mails(self, to=None, kind=None):
        return [m for m in self.outbox()
                if (to is None or m["to"] == to) and (kind is None or m["kind"] == kind)]

    def login(self, email):
        """Ask for a link, take the token from the mail, and return a session."""
        status, _ = self.call("POST", "/login/request", {"email": email})
        assert status == 200, status
        link_mail = self.mails(to=email, kind="login")[-1]
        token = re.search(r"token=([A-Za-z0-9_\-]+)", link_mail["body"]).group(1)
        status, body = self.call("POST", "/login", {"token": token})
        assert status == 200, body
        return body["session"]


def check_refusal_message(message):
    """Decision E6: a refusal says in plain words what happened."""
    assert len(message.split()) >= 4, f"too short: {message!r}"
    assert message.endswith("."), f"no full stop: {message!r}"
    assert MESSAGE_KEY.search(message) is None, f"code name in: {message!r}"


class ClubTestCase(unittest.TestCase):
    env = None

    def setUp(self):
        self.site = Site(env=self.env)
        self.addCleanup(self.site.cleanup)
        self.boss = self.site.login(ORGANISER)

    def add_member(self, email, name, organiser=False):
        status, body = self.site.call("POST", "/members", {
            "email": email, "name": name, "phone": "07700 900000", "organiser": organiser,
        }, token=self.boss)
        self.assertEqual(status, 201, body)
        return body["id"]

    def make_trip(self, places=1, starts_at=START, title="Peak walk"):
        status, body = self.site.call("POST", "/trips", {
            "title": title, "starts_at": starts_at, "places": places,
        }, token=self.boss)
        self.assertEqual(status, 201, body)
        return body["id"]

    def member_session(self, email):
        return self.site.login(email)

    def trip_as_boss(self, trip_id):
        return self.site.call("GET", f"/trips/{trip_id}", token=self.boss)[1]


class ConfigAndStartTests(unittest.TestCase):

    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="club-test-")
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.data = os.path.join(self.dir, "data")
        os.makedirs(self.data)

    def env(self, **extra):
        env = {"DATA_DIR": self.data, "ORGANISER_EMAIL": ORGANISER}
        env.update(extra)
        return env

    def write_config(self, text):
        with open(os.path.join(self.data, "config.json"), "w", encoding="utf-8") as handle:
            handle.write(text)

    def test_unknown_time_zone_refuses_to_start(self):
        self.write_config('{"timezone": "Mars/Olympus"}')
        with self.assertRaises(StartupError) as caught:
            build(self.env(), ROOT)
        self.assertIn("Mars/Olympus", str(caught.exception))

    def test_broken_config_file_refuses_to_start(self):
        self.write_config("{not json")
        with self.assertRaises(StartupError):
            build(self.env(), ROOT)

    def test_no_organiser_and_none_configured_refuses_to_start(self):
        env = self.env()
        del env["ORGANISER_EMAIL"]
        with self.assertRaises(StartupError):
            build(env, ROOT)

    def test_bad_import_file_refuses_to_start(self):
        path = os.path.join(self.dir, "import.json")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write('{"format": 1, "members": "nope"}')
        with self.assertRaises(StartupError):
            build(self.env(IMPORT_FILE=path), ROOT)

    def test_unknown_config_key_is_a_warning_not_a_refusal(self):
        self.write_config('{"reminder_hours": 3}')
        _, _, warnings = build(self.env(), ROOT)
        self.assertTrue(any("reminder_hours" in w for w in warnings))


class LoginTests(ClubTestCase):

    def test_link_request_for_stranger_and_member_get_the_same_reply(self):
        self.add_member("ann@example.com", "Ann Smith")
        member = self.site.call("POST", "/login/request", {"email": "Ann@Example.com "})
        stranger = self.site.call("POST", "/login/request", {"email": "nobody@example.com"})
        self.assertEqual(member, stranger)
        self.assertEqual(len(self.site.mails(to="nobody@example.com")), 0)
        self.assertEqual(len(self.site.mails(to="ann@example.com", kind="login")), 1)

    def test_link_works_twice_on_day_six_and_fails_on_day_eight(self):
        self.add_member("ann@example.com", "Ann Smith")
        self.site.call("POST", "/login/request", {"email": "ann@example.com"})
        token = re.search(r"token=(\S+)", self.site.mails(kind="login")[-1]["body"]).group(1)
        self.assertEqual(self.site.call("POST", "/login", {"token": token})[0], 200)
        self.assertEqual(self.site.call("POST", "/login", {"token": token})[0], 200)
        self.site.set_now("2027-03-07T07:00:00Z")   # day six
        self.assertEqual(self.site.call("POST", "/login", {"token": token})[0], 200)
        self.site.set_now("2027-03-09T09:00:00Z")   # day eight
        self.assertEqual(self.site.call("POST", "/login", {"token": token})[0], 401)

    def test_fourth_link_request_in_an_hour_sends_no_mail(self):
        self.add_member("ann@example.com", "Ann Smith")
        replies = [self.site.call("POST", "/login/request", {"email": "ann@example.com"})
                   for _ in range(4)]
        self.assertEqual(len({str(r) for r in replies}), 1)
        self.assertEqual(len(self.site.mails(to="ann@example.com", kind="login")), 3)

    def test_session_lasts_ninety_days(self):
        self.add_member("ann@example.com", "Ann Smith")
        session = self.site.login("ann@example.com")
        self.site.set_now("2027-05-29T08:00:00Z")
        self.assertEqual(self.site.call("GET", "/trips", token=session)[0], 200)
        self.site.set_now("2027-06-01T08:00:00Z")
        self.assertEqual(self.site.call("GET", "/trips", token=session)[0], 401)

    def test_only_organisers_can_add_members(self):
        self.add_member("ann@example.com", "Ann Smith")
        session = self.site.login("ann@example.com")
        status, _ = self.site.call("POST", "/members", {"email": "x@example.com", "name": "X Y"},
                                   token=session)
        self.assertEqual(status, 403)

    def test_addresses_differing_only_in_case_are_refused(self):
        self.add_member("ann@example.com", "Ann Smith")
        status, _ = self.site.call("POST", "/members", {"email": "ANN@example.com", "name": "Ann Two"},
                                   token=self.boss)
        self.assertEqual(status, 409)

    def test_removed_member_cannot_log_in(self):
        ann = self.add_member("ann@example.com", "Ann Smith")
        session = self.site.login("ann@example.com")
        self.assertEqual(self.site.call("DELETE", f"/members/{ann}", token=self.boss)[0], 200)
        self.assertEqual(self.site.call("GET", "/trips", token=session)[0], 401)
        self.site.call("POST", "/login/request", {"email": "ann@example.com"})
        self.assertEqual(len(self.site.mails(to="ann@example.com", kind="login")), 1)


class SignupTests(ClubTestCase):

    def test_repeat_signup_returns_same_state_and_takes_one_place(self):
        trip = self.make_trip(places=2)
        self.add_member("ann@example.com", "Ann Smith")
        session = self.member_session("ann@example.com")
        first = self.site.call("POST", f"/trips/{trip}/signup", {}, token=session)
        second = self.site.call("POST", f"/trips/{trip}/signup", {}, token=session)
        self.assertEqual(first, (200, {"status": "going"}))
        self.assertEqual(second, first)
        self.assertEqual(self.trip_as_boss(trip)["places_taken"], 1)

    def test_full_trip_waits_with_position_and_is_told(self):
        trip = self.make_trip(places=1)
        self.add_member("ann@example.com", "Ann Smith")
        self.add_member("bob@example.com", "Bob Jones")
        self.site.call("POST", f"/trips/{trip}/signup", {}, token=self.member_session("ann@example.com"))
        status, body = self.site.call("POST", f"/trips/{trip}/signup", {},
                                      token=self.member_session("bob@example.com"))
        self.assertEqual((status, body), (200, {"status": "waiting", "waiting": True, "position": 1}))
        self.assertEqual(len(self.site.mails(to="bob@example.com", kind="waiting")), 1)

    def test_single_goes_ahead_of_a_pair_but_the_pair_keeps_first_place(self):
        trip = self.make_trip(places=1)
        self.add_member("ann@example.com", "Ann Smith")
        self.add_member("pair@example.com", "Pat Pair")
        self.add_member("single@example.com", "Sam Single")
        ann = self.member_session("ann@example.com")
        self.site.call("POST", f"/trips/{trip}/signup", {}, token=ann)
        pair = self.member_session("pair@example.com")
        single = self.member_session("single@example.com")
        self.site.call("POST", f"/trips/{trip}/signup", {"guest_name": "Gail Guest"}, token=pair)
        self.site.call("POST", f"/trips/{trip}/signup", {}, token=single)

        self.assertEqual(self.site.call("POST", f"/trips/{trip}/dropout", {}, token=ann)[0], 200)
        view = self.trip_as_boss(trip)
        self.assertEqual([p["name"] for p in view["going"]], ["Sam Single"])
        self.assertEqual(view["waiting"][0]["name"], "Pat Pair")
        self.assertEqual(view["waiting"][0]["position"], 1)
        self.assertEqual(len(self.site.mails(to="single@example.com", kind="promoted")), 1)

    def test_guest_takes_two_places_and_a_second_guest_is_refused(self):
        trip = self.make_trip(places=3)
        self.add_member("ann@example.com", "Ann Smith")
        session = self.member_session("ann@example.com")
        status, body = self.site.call("POST", f"/trips/{trip}/signup", {"guest_name": "Gus"},
                                      token=session)
        self.assertEqual(status, 200)
        self.assertEqual(self.trip_as_boss(trip)["places_taken"], 2)
        status, _ = self.site.call("POST", f"/trips/{trip}/signup", {"guest_name": "Other"},
                                   token=session)
        self.assertEqual(status, 409)
        self.assertEqual(self.trip_as_boss(trip)["places_taken"], 2)

    def test_guests_refused_when_the_club_allows_none(self):
        with open(os.path.join(self.site.data_dir, "config.json"), "w", encoding="utf-8") as handle:
            json.dump({"guest_limit": 0}, handle)
        self.site.reopen()
        trip = self.make_trip(places=3)
        self.add_member("ann@example.com", "Ann Smith")
        status, _ = self.site.call("POST", f"/trips/{trip}/signup", {"guest_name": "Gus"},
                                   token=self.member_session("ann@example.com"))
        self.assertEqual(status, 400)

    def test_adding_a_guest_to_a_full_trip_is_refused_and_booking_unchanged(self):
        trip = self.make_trip(places=1)
        self.add_member("ann@example.com", "Ann Smith")
        session = self.member_session("ann@example.com")
        self.site.call("POST", f"/trips/{trip}/signup", {}, token=session)
        self.add_member("bob@example.com", "Bob Jones")
        self.site.call("POST", f"/trips/{trip}/signup", {}, token=self.member_session("bob@example.com"))
        status, _ = self.site.call("POST", f"/trips/{trip}/signup", {"guest_name": "Gus"}, token=session)
        self.assertEqual(status, 409)
        view = self.trip_as_boss(trip)
        self.assertEqual(view["going"][0]["guest_name"], None)

    def test_nobody_can_sign_up_once_the_trip_has_started(self):
        trip = self.make_trip(places=2)
        self.add_member("ann@example.com", "Ann Smith")
        self.site.set_now("2027-05-01T10:00:00Z")
        status, _ = self.site.call("POST", f"/trips/{trip}/signup", {},
                                   token=self.member_session("ann@example.com"))
        self.assertEqual(status, 409)

    def test_concurrent_signups_for_one_place_give_one_place_and_ordered_queue(self):
        trip = self.make_trip(places=1)
        for i in range(20):
            self.add_member(f"m{i}@example.com", f"Member Number{i}")
        sessions = [self.member_session(f"m{i}@example.com") for i in range(20)]
        barrier = threading.Barrier(20)

        def go(token):
            barrier.wait()
            self.site.call("POST", f"/trips/{trip}/signup", {}, token=token)

        threads = [threading.Thread(target=go, args=(t,)) for t in sessions]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()

        view = self.trip_as_boss(trip)
        self.assertEqual(len(view["going"]), 1)
        self.assertEqual(len(view["waiting"]), 19)
        self.assertEqual([w["position"] for w in view["waiting"]], list(range(1, 20)))

    def test_signup_survives_a_restart(self):
        trip = self.make_trip(places=2)
        self.add_member("ann@example.com", "Ann Smith")
        self.site.call("POST", f"/trips/{trip}/signup", {}, token=self.member_session("ann@example.com"))
        self.site.reopen()
        self.assertEqual(len(self.trip_as_boss(trip)["going"]), 1)


class TripTests(ClubTestCase):

    def test_members_see_first_names_and_organisers_see_everything(self):
        trip = self.make_trip(places=3)
        self.add_member("ann@example.com", "Mary Ann O'Brien")
        self.add_member("bob@example.com", "Bob Jones")
        self.site.call("POST", f"/trips/{trip}/signup", {}, token=self.member_session("ann@example.com"))

        going_view = self.site.call("GET", f"/trips/{trip}", token=self.member_session("ann@example.com"))[1]
        self.assertEqual(going_view["going"], [{"name": "Mary O."}])
        self.assertNotIn("phone", json.dumps(going_view))
        self.assertEqual(going_view["me"]["status"], "going")

        outside = self.site.call("GET", f"/trips/{trip}", token=self.member_session("bob@example.com"))[1]
        self.assertNotIn("going", outside)
        self.assertEqual(outside["places_taken"], 1)
        self.assertEqual(outside["me"], {"status": "none"})

        organiser = self.trip_as_boss(trip)
        self.assertEqual(organiser["going"][0]["phone"], "07700 900000")
        self.assertEqual(organiser["going"][0]["name"], "Mary Ann O'Brien")

    def test_waiting_member_sees_own_position_and_no_waiting_list(self):
        trip = self.make_trip(places=1)
        self.add_member("ann@example.com", "Ann Smith")
        self.add_member("bob@example.com", "Bob Jones")
        self.site.call("POST", f"/trips/{trip}/signup", {}, token=self.member_session("ann@example.com"))
        bob = self.member_session("bob@example.com")
        self.site.call("POST", f"/trips/{trip}/signup", {}, token=bob)
        view = self.site.call("GET", f"/trips/{trip}", token=bob)[1]
        self.assertEqual(view["me"], {"status": "waiting", "position": 1, "guest_name": None})
        self.assertNotIn("waiting", view)
        self.assertNotIn("going", view)

    def test_times_are_shown_in_the_club_zone_and_mean_the_same_instant(self):
        trip = self.make_trip(places=1, starts_at=START)
        shown = self.trip_as_boss(trip)["starts_at"]
        self.assertEqual(shown, "2027-05-01T11:00:00+01:00")
        self.assertEqual(parse_time(shown), parse_time(START))

    def test_waiting_reply_says_so_and_gives_a_position(self):
        trip = self.make_trip(places=1)
        self.add_member("ann@example.com", "Ann Smith")
        self.add_member("bob@example.com", "Bob Jones")
        self.site.call("POST", f"/trips/{trip}/signup", {}, token=self.member_session("ann@example.com"))
        status, body = self.site.call("POST", f"/trips/{trip}/signup", {},
                                      token=self.member_session("bob@example.com"))
        self.assertEqual(status, 200)
        self.assertEqual(body["waiting"], True)
        self.assertEqual(body["position"], 1)

    def test_dropout_after_start_is_refused_and_member_still_listed_as_going(self):
        trip = self.make_trip(places=1, starts_at=START)
        self.add_member("ann@example.com", "Ann Smith")
        ann = self.member_session("ann@example.com")
        self.site.call("POST", f"/trips/{trip}/signup", {}, token=ann)
        self.site.set_now("2027-05-01T11:00:00Z")
        status, body = self.site.call("POST", f"/trips/{trip}/dropout", {}, token=ann)
        self.assertEqual(status, 409)
        self.assertIn("started", body["message"])
        self.assertEqual(self.trip_as_boss(trip)["going"][0]["name"], "Ann Smith")

    def test_trip_list_is_soonest_first_and_hides_past_trips(self):
        later = self.make_trip(starts_at="2027-06-01T10:00:00Z", title="Later")
        sooner = self.make_trip(starts_at="2027-05-01T10:00:00Z", title="Sooner")
        self.site.set_now("2027-05-02T00:00:00Z")
        ids = [t["id"] for t in self.site.call("GET", "/trips", token=self.boss)[1]["trips"]]
        self.assertEqual(ids, [later])
        everything = self.site.call("GET", "/trips?past=true", token=self.boss)[1]["trips"]
        self.assertEqual([t["id"] for t in everything], [sooner, later])

    def test_members_cannot_create_or_change_trips(self):
        self.add_member("ann@example.com", "Ann Smith")
        session = self.member_session("ann@example.com")
        status, _ = self.site.call("POST", "/trips", {"title": "x", "starts_at": START, "places": 1},
                                   token=session)
        self.assertEqual(status, 403)
        trip = self.make_trip()
        status, _ = self.site.call("PATCH", f"/trips/{trip}", {"title": "New name"}, token=session)
        self.assertEqual(status, 403)

    def test_cancelled_trip_stays_listed_and_everyone_is_told(self):
        trip = self.make_trip(places=2)
        self.add_member("ann@example.com", "Ann Smith")
        self.add_member("bob@example.com", "Bob Jones")
        self.site.call("POST", f"/trips/{trip}/signup", {}, token=self.member_session("ann@example.com"))
        self.site.call("POST", f"/trips/{trip}/signup", {}, token=self.member_session("bob@example.com"))
        self.assertEqual(self.site.call("POST", f"/trips/{trip}/cancel", {}, token=self.boss)[0], 200)
        listed = [t for t in self.site.call("GET", "/trips", token=self.boss)[1]["trips"]
                  if t["id"] == trip]
        self.assertTrue(listed[0]["cancelled"])
        self.assertEqual(len(self.site.mails(kind="trip_cancelled")), 2)

    def test_reply_to_lists_contacts_and_falls_back_to_club_contact(self):
        with open(os.path.join(self.site.data_dir, "config.json"), "w", encoding="utf-8") as handle:
            json.dump({"club_contact": "office@club.test"}, handle)
        self.site.reopen()
        trip = self.make_trip(places=1)
        self.add_member("ann@example.com", "Ann Smith")
        self.site.call("POST", f"/trips/{trip}/signup", {}, token=self.member_session("ann@example.com"))
        self.assertEqual(self.site.mails(to="ann@example.com", kind="going")[-1]["reply_to"], [ORGANISER])

        status, _ = self.site.call("PATCH", f"/trips/{trip}", {"contacts": []}, token=self.boss)
        self.assertEqual(status, 200)
        self.site.call("POST", f"/trips/{trip}/dropout", {}, token=self.member_session("ann@example.com"))
        self.site.call("POST", f"/trips/{trip}/signup", {}, token=self.member_session("ann@example.com"))
        self.assertEqual(self.site.mails(to="ann@example.com", kind="going")[-1]["reply_to"],
                         ["office@club.test"])

    def test_places_cut_below_sign_ups_removes_nobody(self):
        trip = self.make_trip(places=5)
        for i in range(5):
            self.add_member(f"m{i}@example.com", f"Member Number{i}")
            self.site.call("POST", f"/trips/{trip}/signup", {}, token=self.member_session(f"m{i}@example.com"))
        self.assertEqual(self.site.call("PATCH", f"/trips/{trip}", {"places": 3}, token=self.boss)[0], 200)
        self.assertEqual(len(self.trip_as_boss(trip)["going"]), 5)
        self.add_member("late@example.com", "Late Comer")
        self.site.call("POST", f"/trips/{trip}/signup", {}, token=self.member_session("late@example.com"))
        self.assertEqual(self.trip_as_boss(trip)["waiting"][0]["name"], "Late Comer")

    def test_organiser_puts_a_member_on_a_trip_and_the_log_shows_it(self):
        trip = self.make_trip(places=2)
        ann = self.add_member("ann@example.com", "Ann Smith")
        status, _ = self.site.call("POST", f"/trips/{trip}/signup", {"member_id": ann}, token=self.boss)
        self.assertEqual(status, 200)
        self.assertEqual(len(self.site.mails(to="ann@example.com", kind="going")), 1)
        log = self.site.call("GET", "/log", token=self.boss)[1]["log"]
        self.assertTrue(any(e["action"] == "signup" and e["member"] == "ann@example.com"
                            and e["by"] == ORGANISER and e["trip_id"] == trip for e in log))

    def test_member_cannot_act_for_another_member(self):
        trip = self.make_trip(places=2)
        ann = self.add_member("ann@example.com", "Ann Smith")
        self.add_member("bob@example.com", "Bob Jones")
        status, _ = self.site.call("POST", f"/trips/{trip}/signup", {"member_id": ann},
                                   token=self.member_session("bob@example.com"))
        self.assertEqual(status, 403)

    def test_trip_is_refused_for_bad_input_with_plain_message(self):
        status, body = self.site.call("POST", "/trips", {"title": "", "starts_at": "soon", "places": 0},
                                      token=self.boss)
        self.assertEqual(status, 400)
        self.assertIn("message", body)


class PlacesRulesTests(ClubTestCase):
    """Decisions on freed places: the normal offer, the late window, and the claim period."""

    def setUp(self):
        super().setUp()
        self.trip = self.make_trip(places=1, starts_at=START)
        self.add_member("ann@example.com", "Ann Smith")
        self.add_member("pa@example.com", "Pat Pair")
        self.add_member("pb@example.com", "Pete Pair")
        self.add_member("sa@example.com", "Sam Single")
        self.ann = self.member_session("ann@example.com")
        self.site.call("POST", f"/trips/{self.trip}/signup", {}, token=self.ann)

    def test_single_place_is_offered_to_first_pair_alone_and_only_they_are_mailed(self):
        for email in ("pa@example.com", "pb@example.com"):
            self.site.call("POST", f"/trips/{self.trip}/signup", {"guest_name": "Gus"},
                           token=self.member_session(email))
        self.site.call("POST", f"/trips/{self.trip}/dropout", {}, token=self.ann)
        self.assertEqual(len(self.site.mails(to="pa@example.com", kind="offer")), 1)
        self.assertEqual(len(self.site.mails(to="pb@example.com", kind="offer")), 0)

        status, _ = self.site.call("POST", f"/trips/{self.trip}/accept", {},
                                   token=self.member_session("pb@example.com"))
        self.assertEqual(status, 409)

        status, body = self.site.call("POST", f"/trips/{self.trip}/accept", {},
                                      token=self.member_session("pa@example.com"))
        self.assertEqual(body["status"], "going")
        view = self.trip_as_boss(self.trip)
        self.assertEqual(view["going"][0]["guest_name"], None)

    def test_unclaimed_offer_passes_to_the_next_pair_after_claim_time(self):
        for email in ("pa@example.com", "pb@example.com"):
            self.site.call("POST", f"/trips/{self.trip}/signup", {"guest_name": "Gus"},
                           token=self.member_session(email))
        self.site.set_now("2027-03-10T08:00:00Z")
        self.site.call("POST", f"/trips/{self.trip}/dropout", {}, token=self.ann)
        self.assertEqual(len(self.site.mails(to="pb@example.com", kind="offer")), 0)
        self.site.set_now("2027-03-11T09:00:00Z")
        self.site.club.housekeeping()
        self.assertEqual(len(self.site.mails(to="pb@example.com", kind="offer")), 1)

    def test_single_goes_ahead_of_pair_in_offer_rule(self):
        self.site.call("POST", f"/trips/{self.trip}/signup", {"guest_name": "Gus"},
                       token=self.member_session("pa@example.com"))
        self.site.call("POST", f"/trips/{self.trip}/signup", {}, token=self.member_session("sa@example.com"))
        self.site.call("POST", f"/trips/{self.trip}/dropout", {}, token=self.ann)
        self.assertEqual(self.trip_as_boss(self.trip)["going"][0]["name"], "Sam Single")
        self.assertEqual(len(self.site.mails(to="pa@example.com", kind="offer")), 0)

    def test_inside_last_day_every_waiting_person_is_told_and_first_to_accept_wins(self):
        self.site.call("POST", f"/trips/{self.trip}/signup", {}, token=self.member_session("pa@example.com"))
        self.site.call("POST", f"/trips/{self.trip}/signup", {}, token=self.member_session("sa@example.com"))
        self.site.set_now(LATE)
        self.site.call("POST", f"/trips/{self.trip}/dropout", {}, token=self.ann)
        self.assertEqual(len(self.site.mails(to="pa@example.com", kind="open_place")), 1)
        self.assertEqual(len(self.site.mails(to="sa@example.com", kind="open_place")), 1)
        view = self.trip_as_boss(self.trip)
        self.assertEqual(view["going"], [])
        self.assertEqual([w["name"] for w in view["waiting"]], ["Pat Pair", "Sam Single"])

        winner = self.member_session("sa@example.com")
        self.assertEqual(self.site.call("POST", f"/trips/{self.trip}/accept", {}, token=winner),
                         (200, {"status": "going"}))
        status, _ = self.site.call("POST", f"/trips/{self.trip}/accept", {},
                                   token=self.member_session("pa@example.com"))
        self.assertEqual(status, 409)
        self.assertEqual(len(self.site.mails(to="pa@example.com", kind="place_taken")), 1)
        self.assertEqual(len(self.site.mails(to="sa@example.com", kind="place_taken")), 0)

    def test_organisers_are_alerted_once_if_a_place_is_still_empty_six_hours_before(self):
        self.site.call("POST", f"/trips/{self.trip}/dropout", {}, token=self.ann)
        self.site.set_now(ALERT_TIME)
        self.site.club.housekeeping()
        self.site.club.housekeeping()
        alerts = self.site.mails(to=ORGANISER, kind="organiser_alert")
        self.assertEqual(len(alerts), 1)
        self.assertIn("still empty", alerts[0]["body"])

    def test_places_raised_with_people_waiting_move_them_up_with_mail(self):
        for email in ("pa@example.com", "sa@example.com"):
            self.site.call("POST", f"/trips/{self.trip}/signup", {}, token=self.member_session(email))
        self.site.call("PATCH", f"/trips/{self.trip}", {"places": 3}, token=self.boss)
        view = self.trip_as_boss(self.trip)
        self.assertEqual(sorted(p["name"] for p in view["going"]),
                         ["Ann Smith", "Pat Pair", "Sam Single"])
        self.assertEqual(len(self.site.mails(to="pa@example.com", kind="promoted")), 1)


class ReminderTests(ClubTestCase):

    def test_reminder_goes_once_to_people_with_a_place_at_nine_club_time(self):
        trip = self.make_trip(places=1, starts_at=START)
        self.add_member("ann@example.com", "Ann Smith")
        self.add_member("bob@example.com", "Bob Jones")
        self.site.call("POST", f"/trips/{trip}/signup", {}, token=self.member_session("ann@example.com"))
        self.site.call("POST", f"/trips/{trip}/signup", {}, token=self.member_session("bob@example.com"))

        self.site.set_now(REMINDER_BEFORE)
        self.site.club.housekeeping()
        self.assertEqual(self.site.mails(kind="reminder"), [])

        self.site.set_now(REMINDER_TIME)
        self.site.club.housekeeping()
        self.site.club.housekeeping()
        reminders = self.site.mails(kind="reminder")
        self.assertEqual([m["to"] for m in reminders], ["ann@example.com"])
        self.assertIn("11:00", reminders[0]["body"])
        self.assertIn("Drop out", reminders[0]["body"])

        self.site.reopen()
        self.site.club.housekeeping()
        self.assertEqual(len(self.site.mails(kind="reminder")), 1)

    def test_member_who_moves_up_after_reminder_time_gets_reminder_at_once(self):
        trip = self.make_trip(places=1, starts_at=START)
        self.add_member("ann@example.com", "Ann Smith")
        self.add_member("bob@example.com", "Bob Jones")
        ann = self.member_session("ann@example.com")
        self.site.call("POST", f"/trips/{trip}/signup", {}, token=ann)
        self.site.call("POST", f"/trips/{trip}/signup", {}, token=self.member_session("bob@example.com"))
        self.site.set_now(REMINDER_TIME)
        self.site.club.housekeeping()
        self.site.call("POST", f"/trips/{trip}/dropout", {}, token=ann)
        self.assertEqual(len(self.site.mails(to="bob@example.com", kind="reminder")), 1)
        self.assertEqual(len(self.site.mails(to="ann@example.com", kind="reminder")), 1)


class MemberTests(ClubTestCase):

    def test_removing_a_member_frees_future_places_and_leaves_past_trips_alone(self):
        trip = self.make_trip(places=1, starts_at=START)
        ann = self.add_member("ann@example.com", "Ann Smith")
        self.add_member("bob@example.com", "Bob Jones")
        self.site.call("POST", f"/trips/{trip}/signup", {}, token=self.member_session("ann@example.com"))
        self.site.call("POST", f"/trips/{trip}/signup", {}, token=self.member_session("bob@example.com"))
        self.assertEqual(self.site.call("DELETE", f"/members/{ann}", token=self.boss)[0], 200)
        view = self.trip_as_boss(trip)
        self.assertEqual([p["name"] for p in view["going"]], ["Bob Jones"])
        self.assertEqual(self.site.mails(to="ann@example.com", kind="trip_cancelled"), [])
        self.assertEqual(len(self.site.mails(to="ann@example.com", kind="removed")), 0)

        self.site.set_now("2027-06-02T08:00:00Z")
        self.boss = self.site.login(ORGANISER)  # the spring session has run out by now
        past = self.site.call("GET", "/trips?past=true", token=self.boss)[1]["trips"][0]
        self.assertEqual(past["places_taken"], 1)

    def test_last_organiser_cannot_be_removed(self):
        boss = self.site.club._member_by_email(ORGANISER)["id"]
        status, _ = self.site.call("DELETE", f"/members/{boss}", token=self.boss)
        self.assertEqual(status, 409)

    def test_organiser_actions_for_others_are_logged_with_who_and_when(self):
        ann = self.add_member("ann@example.com", "Ann Smith")
        self.site.call("DELETE", f"/members/{ann}", token=self.boss)
        log = self.site.call("GET", "/log", token=self.boss)[1]["log"]
        removed = [e for e in log if e["action"] == "member_removed"]
        self.assertEqual(removed[0]["by"], ORGANISER)
        self.assertEqual(removed[0]["member"], "ann@example.com")
        self.assertIn("at", removed[0])


class MailTests(ClubTestCase):

    def test_mail_is_plain_text_and_has_the_fields_the_contract_names(self):
        trip = self.make_trip(places=1)
        self.add_member("ann@example.com", "Ann Smith")
        self.site.call("POST", f"/trips/{trip}/signup", {}, token=self.member_session("ann@example.com"))
        mail = self.site.mails(to="ann@example.com", kind="going")[-1]
        self.assertEqual(set(mail), {"to", "subject", "body", "kind", "reply_to"})
        self.assertNotIn("<", mail["body"])
        self.assertEqual(mail["reply_to"], [ORGANISER])

    def test_a_failing_mail_service_does_not_lose_the_sign_up(self):
        site = Site(env={"MAIL_SENDER": "failing_sender"})
        self.addCleanup(site.cleanup)
        import failing_sender
        failing_sender.SENT.clear()

        def link_login(email):
            # Every mail except login links fails, so log in through the link the sender kept.
            site.call("POST", "/login/request", {"email": email})
            token = re.search(r"token=(\S+)", failing_sender.SENT[-1]["body"]).group(1)
            return site.call("POST", "/login", {"token": token})[1]["session"]

        boss = link_login(ORGANISER)
        status, body = site.call("POST", "/trips", {"title": "Hill", "starts_at": START, "places": 1},
                                 token=boss)
        self.assertEqual(status, 201, body)
        trip = body["id"]
        status, _ = site.call("POST", "/members", {"email": "ann@example.com", "name": "Ann Smith"},
                              token=boss)
        self.assertEqual(status, 201)

        status, _ = site.call("POST", f"/trips/{trip}/signup", {}, token=link_login("ann@example.com"))
        self.assertEqual(status, 200)
        failures = site.call("GET", "/mail/failures", token=boss)[1]["failures"]
        self.assertTrue(any(f["kind"] == "going" and "down" in f["error"] for f in failures))
        view = site.call("GET", f"/trips/{trip}", token=boss)[1]
        self.assertEqual(view["going"][0]["name"], "Ann Smith")


class HeaderAuthTests(unittest.TestCase):
    """AUTH=header: the caller is named in the X-Member-Email header, and no links are sent."""

    def setUp(self):
        self.site = Site(env={"AUTH": "header"})
        self.addCleanup(self.site.cleanup)

    def test_header_names_the_member_and_link_requests_are_refused(self):
        site = self.site
        status, _ = site.call("POST", "/members", {"email": "ann@example.com", "name": "Ann Smith"},
                              member_email=ORGANISER)
        self.assertEqual(status, 201)
        status, body = site.call("POST", "/trips", {"title": "Hill", "starts_at": START, "places": 1},
                                 member_email=ORGANISER)
        trip = body["id"]
        status, _ = site.call("POST", f"/trips/{trip}/signup", {}, member_email="ann@example.com")
        self.assertEqual(status, 200)
        view = site.call("GET", f"/trips/{trip}", member_email=ORGANISER)[1]
        self.assertEqual(view["going"][0]["name"], "Ann Smith")
        status, _ = site.call("POST", "/login/request", {"email": "ann@example.com"})
        self.assertEqual(status, 403)
        status, _ = site.call("GET", "/trips", member_email="stranger@example.com")
        self.assertEqual(status, 401)


class ExportImportTests(ClubTestCase):

    def test_export_then_import_on_a_new_server_keeps_trips_members_places_and_order(self):
        trip = self.make_trip(places=1)
        self.add_member("ann@example.com", "Ann Smith")
        self.add_member("bob@example.com", "Bob Jones")
        self.add_member("cy@example.com", "Cy Third")
        for email in ("ann@example.com", "bob@example.com", "cy@example.com"):
            self.site.call("POST", f"/trips/{trip}/signup", {}, token=self.member_session(email))
        status, document = self.site.call("GET", "/export", token=self.boss)
        self.assertEqual(status, 200)
        export_path = os.path.join(self.site.dir, "export.json")
        with open(export_path, "w", encoding="utf-8") as handle:
            json.dump(document, handle)

        fresh = Site(env={"IMPORT_FILE": export_path})
        self.addCleanup(fresh.cleanup)
        fresh_boss = fresh.login(ORGANISER)
        before = self.trip_as_boss(trip)
        after = fresh.call("GET", f"/trips/{trip}", token=fresh_boss)[1]
        self.assertEqual(after["going"], before["going"])
        self.assertEqual(after["waiting"], before["waiting"])
        self.assertEqual(after["places_taken"], before["places_taken"])

    def test_import_is_ignored_once_the_data_folder_holds_club_data(self):
        self.make_trip()
        export_path = os.path.join(self.site.dir, "export.json")
        with open(export_path, "w", encoding="utf-8") as handle:
            json.dump(self.site.call("GET", "/export", token=self.boss)[1], handle)
        self.site.env["IMPORT_FILE"] = export_path
        self.site.reopen()
        self.assertTrue(any("IMPORT_FILE is ignored" in w for w in self.site.warnings))


class RawHttpTests(unittest.TestCase):
    """Raw HTTP bytes through the real request handler, over a socket pair (no TCP port needed)."""

    def setUp(self):
        self.site = Site()
        self.addCleanup(self.site.cleanup)

    def exchange(self, request_bytes):
        client, server_side = socket.socketpair()
        self.addCleanup(client.close)
        client.sendall(request_bytes)
        ClubRequestHandler(server_side, ("127.0.0.1", 0), SimpleNamespace(club=self.site.club))
        server_side.close()
        raw = b""
        while True:
            chunk = client.recv(65536)
            if not chunk:
                break
            raw += chunk
        head, _, body = raw.partition(b"\r\n\r\n")
        status_line = head.split(b"\r\n")[0].decode()
        return int(status_line.split()[1]), json.loads(body)

    def test_health_over_raw_http(self):
        status, body = self.exchange(b"GET /health HTTP/1.0\r\nHost: localhost\r\n\r\n")
        self.assertEqual((status, body), (200, {"status": "ok"}))

    def test_post_with_json_body_over_raw_http(self):
        payload = json.dumps({"email": "nobody@example.com"}).encode()
        request = (b"POST /login/request HTTP/1.0\r\nHost: localhost\r\n"
                   b"Content-Type: application/json\r\nContent-Length: " + str(len(payload)).encode()
                   + b"\r\n\r\n" + payload)
        status, body = self.exchange(request)
        self.assertEqual(status, 200)
        self.assertEqual(body["message"], LINK_REPLY_TEXT)

    def test_refusal_over_raw_http_is_json_with_a_message(self):
        status, body = self.exchange(b"GET /trips HTTP/1.0\r\nHost: localhost\r\n\r\n")
        self.assertEqual(status, 401)
        check_refusal_message(body["message"])


class TimedWorkTests(ClubTestCase):

    def test_timed_work_runs_without_any_request_being_made(self):
        trip = self.make_trip(places=1, starts_at=START)
        self.add_member("ann@example.com", "Ann Smith")
        self.site.call("POST", f"/trips/{trip}/signup", {}, token=self.member_session("ann@example.com"))
        self.site.set_now(REMINDER_TIME)
        self.site.club.housekeeping()
        self.assertEqual(len(self.site.mails(kind="reminder")), 1)

    def test_clock_file_is_read_afresh_each_time(self):
        self.assertEqual(self.site.call("GET", "/trips", token=self.boss)[0], 200)
        self.site.set_now("2027-05-02T00:00:00Z")
        self.make_trip(starts_at="2027-05-01T10:00:00Z")
        self.assertEqual(len(self.site.call("GET", "/trips", token=self.boss)[1]["trips"]), 0)


if __name__ == "__main__":
    unittest.main()
