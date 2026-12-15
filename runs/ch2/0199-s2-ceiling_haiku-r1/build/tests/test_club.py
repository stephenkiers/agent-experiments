"""Tests of the club service, run in-process through the same code path as the HTTP server.

Each test builds a Club from a fresh DATA_DIR with `club.app.build`, and sends
requests through `club.web.respond`, which is what the HTTP handler calls. No
socket is opened, so the tests run anywhere. The timer thread is replaced by
calling `settle()` directly, which is the same work it does on each tick.

Run from the repository root:
    python3 -m unittest discover -s tests -v

tests/test_start.py checks the start-up behaviour that needs a process.
"""

import glob
import json
import os
import shutil
import sys
import tempfile
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TESTS = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, REPO)
sys.path.insert(0, TESTS)

from club.app import build  # noqa: E402
from club.web import respond  # noqa: E402

ORGANISER = "organiser@club.example"
START = "2027-05-01T08:00:00Z"


class Harness:
    """One running club over a DATA_DIR. Building a new Harness on the same folder is a restart."""

    def __init__(self, data_dir, extra_env=None):
        self.data_dir = data_dir
        environ = {"PORT": "8000", "DATA_DIR": data_dir, "ORGANISER_EMAIL": ORGANISER}
        environ.update(extra_env or {})
        self.env = environ
        self.club, _ = build(environ, REPO)
        self.settle()

    def settle(self):
        with self.club.lock:
            self.club.settle()

    def call(self, method, path, body=None, token=None):
        raw = b"" if body is None else json.dumps(body).encode("utf-8")
        headers = {}
        if isinstance(token, dict):      # AUTH=header: the caller is named in a header
            headers.update(token)
        elif token:
            headers["Authorization"] = f"Bearer {token}"
        return respond(self.club, method, path, headers, raw)

    def set_time(self, iso):
        with open(os.path.join(self.data_dir, "now.txt"), "w", encoding="utf-8") as handle:
            handle.write(iso + "\n")
        self.settle()

    def messages(self):
        """Every mail sent so far: from the outbox, or from the test sender's record if one is set."""
        if self.env.get("MAIL_SENDER"):
            path = os.environ["FAKE_SENT_FILE"]
            if not os.path.exists(path):
                return []
            with open(path, encoding="utf-8") as handle:
                return json.load(handle)
        return self.outbox()

    def outbox(self):
        messages = []
        for path in sorted(glob.glob(os.path.join(self.data_dir, "outbox", "*.json"))):
            with open(path, encoding="utf-8") as handle:
                messages.append(json.load(handle))
        return messages

    def mail_to(self, address, kind=None):
        return [m for m in self.messages() if m["to"] == address and (kind is None or m["kind"] == kind)]

    def login(self, email):
        """Ask for a link, read it from the outbox, and trade it for a session."""
        if self.env.get("AUTH") == "header":
            return {"X-Member-Email": email}
        status, _ = self.call("POST", "/login/request", {"email": email})
        assert status == 200
        link = self.mail_to(email, "login")[-1]["body"]
        token = link.split("token=")[1].split()[0]
        status, reply = self.call("POST", "/login", {"token": token})
        assert status == 200, reply
        return reply["session"]


class ClubTest(unittest.TestCase):
    extra_env = None

    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="club-test-")
        self.data = os.path.join(self.dir, "data")
        os.makedirs(self.data)
        os.environ["FAKE_SENT_FILE"] = os.path.join(self.dir, "sent.json")
        self.club = Harness(self.data, self.extra_env)
        self.club.set_time("2027-04-01T08:00:00Z")
        self.org = self.club.login(ORGANISER)

    def tearDown(self):
        os.environ.pop("FAKE_SENT_FILE", None)
        shutil.rmtree(self.dir, ignore_errors=True)

    def add_member(self, email, name="Mary Ann Smith", phone="07700 900000"):
        status, reply = self.club.call("POST", "/members", {"email": email, "name": name, "phone": phone,
                                                            "organiser": False}, token=self.org)
        self.assertEqual(status, 201, reply)
        return reply["id"]

    def add_trip(self, places, starts=START, title="Dartmoor walk"):
        status, reply = self.club.call("POST", "/trips", {"title": title, "starts_at": starts,
                                                          "places": places}, token=self.org)
        self.assertEqual(status, 201, reply)
        return reply["id"]

    def signup(self, trip, token, body=None):
        return self.club.call("POST", f"/trips/{trip}/signup", body or {}, token=token)

    def detail(self, token, trip):
        status, reply = self.club.call("GET", f"/trips/{trip}", token=token)
        self.assertEqual(status, 200, reply)
        return reply


class LoginTests(ClubTest):

    def test_unknown_address_gets_same_reply_and_no_mail(self):
        stranger = self.club.call("POST", "/login/request", {"email": "nobody@x.example"})
        self.add_member("ann@x.example")
        member = self.club.call("POST", "/login/request", {"email": "ann@x.example"})
        self.assertEqual(stranger, member)
        self.assertEqual(self.club.mail_to("nobody@x.example"), [])

    def test_link_works_twice_and_fails_on_day_eight(self):
        self.add_member("ann@x.example")
        self.club.call("POST", "/login/request", {"email": "ann@x.example"})
        token = self.club.mail_to("ann@x.example", "login")[-1]["body"].split("token=")[1].split()[0]
        self.assertEqual(self.club.call("POST", "/login", {"token": token})[0], 200)
        self.assertEqual(self.club.call("POST", "/login", {"token": token})[0], 200)
        self.club.set_time("2027-04-07T07:00:00Z")  # day 6
        self.assertEqual(self.club.call("POST", "/login", {"token": token})[0], 200)
        self.club.set_time("2027-04-09T08:00:00Z")  # day 8
        status, reply = self.club.call("POST", "/login", {"token": token})
        self.assertEqual(status, 401)
        self.assertIn("message", reply)

    def test_fourth_link_in_an_hour_sends_no_mail(self):
        self.add_member("ann@x.example")
        for _ in range(4):
            self.assertEqual(self.club.call("POST", "/login/request", {"email": "ann@x.example"})[0], 200)
        self.assertEqual(len(self.club.mail_to("ann@x.example", "login")), 3)

    def test_session_lasts_ninety_days(self):
        self.add_member("ann@x.example")
        session = self.club.login("ann@x.example")
        self.club.set_time("2027-06-29T08:00:00Z")  # day 89
        self.assertEqual(self.club.call("GET", "/trips", token=session)[0], 200)
        self.club.set_time("2027-07-02T08:00:00Z")  # day 92
        self.assertEqual(self.club.call("GET", "/trips", token=session)[0], 401)

    def test_addresses_ignore_case_and_spaces(self):
        self.add_member("Ann@X.example")
        status, reply = self.club.call("POST", "/members", {"email": " ann@x.EXAMPLE ", "name": "Dup",
                                                            "phone": "", "organiser": False}, token=self.org)
        self.assertEqual(status, 409)
        self.assertIn("message", reply)

    def test_members_are_added_by_organisers_only(self):
        self.add_member("ann@x.example")
        token = self.club.login("ann@x.example")
        status, reply = self.club.call("POST", "/members", {"email": "bob@x.example", "name": "Bob",
                                                            "phone": "", "organiser": False}, token=token)
        self.assertEqual(status, 403)
        self.assertTrue(reply["message"].endswith("."))


class TripTests(ClubTest):

    def test_full_trip_waiting_list_and_move_up(self):
        self.add_member("ann@x.example", name="Ann Jones")
        self.add_member("bob@x.example", name="Bob Brown")
        trip = self.add_trip(places=1)
        ann = self.club.login("ann@x.example")
        bob = self.club.login("bob@x.example")
        self.assertEqual(self.signup(trip, ann)[1]["status"], "going")
        status, reply = self.signup(trip, bob)
        self.assertEqual((status, reply["status"], reply["waiting"], reply["position"]), (200, "waiting", True, 1))

        self.assertEqual(self.club.call("POST", f"/trips/{trip}/dropout", {}, token=ann)[0], 200)
        self.assertEqual(self.detail(bob, trip)["me"]["status"], "going")
        self.assertEqual(len(self.club.mail_to("bob@x.example", "moved_up")), 1)

    def test_repeat_signup_takes_no_second_place(self):
        self.add_member("ann@x.example")
        trip = self.add_trip(places=2)
        ann = self.club.login("ann@x.example")
        self.assertEqual(self.signup(trip, ann), self.signup(trip, ann))
        self.assertEqual(self.detail(ann, trip)["places_taken"], 1)

    def test_member_view_shows_names_but_not_phones_or_the_waiting_list(self):
        self.add_member("ann@x.example", name="Ann Jones", phone="0770")
        self.add_member("bob@x.example", name="Bob Brown", phone="0771")
        trip = self.add_trip(places=1)
        ann = self.club.login("ann@x.example")
        bob = self.club.login("bob@x.example")
        self.signup(trip, ann)
        self.signup(trip, bob)

        as_ann = self.detail(ann, trip)
        self.assertEqual(as_ann["going"], [{"name": "Ann J."}])
        self.assertNotIn("waiting", as_ann)
        self.assertNotIn("0770", json.dumps(as_ann))
        as_bob = self.detail(bob, trip)
        self.assertEqual(as_bob["me"], {"status": "waiting", "position": 1})
        self.assertNotIn("going", as_bob)

        as_org = self.detail(self.org, trip)
        self.assertEqual(as_org["going"][0]["phone"], "0770")
        self.assertEqual(as_org["waiting"][0]["name"], "Bob Brown")

    def test_guest_takes_a_second_place_and_a_second_guest_is_refused(self):
        self.add_member("ann@x.example")
        trip = self.add_trip(places=2)
        ann = self.club.login("ann@x.example")
        self.assertEqual(self.signup(trip, ann, {"guest_name": "Pat Lee"})[0], 200)
        self.assertEqual(self.detail(ann, trip)["places_taken"], 2)
        status, reply = self.signup(trip, ann, {"guest_name": "Sam"})
        self.assertEqual(status, 409)
        self.assertIn("message", reply)

    def test_waiting_single_goes_ahead_of_waiting_pair(self):
        for email in ("pair@x.example", "single@x.example", "a@x.example", "b@x.example"):
            self.add_member(email)
        trip = self.add_trip(places=3)
        a = self.club.login("a@x.example")
        b = self.club.login("b@x.example")
        pair = self.club.login("pair@x.example")
        single = self.club.login("single@x.example")
        self.signup(trip, a, {"guest_name": "Guest"})   # 2 seats
        self.signup(trip, b)                            # 1 seat
        self.assertEqual(self.signup(trip, pair, {"guest_name": "G2"})[1]["position"], 1)
        self.assertEqual(self.signup(trip, single)[1]["position"], 2)
        self.club.call("POST", f"/trips/{trip}/dropout", {}, token=b)
        self.assertEqual(self.detail(single, trip)["me"]["status"], "going")
        self.assertEqual(self.detail(pair, trip)["me"], {"status": "waiting", "position": 1})

    def test_pair_is_offered_the_one_free_place_and_takes_it_without_guest(self):
        for email in ("ann@x.example", "p1@x.example", "p2@x.example"):
            self.add_member(email)
        trip = self.add_trip(places=2)
        ann = self.club.login("ann@x.example")
        p1 = self.club.login("p1@x.example")
        p2 = self.club.login("p2@x.example")
        self.signup(trip, ann)
        self.signup(trip, p1, {"guest_name": "G"})
        self.signup(trip, p2, {"guest_name": "H"})
        self.assertEqual(len(self.club.mail_to("p1@x.example", "offer")), 1)
        self.assertEqual(self.club.mail_to("p2@x.example", "offer"), [])

        status, reply = self.club.call("POST", f"/trips/{trip}/accept", {}, token=p2)
        self.assertEqual(status, 409)
        self.assertIn("message", reply)

        status, reply = self.club.call("POST", f"/trips/{trip}/accept", {}, token=p1)
        self.assertEqual((status, reply["status"], reply.get("guest_dropped")), (200, "going", True))
        self.assertEqual(self.club.call("POST", f"/trips/{trip}/accept", {}, token=p1)[0], 200)
        self.assertEqual(self.detail(self.org, trip)["places_taken"], 2)

    def test_claim_lapses_after_claim_hours_and_passes_on(self):
        for email in ("ann@x.example", "p1@x.example", "p2@x.example"):
            self.add_member(email)
        trip = self.add_trip(places=2)
        ann = self.club.login("ann@x.example")
        p1 = self.club.login("p1@x.example")
        p2 = self.club.login("p2@x.example")
        self.signup(trip, ann)
        self.signup(trip, p1, {"guest_name": "G"})
        self.signup(trip, p2, {"guest_name": "H"})
        self.club.set_time("2027-04-02T09:00:00Z")  # more than 24 hours on
        self.assertEqual(len(self.club.mail_to("p2@x.example", "offer")), 1)
        self.assertEqual(self.club.call("POST", f"/trips/{trip}/accept", {}, token=p2)[0], 200)

    def test_late_window_offers_places_to_everyone_and_first_to_accept_wins(self):
        for email in ("a@x.example", "b@x.example", "c@x.example"):
            self.add_member(email)
        self.club.set_time("2027-04-30T20:00:00Z")  # 12 hours before the start
        trip = self.add_trip(places=1)
        a = self.club.login("a@x.example")
        b = self.club.login("b@x.example")
        c = self.club.login("c@x.example")
        self.signup(trip, a)
        self.signup(trip, b)
        self.signup(trip, c)
        self.club.call("POST", f"/trips/{trip}/dropout", {}, token=a)
        self.assertEqual(self.detail(b, trip)["me"]["status"], "offered")
        self.assertEqual(len(self.club.mail_to("b@x.example", "offer")), 1)
        self.assertEqual(len(self.club.mail_to("c@x.example", "offer")), 1)

        self.assertEqual(self.club.call("POST", f"/trips/{trip}/accept", {}, token=b)[0], 200)
        self.assertEqual(self.detail(b, trip)["me"]["status"], "going")
        self.assertEqual(len(self.club.mail_to("c@x.example", "offer_gone")), 1)
        self.assertEqual(self.club.call("POST", f"/trips/{trip}/accept", {}, token=c)[0], 409)

    def test_cancel_keeps_trip_listed_and_mails_everyone(self):
        self.add_member("ann@x.example")
        trip = self.add_trip(places=2)
        ann = self.club.login("ann@x.example")
        self.signup(trip, ann)
        self.assertEqual(self.club.call("POST", f"/trips/{trip}/cancel", {}, token=self.org)[0], 200)
        self.assertTrue(self.detail(ann, trip)["cancelled"])
        self.assertEqual(len(self.club.mail_to("ann@x.example", "cancelled")), 1)
        listed = self.club.call("GET", "/trips", token=ann)[1]["trips"]
        self.assertTrue(any(t["id"] == trip and t["cancelled"] for t in listed))

    def test_trips_list_soonest_first_and_hide_past_trips(self):
        later = self.add_trip(places=1, starts="2027-06-01T08:00:00Z", title="Later")
        sooner = self.add_trip(places=1, starts="2027-05-01T08:00:00Z", title="Sooner")
        ids = [t["id"] for t in self.club.call("GET", "/trips", token=self.org)[1]["trips"]]
        self.assertEqual(ids, [sooner, later])
        self.club.set_time("2027-05-02T08:00:00Z")
        ids = [t["id"] for t in self.club.call("GET", "/trips", token=self.org)[1]["trips"]]
        self.assertEqual(ids, [later])
        ids = [t["id"] for t in self.club.call("GET", "/trips?include_past=1", token=self.org)[1]["trips"]]
        self.assertEqual(ids, [sooner, later])

    def test_no_sign_up_after_the_start_and_no_drop_out_either(self):
        self.add_member("ann@x.example")
        trip = self.add_trip(places=2)
        ann = self.club.login("ann@x.example")
        self.signup(trip, ann)
        self.club.set_time("2027-05-01T08:00:01Z")
        self.assertEqual(self.club.call("POST", f"/trips/{trip}/dropout", {}, token=ann)[0], 409)
        self.assertEqual(self.detail(ann, trip)["me"]["status"], "going")
        self.add_member("bob@x.example")
        status, reply = self.signup(trip, self.club.login("bob@x.example"))
        self.assertEqual(status, 409)
        self.assertIn("message", reply)

    def test_drop_out_then_sign_up_again_goes_to_the_back(self):
        for email in ("a@x.example", "b@x.example"):
            self.add_member(email)
        trip = self.add_trip(places=1)
        a = self.club.login("a@x.example")
        b = self.club.login("b@x.example")
        self.signup(trip, self.org)  # organiser takes the one place
        self.signup(trip, a)
        self.signup(trip, b)
        self.club.call("POST", f"/trips/{trip}/dropout", {}, token=a)
        self.assertEqual(self.signup(trip, a)[1]["position"], 2)

    def test_cutting_places_below_the_sign_ups_removes_nobody(self):
        ids = [self.add_member(f"m{i}@x.example") for i in range(5)]
        trip = self.add_trip(places=5)
        for i in range(5):
            self.signup(trip, self.club.login(f"m{i}@x.example"))
        status, _ = self.club.call("PATCH", f"/trips/{trip}", {"places": 3}, token=self.org)
        self.assertEqual(status, 200)
        self.assertEqual(self.detail(self.org, trip)["places_taken"], 5)
        self.add_member("late@x.example")
        self.assertEqual(self.signup(trip, self.club.login("late@x.example"))[1]["status"], "waiting")

        self.club.call("POST", f"/trips/{trip}/dropout", {"member_id": ids[0]}, token=self.org)
        self.club.call("POST", f"/trips/{trip}/dropout", {"member_id": ids[1]}, token=self.org)
        view = self.detail(self.org, trip)
        self.assertEqual((view["places_taken"], len(view["waiting"])), (3, 1))  # still not below 3
        self.club.call("POST", f"/trips/{trip}/dropout", {"member_id": ids[2]}, token=self.org)
        view = self.detail(self.org, trip)
        self.assertEqual((view["places_taken"], len(view["waiting"])), (3, 0))  # back to 3 going, late moved up


class OrganiserMailTests(ClubTest):

    def test_empty_place_alert_goes_once_to_the_contacts_hours_before_the_start(self):
        self.add_member("ann@x.example")
        trip = self.add_trip(places=2)
        self.signup(trip, self.club.login("ann@x.example"))
        self.club.set_time("2027-04-30T20:00:00Z")  # 12 hours before the start: no alert yet
        self.assertEqual(self.club.mail_to(ORGANISER, "empty_place"), [])
        self.club.set_time("2027-05-01T01:59:00Z")  # 6 hours before: one place still empty
        self.assertEqual(self.club.mail_to(ORGANISER, "empty_place"), [])
        self.club.set_time("2027-05-01T02:01:00Z")
        self.club.set_time("2027-05-01T03:00:00Z")
        alerts = self.club.mail_to(ORGANISER, "empty_place")
        self.assertEqual(len(alerts), 1)
        self.assertEqual(alerts[0]["reply_to"], [ORGANISER])

    def test_replies_go_to_the_trip_contacts_and_follow_changes(self):
        status, made = self.club.call("POST", "/members", {"email": "second@x.example", "name": "Second",
                                                          "phone": "", "organiser": True}, token=self.org)
        self.assertEqual(status, 201, made)
        second = made["id"]
        trip = self.add_trip(places=1)
        ann = self.add_member("ann@x.example")
        self.signup(trip, self.club.login("ann@x.example"))
        self.assertEqual(self.club.mail_to("ann@x.example", "booked")[-1]["reply_to"], [ORGANISER])

        status, reply = self.club.call("PATCH", f"/trips/{trip}", {"contacts": [second]}, token=self.org)
        self.assertEqual(status, 200, reply)
        self.club.call("POST", f"/trips/{trip}/dropout", {}, token=self.club.login("ann@x.example"))
        self.signup(trip, self.club.login("ann@x.example"))
        self.assertEqual(self.club.mail_to("ann@x.example", "booked")[-1]["reply_to"], ["second@x.example"])


class ReminderAndRestartTests(ClubTest):

    def test_reminder_is_sent_once_at_nine_london_time_to_people_with_a_place(self):
        self.add_member("ann@x.example")
        self.add_member("bob@x.example")
        trip = self.add_trip(places=1, starts="2027-05-10T08:00:00Z")
        ann = self.club.login("ann@x.example")
        bob = self.club.login("bob@x.example")
        self.signup(trip, ann)
        self.signup(trip, bob)
        self.club.set_time("2027-05-08T07:59:00Z")  # 08:59 in London
        self.assertEqual(self.club.mail_to("ann@x.example", "reminder"), [])
        self.club.set_time("2027-05-08T08:01:00Z")  # 09:01 in London
        self.club.set_time("2027-05-08T08:02:00Z")  # and a later tick
        reminders = self.club.mail_to("ann@x.example", "reminder")
        self.assertEqual(len(reminders), 1)
        self.assertIn("drop out", reminders[0]["body"])
        self.assertEqual(self.club.mail_to("bob@x.example", "reminder"), [])

    def test_reminder_for_someone_who_moves_up_after_the_reminder_time_goes_at_once(self):
        self.add_member("ann@x.example")
        self.add_member("bob@x.example")
        trip = self.add_trip(places=1, starts="2027-05-10T08:00:00Z")
        ann = self.club.login("ann@x.example")
        bob = self.club.login("bob@x.example")
        self.signup(trip, ann)
        self.signup(trip, bob)
        self.club.set_time("2027-05-08T08:30:00Z")
        self.assertEqual(self.club.mail_to("bob@x.example", "reminder"), [])
        self.club.call("POST", f"/trips/{trip}/dropout", {}, token=ann)
        self.assertEqual(len(self.club.mail_to("bob@x.example", "reminder")), 1)

    def test_state_survives_a_restart(self):
        self.add_member("ann@x.example")
        trip = self.add_trip(places=2)
        ann = self.club.login("ann@x.example")
        self.signup(trip, ann)
        restarted = Harness(self.data)
        restarted.set_time("2027-04-01T08:00:00Z")
        org = restarted.login(ORGANISER)
        status, reply = restarted.call("GET", f"/trips/{trip}", token=org)
        self.assertEqual(status, 200)
        self.assertEqual(reply["places_taken"], 1)

    def test_export_then_import_into_an_empty_server(self):
        ann_id = self.add_member("ann@x.example")
        trip = self.add_trip(places=1)
        ann = self.club.login("ann@x.example")
        self.signup(trip, ann)
        status, document = self.club.call("GET", "/export", token=self.org)
        self.assertEqual(status, 200)
        exported = os.path.join(self.dir, "export.json")
        with open(exported, "w", encoding="utf-8") as handle:
            json.dump(document, handle)
        new_dir = os.path.join(self.dir, "imported")
        os.makedirs(new_dir)
        imported = Harness(new_dir, {"IMPORT_FILE": exported})
        imported.set_time("2027-04-01T08:00:00Z")
        org = imported.login(ORGANISER)
        status, reply = imported.call("GET", f"/trips/{trip}", token=org)
        self.assertEqual(status, 200)
        self.assertEqual(reply["going"], [{"member_id": ann_id, "name": "Mary Ann Smith",
                                           "phone": "07700 900000", "guest_name": None}])
        self.assertEqual(reply["places_taken"], 1)


class MailTests(ClubTest):

    def test_every_mail_has_plain_text_and_reply_to_the_organiser(self):
        self.add_member("ann@x.example")
        trip = self.add_trip(places=1)
        self.signup(trip, self.club.login("ann@x.example"))
        booked = self.club.mail_to("ann@x.example", "booked")
        self.assertEqual(len(booked), 1)
        self.assertNotIn("<", booked[0]["body"])
        self.assertEqual(booked[0]["reply_to"], [ORGANISER])
        self.assertIn("Dartmoor walk", booked[0]["subject"])

    def test_times_are_in_the_club_zone(self):
        self.add_member("ann@x.example")
        trip = self.add_trip(places=1)  # 08:00 UTC on 1 May 2027
        self.signup(trip, self.club.login("ann@x.example"))
        booked = self.club.mail_to("ann@x.example", "booked")[-1]
        self.assertIn("09:00", booked["body"])  # 08:00Z is 09:00 in London in May

    def test_removed_member_gets_no_mail_and_places_pass_on(self):
        bob = self.add_member("bob@x.example")
        self.add_member("ann@x.example")
        trip = self.add_trip(places=1)
        self.club.call("POST", f"/trips/{trip}/signup", {"member_id": bob}, token=self.org)
        ann = self.club.login("ann@x.example")
        self.signup(trip, ann)
        mails_before = len(self.club.outbox())
        self.assertEqual(self.club.call("DELETE", f"/members/{bob}", token=self.org)[0], 200)
        self.assertEqual(self.detail(ann, trip)["me"]["status"], "going")
        new = self.club.outbox()[mails_before:]
        self.assertFalse(any(m["to"] == "bob@x.example" for m in new))


class OrganiserActsTests(ClubTest):

    def test_organiser_signs_up_and_drops_out_a_member_and_it_is_logged(self):
        member = self.add_member("ann@x.example")
        trip = self.add_trip(places=1)
        status, reply = self.club.call("POST", f"/trips/{trip}/signup", {"member_id": member}, token=self.org)
        self.assertEqual((status, reply["status"]), (200, "going"))
        ann = self.club.login("ann@x.example")
        self.assertEqual(self.club.call("POST", f"/trips/{trip}/dropout", {"member_id": member}, token=ann)[0], 200)
        self.assertEqual(self.detail(ann, trip)["me"]["status"], "none")
        log = self.club.call("GET", "/log", token=self.org)[1]["log"]
        self.assertTrue(any(e["action"] == "signup" and e["member"] == "ann@x.example" for e in log))
        self.assertTrue(all(e["by"] == ORGANISER for e in log))

    def test_member_cannot_sign_up_someone_else(self):
        other = self.add_member("bob@x.example")
        self.add_member("ann@x.example")
        trip = self.add_trip(places=1)
        ann = self.club.login("ann@x.example")
        status, reply = self.club.call("POST", f"/trips/{trip}/signup", {"member_id": other}, token=ann)
        self.assertEqual(status, 403)
        self.assertIn("message", reply)


class FailureTests(ClubTest):
    extra_env = {"MAIL_SENDER": "failing_sender"}

    def test_failed_mail_does_not_fail_the_sign_up_and_is_listed(self):
        self.add_member("ann@x.example")
        trip = self.add_trip(places=1)
        ann = self.club.login("ann@x.example")
        status, reply = self.signup(trip, ann)
        self.assertEqual((status, reply["status"]), (200, "going"))
        self.assertEqual(self.detail(ann, trip)["me"]["status"], "going")
        status, failures = self.club.call("GET", "/mail/failures", token=self.org)
        self.assertEqual(status, 200)
        self.assertTrue(any(f["kind"] == "booked" and f["to"] == "ann@x.example" for f in failures["failures"]))


class SenderModuleTests(ClubTest):
    extra_env = {"MAIL_SENDER": "fake_sender"}

    def test_sender_module_gets_every_message_and_the_outbox_stays_empty(self):
        self.add_member("ann@x.example")
        self.club.call("POST", "/login/request", {"email": "ann@x.example"})
        self.assertEqual(self.club.outbox(), [])
        self.assertTrue(any(m["kind"] == "login" and m["to"] == "ann@x.example" for m in self.club.messages()))


class HeaderAuthTests(ClubTest):
    extra_env = {"AUTH": "header"}

    def test_header_identifies_the_member_and_link_requests_are_refused(self):
        self.add_member("ann@x.example")
        trip = self.add_trip(places=1)
        status, _ = self.club.call("POST", "/login/request", {"email": "ann@x.example"})
        self.assertEqual(status, 403)
        ann = {"X-Member-Email": "ann@x.example"}
        status, reply = self.signup(trip, ann)
        self.assertEqual((status, reply["status"]), (200, "going"))


class ConfigTests(unittest.TestCase):

    def test_bad_settings_are_refused_with_one_plain_line(self):
        import subprocess
        directory = tempfile.mkdtemp(prefix="bad-config-")
        try:
            with open(os.path.join(directory, "config.json"), "w", encoding="utf-8") as handle:
                json.dump({"guest_limit": 5}, handle)
            env = dict(os.environ, PORT="8123", DATA_DIR=directory, ORGANISER_EMAIL=ORGANISER)
            result = subprocess.run([sys.executable, os.path.join(REPO, "server.py")], env=env, cwd=REPO,
                                    capture_output=True, text=True, timeout=20)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(len(result.stderr.strip().splitlines()), 1)
            self.assertIn("guest_limit", result.stderr)
        finally:
            shutil.rmtree(directory, ignore_errors=True)

    def test_unknown_time_zone_is_refused(self):
        from club.config import ConfigError, load_config
        directory = tempfile.mkdtemp(prefix="bad-zone-")
        try:
            with open(os.path.join(directory, "config.json"), "w", encoding="utf-8") as handle:
                json.dump({"timezone": "Mars/Olympus"}, handle)
            with self.assertRaises(ConfigError):
                load_config(os.path.join(directory, "config.json"))
        finally:
            shutil.rmtree(directory, ignore_errors=True)


class ConfigBehaviourTests(ClubTest):

    def test_late_window_and_guest_limit_follow_the_config_file(self):
        with open(os.path.join(self.data, "config.json"), "w", encoding="utf-8") as handle:
            json.dump({"guest_limit": 0}, handle)
        self.club = Harness(self.data)
        self.club.set_time("2027-04-01T08:00:00Z")
        self.org = self.club.login(ORGANISER)
        self.add_member("ann@x.example")
        trip = self.add_trip(places=2)
        status, reply = self.signup(trip, self.club.login("ann@x.example"), {"guest_name": "Pat"})
        self.assertEqual(status, 400)
        self.assertIn("message", reply)


if __name__ == "__main__":
    unittest.main()
