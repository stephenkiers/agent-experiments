import json
import unittest

from test_foundation import ORGANISER
from test_members import MemberCase

LATER = "2027-06-01T08:00:00Z"


class TripCase(MemberCase):
    def setUp(self):
        super().setUp()
        self.boss = self.login(ORGANISER)
        self.add(self.boss)                                             # 2
        self.add(self.boss, "cat@x.org", name="Cat Dee", phone="7")     # 3
        self.ann = self.login("ann@x.org")

    def make(self, **changes):
        body = {"title": "Hill", "starts_at": LATER, "places": 5, **changes}
        return self.call("POST", "/trips", self.boss, body)

    def patch(self, body, trip=1):
        return self.call("PATCH", f"/trips/{trip}", self.boss, body)

    def trip(self, who=None, trip=1):
        return self.call("GET", f"/trips/{trip}", who or self.boss)[1]

    def book(self, member_id, status="going", guest=None):
        with self.club.db.transaction() as conn:
            conn.execute("INSERT INTO bookings (trip_id, member_id, status, guest_name)"
                         " VALUES (1, ?, ?, ?)", (member_id, status, guest))

    def mail(self, kind):
        return [m for m in self.outbox() if m["kind"] == kind]

    def actions(self):
        log = self.call("GET", "/log", self.boss)[1]["log"]
        return [e["action"] for e in log if e["trip_id"]]


class Trips(TripCase):
    def test_create_and_read(self):
        self.assertEqual(self.make(title="  Big   Hill "), (201, {"id": 1}))
        base = {"id": 1, "title": "Big Hill", "starts_at": LATER, "places": 5,
                "places_taken": 0, "cancelled": False,
                "contacts": [{"member_id": 1, "name": "Organiser"}],
                "me": {"status": "none"}}
        self.assertEqual(self.trip(self.ann), base)
        self.assertEqual(self.call("GET", "/trips", self.ann)[1], {"trips": [base]})
        self.assertEqual(self.trip(), {**base, "waiting_count": 0, "going": [],
                                       "waiting": []})
        self.assertEqual(self.call("GET", "/trips/9", self.ann)[0], 404)
        self.assertEqual(self.call("GET", "/trips")[0], 401)

    def test_bad_input_and_members_cannot_change(self):
        for bad in ({"title": " "}, {"title": 3}, {"places": 0}, {"places": True},
                    {"places": 1.5}, {"places": "4"}, {"starts_at": "tomorrow"},
                    {"starts_at": "2027-05-01T08:00:00Z"},
                    {"starts_at": "9999-12-31T23:00:00Z"}):
            self.assertEqual(self.make(**bad)[0], 400, bad)
        self.assertEqual(self.call("POST", "/trips", self.boss, {})[0], 400)
        self.make()
        for bad in ({"title": None}, {"places": -1}, {"contacts": [2]},
                    {"contacts": 1}, {"contacts": [True]}, {"contacts": [10**30]}):
            self.assertEqual(self.patch({"title": "New", **bad} if "title" not in bad
                                        else bad)[0], 400, bad)
        self.assertEqual(self.trip()["title"], "Hill")
        for method, path in (("POST", "/trips"), ("PATCH", "/trips/1"),
                             ("POST", "/trips/1/cancel")):
            self.assertEqual(self.call(method, path, self.ann, {"title": "x"})[0], 403)
        self.assertEqual(self.actions(), ["trip_created"])

    def test_list_order_past_and_cancelled(self):
        self.make(starts_at="2027-07-01T08:00:00Z")
        self.make(starts_at="2027-05-02T08:00:00Z")
        self.make(starts_at=LATER)
        self.assertEqual(self.call("POST", "/trips/3/cancel", self.boss), (200, {}))
        ids = lambda q="": [t["id"] for t in
                            self.call("GET", "/trips" + q, self.ann)[1]["trips"]]
        self.assertEqual(ids(), [2, 3, 1])
        self.later(days=1)  # trip 2 starts now
        self.assertEqual(ids(), [3, 1])
        self.assertEqual(ids("?past=true"), [2, 3, 1])
        for body in ({"title": "x"}, {}):
            status, reply = self.patch(body, trip=2)
            self.assertEqual((status, reply["error"]), (409, "trip_started"))
            status, reply = self.patch(body, trip=3)
            self.assertEqual((status, reply["error"]), (409, "trip_cancelled"))
        for trip, code in ((2, "trip_started"), (3, "trip_cancelled")):
            status, reply = self.call("POST", f"/trips/{trip}/cancel", self.boss)
            self.assertEqual((status, reply["error"]), (409, code))
        self.assertTrue(self.trip(trip=3)["cancelled"])

    def test_mail_places_and_views(self):
        self.make()
        self.book(3, guest="Gus")
        self.book(2)
        self.book(1, "waiting")
        self.assertEqual(self.patch({"places": 1, "title": "Dale"}), (200, {}))
        self.patch({"places": 1, "starts_at": LATER})  # nothing differs
        self.assertEqual(self.mail("time_changed"), [])
        trip = self.trip()
        self.assertEqual((trip["places"], trip["places_taken"], trip["waiting_count"],
                          len(trip["going"])), (1, 3, 1, 2))
        self.assertEqual(trip["waiting"][0]["member_id"], 1)
        mine = self.trip(self.ann)
        self.assertEqual(mine["going"], [{"name": "Cat D. + guest"}])
        self.assertNotIn("waiting_count", mine)
        self.assertNotIn("7", json.dumps(mine["going"]))

        self.patch({"starts_at": "2027-06-02T08:00:00Z"})
        sent = self.mail("time_changed")
        self.assertEqual(sorted(m["to"] for m in sent),
                         ["ann@x.org", ORGANISER, "cat@x.org"])
        self.assertIn("Wed 2 Jun 2027, 09:00", sent[0]["body"])
        self.assertEqual(sent[0]["reply_to"], [ORGANISER])
        self.call("POST", "/trips/1/cancel", self.boss)
        self.assertEqual(len(self.mail("cancelled")), 3)
        self.assertEqual(self.actions(), ["trip_created", "trip_changed",
                                          "trip_changed", "trip_cancelled"])

    def test_contacts_and_reply_to(self):
        self.make()
        self.book(2)
        self.call("PATCH", "/members/3", self.boss, {"organiser": True})
        self.assertEqual(self.patch({"contacts": [3, 1, 3]}), (200, {}))
        self.assertEqual([c["member_id"] for c in self.trip()["contacts"]], [3, 1])
        self.call("DELETE", "/members/3", self.boss)
        self.assertEqual([c["member_id"] for c in self.trip()["contacts"]], [1])
        self.patch({"contacts": []})
        self.patch({"starts_at": "2027-06-02T08:00:00Z"})
        self.assertEqual(self.mail("time_changed")[0]["reply_to"], [ORGANISER])
        # A demoted organiser stops being a contact too.
        self.call("PATCH", "/members/2", self.boss, {"organiser": True})
        self.patch({"contacts": [2]})
        self.call("PATCH", "/members/2", self.boss, {"organiser": False})
        self.assertEqual(self.trip()["contacts"], [])

    def test_configured_club_contact(self):
        self.write("config.json", '{"club_contact": "club@x.org"}')
        self.club = self.app()
        self.make()
        self.book(2)
        self.patch({"contacts": []})
        self.call("POST", "/trips/1/cancel", self.boss)
        self.assertEqual(self.mail("cancelled")[0]["reply_to"], ["club@x.org"])


if __name__ == "__main__":
    unittest.main()
