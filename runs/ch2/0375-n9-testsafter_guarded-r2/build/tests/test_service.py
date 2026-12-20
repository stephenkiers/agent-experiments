"""End-to-end rules, driven through the request handler with a controlled clock."""

import io
import json
import shutil
import sys
import tempfile
import time
import types
import unittest
from datetime import timedelta
from pathlib import Path
from unittest import mock

from club import clock
from club.api import handle, make_server
from club.app import TEMPLATES, App
from club.config import ConfigError
from club.errors import Refused

NOW = clock.parse("2027-05-01T12:00:00Z")
START = NOW + timedelta(days=10)


class Base(unittest.TestCase):
    mail_sender = None

    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dir)
        self.templates = self.dir / "templates"
        shutil.copytree(TEMPLATES, self.templates)
        self.data = self.dir / "data"
        self.data.mkdir()
        self.set_now(NOW)
        self.start()
        self.boss = self.login("boss@club.example")
        self.seen = set()

    def start(self):
        self.app = App(self.data, "boss@club.example", self.mail_sender, self.templates)
        self.addCleanup(self.app.db.close)

    def set_now(self, moment):
        (self.data / "now.txt").write_text(clock.stamp(moment))

    def pass_time(self, moment):
        self.set_now(moment)
        self.app.tick()
        self.app.mailer.deliver_due()

    def call(self, method, path, session="", body=None):
        return handle(self.app, method, path, session, body or {})[1]

    def refused(self, code, *args):
        with self.assertRaises(Refused) as caught:
            self.call(*args)
        self.assertEqual(caught.exception.code, code)

    def outbox(self):
        return {p.name: json.loads(p.read_text()) for p in (self.data / "outbox").glob("*.json")}

    def new_mail(self):
        """(kind, recipient before the @) of mail written since the last call."""
        box = self.outbox()
        fresh = [box[name] for name in box.keys() - self.seen]
        self.seen = set(box)
        return sorted((m["kind"], m["to"].split("@")[0]) for m in fresh)

    def login(self, email):
        before = set(self.outbox()) if self.mail_sender is None else set()
        self.call("POST", "/login/request", body={"email": email})
        (name,) = set(self.outbox()) - before
        token = self.outbox()[name]["body"].split("token=")[1].split()[0]
        return self.call("POST", "/login", body={"token": token})["session"]

    def member(self, first):
        email = f"{first}@club.example"
        made = self.call("POST", "/members", self.boss,
                         {"email": email, "name": f"{first.title()} Owen", "phone": "0700"})
        session = self.login(email)
        self.new_mail()
        return made["id"], session

    def trip(self, places=1, start=START):
        made = self.call("POST", "/trips", self.boss,
                         {"title": "Hill walk", "starts_at": clock.stamp(start), "places": places})
        return f"/trips/{made['id']}"


class BookingTests(Base):
    def test_promotion_is_automatic_and_double_dropout_is_fine(self):
        trip = self.trip()
        _, ann = self.member("ann")
        _, bob = self.member("bob")
        self.assertEqual(self.call("POST", trip + "/signup", ann), {"status": "going"})
        self.assertEqual(self.call("POST", trip + "/signup", bob),
                         {"status": "waiting", "position": 1})
        self.new_mail()
        self.assertEqual(self.call("POST", trip + "/dropout", ann), {"status": "not_going"})
        self.assertEqual(self.new_mail(), [("dropped_out", "ann"), ("promoted", "bob")])
        self.assertEqual(self.call("POST", trip + "/dropout", ann), {"status": "not_going"})
        self.assertEqual(self.new_mail(), [])

    def test_guest_party_is_passed_over_but_keeps_first_spot(self):
        trip = self.trip(places=2)
        _, ann = self.member("ann")
        _, bob = self.member("bob")
        _, cat = self.member("cat")
        _, dan = self.member("dan")
        self.call("POST", trip + "/signup", ann)
        self.call("POST", trip + "/signup", bob)
        self.call("POST", trip + "/signup", cat, {"guest_name": "Guy"})
        self.call("POST", trip + "/signup", dan)
        self.call("POST", trip + "/dropout", ann)
        self.assertEqual(self.call("GET", trip, dan)["me"]["status"], "going")
        self.assertEqual(self.call("GET", trip, cat)["me"], {"status": "waiting", "position": 1})

    def test_guest_refused_on_full_trip_without_changing_booking(self):
        trip = self.trip()
        _, ann = self.member("ann")
        self.call("POST", trip + "/signup", ann)
        self.refused("no_room_for_guest", "POST", trip + "/signup", ann, {"guest_name": "Guy"})
        self.assertEqual(self.call("GET", trip, ann)["places_taken"], 1)

    def test_late_place_is_offered_first_accept_wins_and_others_are_told(self):
        trip = self.trip()
        sessions = [self.member(n)[1] for n in ("ann", "bob", "cat")]
        for session in sessions:
            self.call("POST", trip + "/signup", session)
        ann, bob, cat = sessions
        self.pass_time(START - timedelta(hours=20))
        self.new_mail()
        self.call("POST", trip + "/dropout", ann)
        self.assertEqual(self.new_mail(), [
            ("contact_news", "boss"), ("contact_news", "boss"), ("dropped_out", "ann"),
            ("place_offered", "bob"), ("place_offered", "cat")])
        self.assertEqual(self.call("GET", trip, cat)["me"]["status"], "offered")
        self.assertEqual(self.call("POST", trip + "/accept", cat), {"status": "going"})
        self.assertIn(("place_taken", "bob"), self.new_mail())
        self.refused("place_gone", "POST", trip + "/accept", bob)

    def test_empty_place_alert_once(self):
        trip = self.trip()
        _, ann = self.member("ann")
        _, bob = self.member("bob")
        self.call("POST", trip + "/signup", ann)
        self.call("POST", trip + "/signup", bob)
        self.pass_time(START - timedelta(hours=10))
        self.call("POST", trip + "/dropout", ann)
        self.new_mail()
        self.pass_time(START - timedelta(hours=6))
        self.assertEqual(self.new_mail(), [("empty_place", "boss")])
        self.pass_time(START - timedelta(hours=5))
        self.assertEqual(self.new_mail(), [])

    def test_cutting_places_removes_nobody_and_started_trips_are_closed(self):
        trip = self.trip(places=2)
        _, ann = self.member("ann")
        _, bob = self.member("bob")
        self.call("POST", trip + "/signup", ann)
        self.call("POST", trip + "/signup", bob)
        self.call("PATCH", trip, self.boss, {"places": 1})
        self.assertEqual(self.call("GET", trip, ann)["places_taken"], 2)
        self.pass_time(START)
        self.refused("trip_started", "POST", trip + "/dropout", ann)


class MeetingPointTests(Base):
    def points(self, trip):
        """The meeting point as the single trip and as the list show it."""
        (listed,) = self.call("GET", "/trips", self.boss)["trips"]
        return self.call("GET", trip, self.boss)["meeting_point"], listed["meeting_point"]

    def test_set_changed_and_cleared(self):
        trip = self.trip()
        self.assertEqual(self.points(trip), ("", ""))
        self.call("PATCH", trip, self.boss, {"meeting_point": " Car park\nby the church "})
        self.assertEqual(self.points(trip), ("Car park by the church",) * 2)
        self.call("PATCH", trip, self.boss, {"title": "Ridge walk"})
        self.assertEqual(self.points(trip), ("Car park by the church",) * 2)
        self.call("PATCH", trip, self.boss, {"meeting_point": ""})
        self.assertEqual(self.points(trip), ("", ""))

    def test_given_on_create_and_named_in_email(self):
        made = self.call("POST", "/trips", self.boss, {
            "title": "Hill walk", "starts_at": clock.stamp(START), "places": 1,
            "meeting_point": "x" * 200})
        trip = f"/trips/{made['id']}"
        self.assertEqual(self.points(trip), ("x" * 200,) * 2)
        _, ann = self.member("ann")
        self.call("POST", trip + "/signup", ann)
        (body,) = [m["body"] for m in self.outbox().values() if m["kind"] == "going"]
        self.assertIn("Meeting point: " + "x" * 200, body)

    def test_too_long_or_not_text_is_refused_and_nothing_changes(self):
        trip = self.trip()
        self.call("PATCH", trip, self.boss, {"meeting_point": "Station"})
        new = {"title": "Other", "starts_at": clock.stamp(START), "places": 1}
        for value in ("x" * 201, None, 5, ["Station"]):
            with self.subTest(value=value):
                self.refused("bad_request", "PATCH", trip, self.boss, {"meeting_point": value})
                self.refused("bad_request", "POST", "/trips", self.boss,
                             {**new, "meeting_point": value})
        self.assertEqual(self.points(trip), ("Station",) * 2)


class CopyTripTests(Base):
    def copy(self, trip, start=START + timedelta(days=7)):
        made = self.call("POST", trip + "/copy", self.boss, {"starts_at": clock.stamp(start)})
        return f"/trips/{made['id']}"

    def view(self, trip):
        return self.call("GET", trip, self.boss)

    def test_details_are_copied_and_bookings_are_not(self):
        other = self.call("POST", "/members", self.boss, {
            "email": "lee@club.example", "name": "Lee", "organiser": True})["id"]
        trip = self.trip(places=1)
        self.call("PATCH", trip, self.boss, {
            "meeting_point": "Station", "description": "Bring lunch", "contacts": [other]})
        _, ann = self.member("ann")
        _, bob = self.member("bob")
        self.call("POST", trip + "/signup", ann)
        self.call("POST", trip + "/signup", bob)
        before = self.view(trip)
        self.new_mail()

        new = self.copy(trip)
        copied = self.view(new)
        for field in ("title", "places", "meeting_point", "description", "contacts"):
            self.assertEqual(copied[field], before[field], field)
        self.assertEqual(copied["contacts"], [other])
        self.assertEqual(copied["starts_at"], clock.stamp(START + timedelta(days=7)))
        self.assertEqual(
            (copied["places_taken"], copied["going"], copied["waiting"]), (0, [], []))
        self.assertEqual(self.view(trip), before)
        self.assertEqual(self.new_mail(), [])
        entry = self.call("GET", "/log", self.boss)["log"][-1]
        self.assertEqual((entry["action"], entry["by"], entry["trip_id"]),
                         ("trip_created", "boss@club.example", copied["id"]))
        self.assertEqual(self.call("POST", new + "/signup", bob), {"status": "going"})

    def test_copy_of_a_cancelled_or_past_trip_is_open(self):
        cancelled = self.trip()
        self.call("POST", cancelled + "/cancel", self.boss, {"reason": "Flood"})
        copied = self.view(self.copy(cancelled))
        self.assertEqual((copied["cancelled"], copied["cancel_reason"]), (False, None))
        past = self.trip()
        self.pass_time(START + timedelta(days=1))
        self.assertEqual(self.view(self.copy(past))["title"], "Hill walk")

    def test_refusals_create_nothing(self):
        trip = self.trip()
        _, ann = self.member("ann")
        later = {"starts_at": clock.stamp(START)}
        for body in ({}, {"starts_at": None}, {"starts_at": "soon"},
                     {"starts_at": clock.stamp(NOW)},
                     {"starts_at": clock.stamp(NOW - timedelta(days=1))}):
            with self.subTest(body=body):
                self.refused("bad_request", "POST", trip + "/copy", self.boss, body)
        self.refused("not_found", "POST", "/trips/999/copy", self.boss, later)
        self.refused("not_allowed", "POST", trip + "/copy", ann, later)
        self.refused("not_logged_in", "POST", trip + "/copy", "", later)
        self.assertEqual(len(self.call("GET", "/trips?past=true", self.boss)["trips"]), 1)


class ReopenTripTests(Base):
    def booked_trip(self):
        """One place: ann has it and bob is waiting."""
        trip = self.trip()
        ann_id, ann = self.member("ann")
        _, bob = self.member("bob")
        self.call("POST", trip + "/signup", ann)
        self.call("POST", trip + "/signup", bob)
        self.new_mail()
        return trip, ann_id, ann, bob

    def cancel(self, trip):
        self.call("POST", trip + "/cancel", self.boss, {"reason": "Storm"})
        self.new_mail()

    def reopen(self, trip):
        self.assertEqual(self.call("POST", trip + "/reopen", self.boss), {})

    def test_bookings_come_back_and_each_is_told_once(self):
        trip, _, ann, bob = self.booked_trip()
        self.cancel(trip)
        self.reopen(trip)
        self.assertEqual(self.new_mail(), [("reopened", "ann"), ("reopened", "bob")])
        view = self.call("GET", trip, ann)
        self.assertEqual((view["cancelled"], view["cancel_reason"]), (False, None))
        self.assertEqual(view["me"], {"status": "going"})
        self.assertEqual(self.call("GET", trip, bob)["me"], {"status": "waiting", "position": 1})
        self.reopen(trip)
        self.assertEqual(self.new_mail(), [])

    def test_refused_after_the_start_and_for_members(self):
        trip, _, ann, _ = self.booked_trip()
        self.cancel(trip)
        self.refused("not_allowed", "POST", trip + "/reopen", ann)
        self.pass_time(START)
        self.refused("trip_started", "POST", trip + "/reopen", self.boss)
        self.assertTrue(self.call("GET", trip, ann)["cancelled"])
        self.assertEqual(self.new_mail(), [])

    def test_member_removed_while_cancelled_is_not_booked_again(self):
        trip, ann_id, _, bob = self.booked_trip()
        self.cancel(trip)
        self.call("DELETE", f"/members/{ann_id}", self.boss)
        self.member("ann")  # added again: the lost place is not given back
        self.reopen(trip)
        self.assertEqual(self.new_mail(), [("promoted", "bob"), ("reopened", "bob")])
        self.assertEqual(self.call("GET", trip, bob)["places_taken"], 1)

    def test_late_free_place_is_offered_again(self):
        trip, _, ann, bob = self.booked_trip()
        self.pass_time(START - timedelta(hours=20))
        self.call("POST", trip + "/dropout", ann)
        self.cancel(trip)
        self.reopen(trip)
        self.assertIn(("place_offered", "bob"), self.new_mail())
        self.assertEqual(self.call("GET", trip, bob)["me"]["status"], "offered")

    def test_reminder_missed_while_cancelled_goes_at_once_and_is_not_repeated(self):
        trip, _, _, _ = self.booked_trip()
        self.cancel(trip)
        self.pass_time(START - timedelta(days=1, hours=12))
        self.assertEqual(self.new_mail(), [])
        self.reopen(trip)
        self.assertIn(("reminder", "ann"), self.new_mail())
        self.cancel(trip)
        self.reopen(trip)
        self.assertEqual(self.new_mail(), [("reopened", "ann"), ("reopened", "bob")])

    def test_unsent_cancellation_does_not_follow_the_reopening(self):
        sent, down = [], [False]

        def send(message):
            if down[0]:
                raise OSError("mail is down")
            sent.append(message)

        sys.modules["flaky_mail"] = types.SimpleNamespace(send=send)
        self.addCleanup(sys.modules.pop, "flaky_mail")
        self.mail_sender = "flaky_mail"
        self.start()
        trip = self.trip()
        self.call("POST", trip + "/signup", self.boss)
        self.app.mailer.deliver_due()
        down[0] = True
        self.call("POST", trip + "/cancel", self.boss)
        self.app.mailer.deliver_due()  # fails, and would be retried
        down[0] = False
        sent.clear()
        self.reopen(trip)
        self.pass_time(NOW + timedelta(hours=2))
        self.assertEqual([m["kind"] for m in sent], ["reopened"])


class ReserveLimitTests(Base):
    def limit(self, trip, value):
        self.call("PATCH", trip, self.boss, {"reserve_limit": value})

    def view(self, trip):
        return self.call("GET", trip, self.boss)

    def test_default_set_cleared_and_listed(self):
        trip = self.trip()
        self.assertIsNone(self.view(trip)["reserve_limit"])
        for value in (0, 3, None):
            self.limit(trip, value)
            self.assertEqual(self.view(trip)["reserve_limit"], value)
            listed = self.call("GET", "/trips", self.boss)["trips"]
            self.assertEqual(listed[0]["reserve_limit"], value)

    def test_given_on_create_and_copied(self):
        made = self.call("POST", "/trips", self.boss, {
            "title": "Walk", "starts_at": clock.stamp(START), "places": 1, "reserve_limit": 2})
        trip = f"/trips/{made['id']}"
        self.assertEqual(self.view(trip)["reserve_limit"], 2)
        copied = self.call("POST", trip + "/copy", self.boss,
                           {"starts_at": clock.stamp(START + timedelta(days=7))})
        self.assertEqual(self.view(f"/trips/{copied['id']}")["reserve_limit"], 2)

    def test_bad_values_are_refused_and_nothing_changes(self):
        trip = self.trip()
        self.limit(trip, 2)
        for value in (-1, 1.5, 2.0, "2", True, []):
            with self.subTest(value=value):
                self.refused("bad_request", "PATCH", trip, self.boss, {"reserve_limit": value})
                self.refused("bad_request", "POST", "/trips", self.boss, {
                    "title": "Walk", "starts_at": clock.stamp(START), "places": 1,
                    "reserve_limit": value})
        self.assertEqual(self.view(trip)["reserve_limit"], 2)
        self.assertEqual(len(self.call("GET", "/trips", self.boss)["trips"]), 1)
        self.limit(trip, 10**30)  # too big for the database, but still a whole number

    def test_full_waiting_list_refuses_new_bookings_only(self):
        trip = self.trip()
        ann, bob, cat = [self.member(n)[1] for n in ("ann", "bob", "cat")]
        self.limit(trip, 1)
        self.call("POST", trip + "/signup", ann)
        self.call("POST", trip + "/signup", bob)
        self.new_mail()
        self.refused("waiting_list_full", "POST", trip + "/signup", cat)
        self.assertEqual(self.new_mail(), [])
        self.assertEqual(self.view(trip)["waiting"][0]["name"], "Bob Owen")
        self.assertEqual(len(self.view(trip)["waiting"]), 1)
        waiting = {"status": "waiting", "position": 1}
        self.assertEqual(self.call("POST", trip + "/signup", bob), waiting)
        self.assertEqual(self.call("POST", trip + "/signup", bob, {"guest_name": "Guy"}), waiting)

    def test_zero_means_no_waiting_list_and_lowering_removes_nobody(self):
        trip = self.trip()
        ann, bob, cat = [self.member(n)[1] for n in ("ann", "bob", "cat")]
        self.call("POST", trip + "/signup", ann)
        self.call("POST", trip + "/signup", bob)
        self.limit(trip, 0)
        self.assertEqual(len(self.view(trip)["waiting"]), 1)
        self.refused("waiting_list_full", "POST", trip + "/signup", cat)
        self.call("POST", trip + "/dropout", ann)
        self.assertEqual(self.call("GET", trip, bob)["me"]["status"], "going")
        self.refused("waiting_list_full", "POST", trip + "/signup", cat)
        self.call("POST", trip + "/dropout", bob)
        self.assertEqual(self.call("POST", trip + "/signup", cat), {"status": "going"})

    def test_older_database_gains_the_column(self):
        trip = self.trip()
        with self.app.db.transaction() as conn:
            conn.execute("ALTER TABLE trips DROP COLUMN reserve_limit")
        self.app.db.close()
        self.start()
        self.assertIsNone(self.view(trip)["reserve_limit"])
        self.limit(trip, 0)
        self.assertEqual(self.view(trip)["reserve_limit"], 0)


class ReminderTests(Base):
    def test_sent_at_nine_club_time_once_even_after_restart(self):
        trip = self.trip()
        _, ann = self.member("ann")
        self.call("POST", trip + "/signup", ann)
        self.new_mail()
        due = clock.parse("2027-05-09T08:00:00Z")  # 09:00 British Summer Time
        self.pass_time(due - timedelta(seconds=1))
        self.assertEqual(self.new_mail(), [])
        self.set_now(due + timedelta(hours=3))
        self.start()  # it fell due while the server was stopped
        self.pass_time(due + timedelta(hours=3))
        self.assertEqual(self.new_mail(), [("reminder", "ann")])
        self.pass_time(due + timedelta(hours=4))
        self.assertEqual(self.new_mail(), [])

    def test_background_thread_sends_it_without_any_request(self):
        trip = self.trip()
        _, ann = self.member("ann")
        self.call("POST", trip + "/signup", ann)
        self.new_mail()
        self.app.start_background()
        self.addCleanup(self.app.stop_background)
        self.set_now(clock.parse("2027-05-09T08:00:00Z"))
        deadline = time.monotonic() + 2
        arrived = []
        while not arrived and time.monotonic() < deadline:
            time.sleep(0.05)
            arrived = self.new_mail()
        self.assertEqual(arrived, [("reminder", "ann")])

    def test_late_signup_at_once_and_again_after_a_time_change(self):
        trip = self.trip(start=NOW + timedelta(hours=30))
        _, ann = self.member("ann")
        self.call("POST", trip + "/signup", ann)
        self.assertEqual(self.new_mail(), [("going", "ann"), ("reminder", "ann")])
        self.call("PATCH", trip, self.boss,
                  {"starts_at": clock.stamp(NOW + timedelta(hours=40))})
        self.assertEqual(self.new_mail(), [("reminder", "ann"), ("time_changed", "ann")])


class MemberAndPrivacyTests(Base):
    def test_members_see_short_names_only_and_hidden_people_are_left_off(self):
        trip = self.trip(places=5)
        ann_id, ann = self.member("ann")
        _, bob = self.member("bob")
        self.call("POST", trip + "/signup", ann, {"guest_name": "Guy"})
        self.assertNotIn("going", self.call("GET", trip, bob))
        self.call("POST", trip + "/signup", bob)
        self.assertEqual(self.call("GET", trip, bob)["going"], [{"name": "Ann O. + guest"}])
        self.call("PATCH", f"/members/{ann_id}", self.boss, {"hidden": True})
        view = self.call("GET", trip, bob)
        self.assertEqual((view["going"], view["places_taken"]), ([], 3))

    def test_duplicate_address_and_last_organiser(self):
        self.member("ann")
        self.refused("duplicate_email", "POST", "/members", self.boss,
                     {"email": " ANN@Club.example ", "name": "Other"})
        me = self.call("GET", "/me", self.boss)["member_id"]
        self.refused("last_organiser", "DELETE", f"/members/{me}", self.boss)
        self.refused("last_organiser", "PATCH", f"/members/{me}", self.boss, {"organiser": False})

    def test_removal_passes_the_place_on_and_erase_wipes_details(self):
        trip = self.trip()
        ann_id, ann = self.member("ann")
        _, bob = self.member("bob")
        self.call("POST", trip + "/signup", ann)
        self.call("POST", trip + "/signup", bob)
        self.new_mail()
        self.call("POST", f"/members/{ann_id}/erase", self.boss)
        self.assertEqual(self.new_mail(), [("promoted", "bob")])
        self.refused("not_logged_in", "GET", "/me", ann)
        self.assertNotIn("ann@", json.dumps(self.call("GET", "/log", self.boss)))

    def test_login_links_are_limited_and_do_not_reveal_members(self):
        self.new_mail()
        for _ in range(5):
            self.assertEqual(self.call("POST", "/login/request",
                                       body={"email": "nobody@club.example"}), {})
            self.call("POST", "/login/request", body={"email": "boss@club.example"})
        self.assertEqual(len(self.new_mail()), 2)  # one was used in setUp


class HttpTests(Base):
    """The HTTP layer, fed through an in-memory connection (no port needed)."""

    def exchange(self, method, path, body=b"", headers=""):
        request = (f"{method} {path} HTTP/1.1\r\nContent-Length: {len(body)}\r\n{headers}\r\n"
                   .encode() + body)
        replies = io.BytesIO()
        connection = types.SimpleNamespace(
            makefile=lambda *a, **k: io.BytesIO(request),
            sendall=replies.write,
            settimeout=lambda seconds: None,
        )
        with mock.patch("http.server.HTTPServer.server_bind"), \
                mock.patch("socketserver.TCPServer.server_activate"):
            server = make_server(self.app, 0)
        self.addCleanup(server.server_close)
        server.RequestHandlerClass(connection, ("127.0.0.1", 1), server)
        head, _, payload = replies.getvalue().partition(b"\r\n\r\n")
        return int(head.split()[1]), json.loads(payload)

    def test_statuses_and_json_bodies(self):
        self.assertEqual(self.exchange("GET", "/health"), (200, {}))
        status, reply = self.exchange("GET", "/trips?past=true",
                                      headers=f"Authorization: Bearer {self.boss}\r\n")
        self.assertEqual((status, reply), (200, {"trips": []}))
        for method, path, body, expected in (
            ("GET", "/trips", b"", (401, "not_logged_in")),
            ("POST", "/login/request", b"{oops", (400, "bad_request")),
            ("POST", "/login/request", b"[1]", (400, "bad_request")),
            ("PUT", "/trips", b"", (404, "not_found")),
        ):
            status, reply = self.exchange(method, path, body)
            self.assertEqual((status, reply["error"]), expected)


class MyTripsTests(Base):
    def mine(self, session):
        return self.call("GET", "/me/trips", session)["trips"]

    def test_lists_only_own_upcoming_uncancelled_trips_soonest_first(self):
        _, ann = self.member("ann")
        _, bob = self.member("bob")
        later = self.trip(start=START + timedelta(days=1))
        sooner = self.trip()
        cancelled = self.trip()
        dropped = self.trip()
        others = self.trip()
        for trip in (later, sooner, cancelled, dropped):
            self.call("POST", trip + "/signup", ann)
        self.call("POST", others + "/signup", bob)
        self.call("POST", cancelled + "/cancel", self.boss)
        self.call("POST", dropped + "/dropout", ann)

        first, second = self.mine(ann)
        self.assertEqual(first, {
            "id": int(sooner.rsplit("/", 1)[1]), "title": "Hill walk",
            "starts_at": clock.stamp(START), "meeting_point": "", "status": "going"})
        self.assertEqual(second["id"], int(later.rsplit("/", 1)[1]))
        self.assertEqual(self.mine(self.boss), [])

        self.set_now(START)  # a trip starting this very moment has started
        self.assertEqual([t["id"] for t in self.mine(ann)], [second["id"]])

    def test_waiting_and_offered_entries_have_a_position(self):
        trip = self.trip()
        _, ann = self.member("ann")
        _, bob = self.member("bob")
        _, cat = self.member("cat")
        for session in (ann, bob, cat):
            self.call("POST", trip + "/signup", session)
        (entry,) = self.mine(cat)
        self.assertEqual((entry["status"], entry["position"]), ("waiting", 2))

        self.set_now(START - timedelta(hours=12))
        self.call("POST", trip + "/dropout", ann)
        (entry,) = self.mine(cat)
        self.assertEqual((entry["status"], entry["position"]), ("offered", 2))

    def test_needs_a_login(self):
        self.refused("not_logged_in", "GET", "/me/trips")


class StatsTests(Base):
    def stats(self):
        return self.call("GET", "/stats", self.boss)

    def test_empty_club_has_only_the_first_organiser(self):
        self.assertEqual(self.stats(), {
            "members": 1, "upcoming_trips": 0, "places": 0, "places_taken": 0, "waiting": 0})

    def test_counts_guests_as_places_and_waiting_as_bookings(self):
        first = self.trip(places=2)
        second = self.trip(places=5, start=START + timedelta(days=1))
        _, ann = self.member("ann")
        _, bob = self.member("bob")
        self.call("POST", first + "/signup", ann, {"guest_name": "Guy"})
        self.call("POST", first + "/signup", bob, {"guest_name": "Gal"})
        self.call("POST", second + "/signup", ann)
        self.assertEqual(self.stats(), {
            "members": 3, "upcoming_trips": 2, "places": 7, "places_taken": 3, "waiting": 1})

    def test_leaves_out_cancelled_and_started_trips_and_removed_members(self):
        cancelled = self.trip(places=1)
        started = self.trip(places=1, start=NOW + timedelta(days=1))
        ann_id, ann = self.member("ann")
        bob_id, bob = self.member("bob")
        for trip in (cancelled, started):
            self.call("POST", trip + "/signup", ann)
            self.call("POST", trip + "/signup", bob)
        self.call("POST", cancelled + "/cancel", self.boss)
        self.set_now(NOW + timedelta(days=1))  # starting this very moment
        self.call("DELETE", f"/members/{ann_id}", self.boss)
        self.call("POST", f"/members/{bob_id}/erase", self.boss)
        self.assertEqual(self.stats(), {
            "members": 1, "upcoming_trips": 0, "places": 0, "places_taken": 0, "waiting": 0})

    def test_organisers_only(self):
        _, ann = self.member("ann")
        self.refused("not_allowed", "GET", "/stats", ann)
        self.refused("not_logged_in", "GET", "/stats")


class ChangeDetailsTests(Base):
    def test_organiser_corrects_details_and_bookings_stay(self):
        trip = self.trip()
        ann_id, ann = self.member("ann")
        self.call("POST", trip + "/signup", ann)
        path = f"/members/{ann_id}"
        self.assertEqual(handle(self.app, "PATCH", path, self.boss,
                                {"name": "Anne Owen", "phone": "0800",
                                 "email": "anne@club.example"})[0], 200)
        me = self.call("GET", "/me", ann)
        self.assertEqual((me["name"], me["phone"], me["email"]),
                         ("Anne Owen", "0800", "anne@club.example"))
        self.assertEqual(self.call("GET", trip, ann)["me"], {"status": "going"})

    def test_values_are_checked_and_addresses_stay_unique(self):
        ann_id, _ = self.member("ann")
        self.member("bob")
        path = f"/members/{ann_id}"
        for body in ({"name": "  "}, {"email": "nonsense"}, {"phone": 7}):
            self.refused("bad_request", "PATCH", path, self.boss, body)
        self.refused("duplicate_email", "PATCH", path, self.boss,
                     {"email": " BOB@Club.example "})
        self.call("PATCH", path, self.boss, {"email": "Ann@Club.example"})

    def test_missing_or_removed_member_is_not_found(self):
        ann_id, _ = self.member("ann")
        self.call("DELETE", f"/members/{ann_id}", self.boss)
        for member_id in (ann_id, 999):
            self.refused("not_found", "PATCH", f"/members/{member_id}", self.boss,
                         {"name": "New"})

    def test_login_moves_to_the_new_address(self):
        ann_id, _ = self.member("ann")
        self.new_mail()
        self.call("POST", "/login/request", body={"email": "ann@club.example"})
        (name,) = set(self.outbox()) - self.seen
        old_token = self.outbox()[name]["body"].split("token=")[1].split()[0]
        self.new_mail()
        self.call("PATCH", f"/members/{ann_id}", self.boss, {"email": "anne@club.example"})
        self.refused("not_logged_in", "POST", "/login", "", {"token": old_token})
        self.call("POST", "/login/request", body={"email": "ann@club.example"})
        self.assertEqual(self.new_mail(), [])
        self.login("anne@club.example")

    def test_unsent_mail_follows_the_new_address(self):
        sent, down = [], [True]

        def send(message):
            if down[0]:
                raise OSError("mail is down")
            sent.append((message["kind"], message["to"]))

        sys.modules["flaky_mail"] = types.SimpleNamespace(send=send)
        self.addCleanup(sys.modules.pop, "flaky_mail")
        self.mail_sender = "flaky_mail"
        self.start()
        made = self.call("POST", "/members", self.boss,
                         {"email": "ann@club.example", "name": "Ann"})
        self.call("POST", "/login/request", body={"email": "ann@club.example"})
        self.app.mailer.deliver_due()
        self.call("PATCH", f"/members/{made['id']}", self.boss, {"email": "anne@club.example"})
        down[0] = False
        self.pass_time(NOW + timedelta(hours=1))
        self.assertEqual(sent, [("welcome", "anne@club.example")])


class SignupClosingTests(Base):
    CLOSES = START - timedelta(hours=36)

    def configure(self, value):
        (self.data / "config.json").write_text(json.dumps({"signup_closes_hours": value}))
        self.start()

    def test_open_until_the_start_by_default(self):
        trip = self.trip()
        _, ann = self.member("ann")
        self.set_now(START - timedelta(seconds=1))
        self.assertEqual(self.call("POST", trip + "/signup", ann), {"status": "going"})

    def test_refused_only_when_less_than_that_long_before_the_start(self):
        self.configure(36)
        trip = self.trip(places=5)
        _, ann = self.member("ann")
        bob_id, bob = self.member("bob")
        self.set_now(self.CLOSES)
        self.assertEqual(self.call("POST", trip + "/signup", ann), {"status": "going"})
        self.set_now(self.CLOSES + timedelta(seconds=1))
        self.new_mail()
        self.refused("signups_closed", "POST", trip + "/signup", bob)
        self.refused("signups_closed", "POST", trip + "/signup", self.boss, {"member_id": bob_id})
        self.assertEqual(self.call("GET", trip, ann)["places_taken"], 1)
        self.assertEqual(self.new_mail(), [])
        self.set_now(START)
        self.refused("trip_started", "POST", trip + "/signup", bob)

    def test_repeating_is_harmless_but_a_guest_cannot_be_added(self):
        self.configure(36)
        trip = self.trip(places=5)
        _, ann = self.member("ann")
        _, bob = self.member("bob")
        self.call("POST", trip + "/signup", ann)
        self.call("POST", trip + "/signup", bob, {"guest_name": "Guy"})
        self.set_now(self.CLOSES + timedelta(hours=1))
        self.assertEqual(self.call("POST", trip + "/signup", ann), {"status": "going"})
        self.assertEqual(self.call("POST", trip + "/signup", bob, {"guest_name": "guy"}),
                         {"status": "going"})
        self.refused("signups_closed", "POST", trip + "/signup", ann, {"guest_name": "Gil"})
        self.assertEqual(self.call("GET", trip, ann)["places_taken"], 3)

    def test_dropping_out_and_accepting_still_work(self):
        self.configure(36)
        trip = self.trip()
        _, ann = self.member("ann")
        _, bob = self.member("bob")
        self.call("POST", trip + "/signup", ann)
        self.call("POST", trip + "/signup", bob)
        self.set_now(START - timedelta(hours=12))
        self.assertEqual(self.call("POST", trip + "/dropout", ann), {"status": "not_going"})
        self.assertEqual(self.call("POST", trip + "/accept", bob), {"status": "going"})

    def test_waiting_list_still_moves_up(self):
        self.configure(36)
        trip = self.trip()
        _, ann = self.member("ann")
        _, bob = self.member("bob")
        self.call("POST", trip + "/signup", ann)
        self.call("POST", trip + "/signup", bob)
        self.set_now(START - timedelta(hours=30))
        self.call("POST", trip + "/dropout", ann)
        self.assertEqual(self.call("GET", trip, bob)["me"], {"status": "going"})

    def test_fractions_and_very_large_numbers_are_accepted(self):
        _, ann = self.member("ann")
        trip = self.trip()
        self.configure(10**400)
        self.refused("signups_closed", "POST", trip + "/signup", ann)
        self.configure(1.5)
        self.set_now(START - timedelta(hours=1.5))
        self.assertEqual(self.call("POST", trip + "/signup", ann), {"status": "going"})

    def test_bad_value_stops_the_start(self):
        for value in (-1, -0.5, "12", None, True, [], float("nan"), float("inf")):
            with self.subTest(value=value):
                with self.assertRaisesRegex(ConfigError, "signup_closes_hours"):
                    self.configure(value)


class MailAndSettingsTests(Base):
    def test_broken_template_falls_back_and_is_logged(self):
        (self.templates / "welcome.txt").write_text("Subject: Hi\n\n$nonsense\n")
        self.call("POST", "/members", self.boss, {"email": "ann@club.example", "name": "Ann"})
        bodies = [m["body"] for m in self.outbox().values() if m["kind"] == "welcome"]
        self.assertIn("You have been added", bodies[0])
        self.assertIn("welcome.txt", (self.data / "error.log").read_text())

    def test_bad_setting_stops_the_start(self):
        (self.data / "config.json").write_text('{"reminder_hour": 24}')
        with self.assertRaisesRegex(ConfigError, "reminder_hour"):
            self.start()

    def test_failed_mail_is_kept_retried_and_then_given_up(self):
        def send(message):
            raise OSError("mail is down")

        sys.modules["broken_mail"] = types.SimpleNamespace(send=send)
        self.addCleanup(sys.modules.pop, "broken_mail")
        self.mail_sender = "broken_mail"
        self.start()
        self.call("POST", "/members", self.boss, {"email": "ann@club.example", "name": "Ann"})
        self.app.mailer.deliver_due()
        (failure,) = self.call("GET", "/mail/failures", self.boss)["failures"]
        self.assertEqual((failure["attempts"], failure["retrying"]), (1, True))
        self.pass_time(NOW + timedelta(hours=25))
        (failure,) = self.call("GET", "/mail/failures", self.boss)["failures"]
        self.assertEqual((failure["attempts"], failure["retrying"]), (2, False))


if __name__ == "__main__":
    unittest.main()
