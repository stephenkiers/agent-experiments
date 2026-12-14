"""Tests of the club's rules through the API, with the clock moved by hand.

    python3 -m unittest discover tests
"""

import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from club import config, members, web  # noqa: E402
from club.errors import Refused  # noqa: E402
from club.store import Store  # noqa: E402

BOSS = "boss@example.org"
TRIP_START = "2027-05-10T09:00:00Z"
EARLY = "2027-04-01T12:00:00Z"
LATE = "2027-05-09T12:00:00Z"   # within 24 hours of the trip


class ServiceTest(unittest.TestCase):
    config = None

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.data = Path(folder.name)
        if self.config:
            (self.data / "config.json").write_text(json.dumps(self.config))
        self.clock(EARLY)
        self.store = Store(self.data, config.load(self.data / "config.json"))
        self.addCleanup(self.store.db.close)
        with self.store.work() as work:
            members.ensure_organiser(work, BOSS)
        self.boss = self.log_in(BOSS)

    # -- helpers

    def clock(self, moment):
        (self.data / "now.txt").write_text(moment)

    def call(self, method, path, body=None, who=None, expect=200):
        """Make a request the way the HTTP handler does, without a socket."""
        try:
            status, reply = web.dispatch(
                self.store, method, path, who and f"Bearer {who['session']}",
                b"" if body is None else json.dumps(body).encode())
        except Refused as refusal:
            status, reply = refusal.status, {"error": refusal.message}
        self.assertEqual(status, expect, (method, path, reply))
        return json.loads(json.dumps(reply))

    def tick(self):
        """What the server's timer does twice a second."""
        with self.store.work():
            pass

    def mail(self, to=None, kind=None):
        messages = [json.loads(p.read_text())
                    for p in sorted((self.data / "outbox").glob("*.json"))]
        return [m for m in messages
                if (to is None or m["to"] == to) and (kind is None or m["kind"] == kind)]

    def subjects(self, email):
        return [m["subject"].split(":")[0] for m in self.mail(email) if m["kind"] != "login"]

    def log_in(self, email):
        self.call("POST", "/login/request", {"email": email})
        token = re.search(r"token=(\S+)", self.mail(email, "login")[-1]["body"]).group(1)
        return self.call("POST", "/login", {"token": token})

    def member(self, name, organiser=False):
        email = f"{name.split()[0].lower()}@example.org"
        self.call("POST", "/members", {"email": email, "name": name, "phone": "0700 " + name,
                                       "organiser": organiser}, self.boss, 201)
        return dict(self.log_in(email), email=email)

    def trip(self, places, starts_at=TRIP_START):
        return self.call("POST", "/trips", {"title": "Ridge walk", "starts_at": starts_at,
                                            "places": places}, self.boss, 201)["id"]

    def act(self, action, trip, who, body=None, expect=200):
        return self.call("POST", f"/trips/{trip}/{action}", body or {}, who, expect)

    def show(self, trip, who=None):
        return self.call("GET", f"/trips/{trip}", who=who or self.boss)


class Places(ServiceTest):
    def test_waiting_list_moves_up_automatically(self):
        a, b = self.member("Ann Ash"), self.member("Bob Birch")
        trip = self.trip(1)
        self.assertEqual(self.act("signup", trip, a), {"status": "going"})
        self.assertEqual(self.act("signup", trip, b), {"status": "waiting", "position": 1})
        self.act("dropout", trip, a)
        self.assertEqual(self.show(trip, b)["my_booking"], {"status": "going"})
        self.assertEqual(self.subjects(b["email"]),
                         ["You are on the waiting list", "You have a place"])

    def test_pair_waits_while_a_single_person_takes_the_place(self):
        a, b, c = self.member("Ann Ash"), self.member("Bob Birch"), self.member("Cat Cole")
        trip = self.trip(2)
        self.act("signup", trip, a, {"guest_name": "Gil Gray"})
        self.act("signup", trip, b, {"guest_name": "Hal Hunt"})
        self.act("signup", trip, c)
        self.act("dropout", trip, a, {"guest_only": True})
        self.assertEqual(self.show(trip, c)["my_booking"], {"status": "going"})
        self.assertEqual(self.show(trip, b)["my_booking"]["position"], 1)

    def test_late_window_offers_the_place_to_first_accepter(self):
        a, b, c, d = (self.member(n) for n in ("Ann A", "Bob B", "Cat C", "Dan D"))
        trip = self.trip(1)
        for who in (a, b, c):
            self.act("signup", trip, who)
        self.clock(LATE)
        self.act("dropout", trip, a)
        self.assertEqual(self.show(trip)["places_taken"], 0)
        for who in (b, c):
            self.assertIn("A place is free - first to accept gets it",
                          self.subjects(who["email"]))
        self.assertIn("Late drop-out", self.subjects(BOSS))
        # Someone new cannot walk past the people waiting.
        self.assertEqual(self.act("signup", trip, d)["status"], "waiting")
        self.assertEqual(self.act("accept", trip, c), {"status": "going"})
        self.act("accept", trip, b, expect=409)

    def test_guest_is_refused_when_full_and_booking_is_kept(self):
        a = self.member("Ann Ash")
        trip = self.trip(1)
        self.act("signup", trip, a)
        self.act("signup", trip, a, {"guest_name": "Gil"}, expect=409)
        self.assertEqual(self.show(trip, a)["my_booking"], {"status": "going"})

    def test_fewer_places_removes_nobody(self):
        a, b, c = self.member("Ann A"), self.member("Bob B"), self.member("Cat C")
        trip = self.trip(2)
        self.act("signup", trip, a)
        self.act("signup", trip, b)
        self.call("PATCH", f"/trips/{trip}", {"places": 1}, self.boss)
        self.assertEqual(self.show(trip)["places_taken"], 2)
        self.act("signup", trip, c, expect=409)

    def test_organiser_acts_for_a_member_and_members_cannot(self):
        a, b = self.member("Ann Ash"), self.member("Bob Birch")
        trip = self.trip(3)
        self.act("signup", trip, a, {"member_id": b["member_id"]}, expect=403)
        self.act("signup", trip, self.boss, {"member_id": b["member_id"]})
        self.assertEqual(self.subjects(b["email"]), ["You have a place"])
        self.act("dropout", trip, self.boss, {"member_id": b["member_id"]})
        self.assertEqual(self.show(trip)["places_taken"], 0)


class Privacy(ServiceTest):
    def test_what_each_person_sees(self):
        a, b, c = (self.member(n) for n in ("Ann Ash", "Mary Olsen", "Cat Cole"))
        trip = self.trip(5)
        self.act("signup", trip, a)
        self.act("signup", trip, b, {"guest_name": "Tom Brown"})
        self.assertEqual(self.show(trip, a)["going"], ["Mary O.", "Tom B."])
        outsider = self.show(trip, c)
        self.assertNotIn("going", outsider)
        self.assertEqual(outsider["places_taken"], 3)
        self.assertEqual(self.show(trip)["going"][0]["phone"], "0700 Ann Ash")
        self.assertFalse([m for m in self.mail() if "0700" in m["body"]])
        self.call("GET", "/members", who=a, expect=403)

    def test_login_gives_nothing_away(self):
        before = len(self.mail())
        known = self.call("POST", "/login/request", {"email": " BOSS@Example.org "})
        unknown = self.call("POST", "/login/request", {"email": "no@example.org"})
        self.assertEqual(known, unknown)
        self.assertEqual(len(self.mail()), before + 1)
        self.call("POST", "/members", {"email": "Boss@example.org", "name": "Twin"},
                  self.boss, 409)

    def test_removed_member_is_locked_out_and_their_place_passed_on(self):
        a, b = self.member("Ann Ash"), self.member("Bob Birch")
        trip = self.trip(1)
        self.act("signup", trip, a)
        self.act("signup", trip, b)
        self.call("DELETE", f"/members/{a['member_id']}", who=self.boss)
        self.call("GET", "/trips", who=a, expect=401)
        self.assertEqual(self.show(trip)["going"][0]["member_id"], b["member_id"])
        self.call("DELETE", f"/members/{self.boss['member_id']}", who=self.boss, expect=409)


    def test_organiser_who_steps_down_stops_being_a_contact(self):
        other = self.member("Olive Oak", organiser=True)
        trip = self.trip(2)
        self.call("PATCH", f"/members/{self.boss['member_id']}", {"organiser": False}, self.boss)
        self.assertEqual(self.show(trip, other)["contacts"], [other["member_id"]])


class TimedWork(ServiceTest):
    def assert_reminders(self, email, count):
        self.tick()
        self.assertEqual(len(self.mail(email, "reminder")), count)

    def test_reminder_at_nine_club_time_without_any_request(self):
        a, b = self.member("Ann Ash"), self.member("Bob Birch")
        trip = self.trip(1)
        self.act("signup", trip, a)
        self.act("signup", trip, b)
        self.clock("2027-05-08T07:59:59Z")   # 08:59:59 in London
        self.assert_reminders(a["email"], 0)
        self.clock("2027-05-08T08:00:00Z")
        self.assert_reminders(a["email"], 1)
        self.assert_reminders(b["email"], 0)
        self.act("dropout", trip, a)         # b gets the place late
        self.assert_reminders(b["email"], 1)

    def test_new_date_gets_a_new_reminder(self):
        a = self.member("Ann Ash")
        trip = self.trip(2)
        self.act("signup", trip, a)
        self.clock("2027-05-08T08:00:00Z")
        self.assert_reminders(a["email"], 1)
        self.call("PATCH", f"/trips/{trip}", {"starts_at": "2027-06-01T09:00:00Z"}, self.boss)
        self.assert_reminders(a["email"], 1)
        self.clock("2027-05-30T08:00:00Z")
        self.assert_reminders(a["email"], 2)

    def test_cancelled_and_past_trips(self):
        a = self.member("Ann Ash")
        trip = self.trip(2)
        self.act("signup", trip, a)
        self.act("cancel", trip, self.boss)
        self.assertTrue(self.call("GET", "/trips", who=a)["trips"][0]["cancelled"])
        self.assertEqual(self.subjects(a["email"])[-1], "Trip cancelled")
        self.clock("2027-05-11T00:00:00Z")
        self.assertEqual(self.call("GET", "/trips", who=a)["trips"], [])
        self.assertEqual(len(self.call("GET", "/trips?past=true", who=a)["trips"]), 1)
        self.assert_reminders(a["email"], 0)


class Settings(ServiceTest):
    config = {"reminder_days": 3, "reminder_hour": 18, "late_window_hours": 48,
              "timezone": "America/New_York"}

    def test_settings_are_used(self):
        a = self.member("Ann Ash")
        trip = self.trip(2)
        self.act("signup", trip, a)
        self.clock("2027-05-07T22:00:00Z")   # 18:00 in New York, three days before
        self.tick()
        self.assertIn("at 05:00 (EDT)", self.mail(a["email"], "reminder")[0]["body"])


if __name__ == "__main__":
    unittest.main()
