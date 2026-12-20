from support import LATE, NOW, TRIP_AT, ServerCase

NEXT = "2027-06-12T09:00:00Z"


class CopyTrip(ServerCase):
    def copy(self, t, starts_at=NEXT):
        status, reply = self.call("POST", f"/trips/{t}/copy", {"starts_at": starts_at}, self.boss)
        self.assertEqual(status, 201, reply)
        self.assertEqual(list(reply), ["id"])
        return reply["id"]

    def count(self):
        return len(self.ok("GET", "/trips?past=true", session=self.boss)["trips"])

    def test_same_details_new_time(self):
        ann = self.member("Ann", organiser=True)
        t = self.trip(places=7)
        self.ok("PATCH", f"/trips/{t}", {"meeting_point": "Station", "description": "8 miles",
                "contacts": [ann.id]}, self.boss)
        new = self.copy(t)
        self.assertNotEqual(new, t)
        got = self.view(new, self.boss)
        self.assertEqual(
            {k: got[k] for k in ("title", "starts_at", "places", "meeting_point",
                                 "description", "contacts", "cancelled", "cancel_reason")},
            {"title": "Ridge walk", "starts_at": NEXT, "places": 7, "meeting_point": "Station",
             "description": "8 miles", "contacts": [ann.id], "cancelled": False,
             "cancel_reason": None})
        self.assertEqual(self.view(t, self.boss)["starts_at"], TRIP_AT)

    def test_no_contacts_stays_no_contacts(self):
        t = self.trip()
        self.ok("PATCH", f"/trips/{t}", {"contacts": []}, self.boss)
        self.assertEqual(self.view(self.copy(t), self.boss)["contacts"], [])

    def test_nobody_is_booked_and_bookings_are_untouched(self):
        ann, bob = self.member("Ann"), self.member("Bob")
        t = self.trip(places=1)
        self.signup(t, ann)
        self.signup(t, bob)
        new = self.copy(t)
        got = self.view(new, self.boss)
        self.assertEqual((got["places_taken"], got["going"], got["waiting"]), (0, [], []))
        self.assertEqual(self.view(new, ann.session)["me"], {"status": "none"})
        old = self.view(t, self.boss)
        self.assertEqual((len(old["going"]), len(old["waiting"])), (1, 1))
        self.assertEqual(self.signup(new, bob), {"status": "going"})

    def test_cancelled_trip_gives_a_live_one(self):
        t = self.trip()
        self.ok("POST", f"/trips/{t}/cancel", {"reason": "snow"}, self.boss)
        got = self.view(self.copy(t), self.boss)
        self.assertEqual((got["cancelled"], got["cancel_reason"]), (False, None))

    def test_past_trip_can_be_copied(self):
        t = self.trip()
        self.clock("2027-05-20T08:00:00Z")
        self.assertEqual(self.view(self.copy(t), self.boss)["starts_at"], NEXT)

    def test_start_time_is_required_and_in_the_future(self):
        t = self.trip()
        self.clock(LATE)
        for body in ({}, {"starts_at": None}, {"starts_at": ""}, {"starts_at": "soon"},
                     {"starts_at": 5}, {"starts_at": NOW}, {"starts_at": LATE},
                     {"starts_at": "9999-12-31T00:00:00Z"}):
            self.refused("bad_request", "POST", f"/trips/{t}/copy", body, self.boss)
        self.assertEqual(self.count(), 1)

    def test_unknown_trip_is_404(self):
        for body in ({"starts_at": NEXT}, {}):
            status, reply = self.call("POST", "/trips/999/copy", body, self.boss)
            self.assertEqual((status, reply["error"]), (404, "not_found"))
        self.assertEqual(self.count(), 0)

    def test_organisers_only(self):
        ann = self.member("Ann")
        t = self.trip()
        body = {"starts_at": NEXT}
        self.refused("not_allowed", "POST", f"/trips/{t}/copy", body, ann.session)
        self.refused("not_logged_in", "POST", f"/trips/{t}/copy", body)
        self.assertEqual(self.count(), 1)

    def test_logged_as_a_new_trip(self):
        new = self.copy(self.trip())
        last = self.ok("GET", "/log", session=self.boss)["log"][-1]
        self.assertEqual((last["action"], last["trip_id"]), ("trip_created", new))
