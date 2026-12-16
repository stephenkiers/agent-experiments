import json
import os
import sqlite3
import unittest

from test_foundation import BOSS
from test_members import MembersBase

SOON, LATER = "2027-06-01T09:00:00Z", "2027-07-01T09:00:00Z"


class TripsTest(MembersBase):
    def setUp(self):
        super().setUp()
        self.env["AUTH"] = "header"
        self.start()

    def boss(self, method, path, body=None):
        return self.call(method, path, body=body, email=BOSS)

    def add(self, address, name, organiser=False):
        return self.boss("POST", "/members", {"email": address, "name": name, "organiser": organiser})[1]["id"]

    def trip(self, title="Hill", starts_at=SOON, places=5):
        status, reply = self.boss("POST", "/trips", {"title": title, "starts_at": starts_at, "places": places})
        self.assertEqual(status, 201, reply)
        return reply["id"]

    def book(self, trip, member, status, guest=None):
        db = sqlite3.connect(os.path.join(self.data, "club.db"))
        with db:
            db.execute("INSERT INTO bookings (trip_id, member_id, status, guest_name) VALUES (?, ?, ?, ?)",
                       (trip, member, status, guest))
        db.close()

    def mail(self, kind):
        return sorted((m for m in self.outbox() if m["kind"] == kind), key=lambda m: m["to"])

    def test_create_validate_and_list(self):
        for bad in ({}, {"title": " ", "starts_at": SOON, "places": 1},
                    {"title": "A", "starts_at": "soon", "places": 1},
                    {"title": "A", "starts_at": "2027-05-01T08:00:00Z", "places": 1},
                    {"title": "A", "starts_at": SOON, "places": 0},
                    {"title": "A", "starts_at": SOON, "places": True},
                    {"title": "A", "starts_at": SOON, "places": 1, "contacts": [99]}):
            self.assertEqual(self.boss("POST", "/trips", bad)[0], 400, bad)
        later, soon = self.trip(starts_at=LATER), self.trip()
        listed = lambda query="": [t["id"] for t in self.boss("GET", "/trips" + query)[1]["trips"]]
        self.assertEqual(listed(), [soon, later])
        self.assertEqual(self.boss("POST", f"/trips/{later}/cancel"), (200, {}))
        self.assertEqual(listed(), [soon, later])
        self.clock(SOON)
        self.assertEqual(listed(), [later])
        self.assertEqual(listed("?past=true"), [soon, later])
        for method, path, body in (("PATCH", f"/trips/{soon}", {"title": "B"}),
                                   ("POST", f"/trips/{soon}/cancel", None)):
            self.assertEqual(self.boss(method, path, body)[1]["error"], "trip_started")
        for method, path, body in (("PATCH", f"/trips/{later}", {"title": "B"}),
                                   ("POST", f"/trips/{later}/cancel", None)):
            self.assertEqual(self.boss(method, path, body)[1]["error"], "trip_cancelled")
        self.assertEqual(self.boss("GET", "/trips/99")[0], 404)

    def test_members_read_only_and_views(self):
        mary = self.add("mary@example.org", "Mary Jane Oak")
        self.add("sam@example.org", "Sam")
        trip = self.trip(places=3)
        self.book(trip, mary, "going", "Gus")
        self.book(trip, 1, "waiting")
        for method, path in (("POST", "/trips"), ("PATCH", f"/trips/{trip}"), ("POST", f"/trips/{trip}/cancel")):
            self.assertEqual(self.call(method, path, body={}, email="mary@example.org")[0], 403)

        seen = self.call("GET", f"/trips/{trip}", email="mary@example.org")[1]
        self.assertEqual(seen["going"], [{"name": "Mary O. + guest"}])
        self.assertEqual((seen["places_taken"], seen["cancelled"], seen["me"]), (2, False, {"status": "going"}))
        self.assertEqual(seen["contacts"], [{"member_id": 1, "name": "Organiser"}])
        self.assertNotIn("waiting_count", seen)
        other = self.call("GET", f"/trips/{trip}", email="sam@example.org")[1]
        self.assertNotIn("going", other)
        self.assertNotIn("waiting", other)

        full = self.boss("GET", f"/trips/{trip}")[1]
        self.assertEqual(full["me"], {"status": "waiting", "position": 1})
        self.assertEqual((full["waiting_count"], full["going"][0]["guest_name"]), (1, "Gus"))
        self.assertEqual(self.boss("PATCH", f"/trips/{trip}", {"places": 1}), (200, {}))
        full = self.boss("GET", f"/trips/{trip}")[1]
        self.assertEqual((full["places"], full["places_taken"]), (1, 2))

    def test_mail_contacts_and_log(self):
        mary = self.add("mary@example.org", "Mary")
        ann = self.add("ann@example.org", "Ann", organiser=True)
        trip = self.trip()
        path = f"/trips/{trip}"
        self.book(trip, mary, "going")
        self.book(trip, ann, "waiting")

        self.assertEqual(self.boss("PATCH", path, {"title": "Fell", "starts_at": SOON}), (200, {}))
        self.assertEqual(self.mail("time_changed"), [])
        self.assertEqual(self.boss("PATCH", path, {"contacts": [mary]})[0], 400)
        self.assertEqual(self.boss("PATCH", path, {"contacts": [ann, 1], "starts_at": LATER}), (200, {}))
        sent = self.mail("time_changed")
        self.assertEqual([m["to"] for m in sent], ["ann@example.org", "mary@example.org"])
        self.assertEqual(sent[0]["reply_to"], [BOSS, "ann@example.org"])
        self.assertIn("Thursday 1 July 2027 at 10:00", sent[0]["body"])

        self.assertEqual(self.boss("PATCH", path, {"contacts": [ann]}), (200, {}))
        self.assertEqual(self.boss("DELETE", f"/members/{ann}"), (200, {}))
        self.assertEqual(self.boss("GET", path)[1]["contacts"], [])
        self.assertEqual(self.boss("POST", path + "/cancel"), (200, {}))
        [cancelled] = self.mail("cancelled")
        self.assertEqual((cancelled["to"], cancelled["reply_to"]), ("mary@example.org", [BOSS]))
        self.assertTrue(self.boss("GET", path)[1]["cancelled"])
        log = self.boss("GET", "/log")[1]["log"]
        self.assertEqual([(e["action"], e["by"]) for e in log if e["trip_id"] == trip],
                         [(a, BOSS) for a in ("trip_created", "trip_changed", "trip_changed",
                                              "trip_changed", "trip_cancelled")])


if __name__ == "__main__":
    unittest.main()
