import unittest

from tests.support import ClubTest, TRIP

NEXT = "2027-06-05T08:00:00Z"
AFTER = "2027-05-02T08:00:00Z"   # once the first trip has been
DETAILS = ("title", "places", "description", "meeting_point", "contacts")


class CopyTrip(ClubTest):
    def setUp(self):
        super().setUp()
        self.lead = self.member("Lena", organiser=True)
        self.source = self.ok("POST", "/trips", {
            "title": "Peak walk", "starts_at": TRIP, "places": 2,
            "description": "Bring lunch", "meeting_point": "Car park by the church",
            "contacts": [self.lead.id]}, self.org, status=201)["id"]

    def copy(self, trip, starts_at=NEXT):
        return self.ok("POST", f"/trips/{trip}/copy", {"starts_at": starts_at},
                       self.org, status=201)

    def trips(self):
        return self.ok("GET", "/trips?past=true", session=self.org)["trips"]

    def assert_fresh_copy(self, new):
        old, copied = self.view(self.source), self.view(new)
        for field in DETAILS:
            self.assertEqual(copied[field], old[field], field)
        self.assertEqual(copied["starts_at"], NEXT)
        self.assertEqual(copied["places_taken"], 0)
        self.assertEqual(copied["waiting_count"], 0)
        self.assertEqual((copied["going"], copied["waiting"]), ([], []))
        self.assertEqual((copied["cancelled"], copied["cancel_reason"]), (False, ""))

    def test_same_details_new_time_nobody_booked_no_email(self):
        people = [self.member(n) for n in ("Ann", "Bob", "Cat")]
        for p in people:
            self.signup(self.source, p)
        before = self.view(self.source)
        self.clear_mail()
        reply = self.copy(self.source)
        self.assertEqual(list(reply), ["id"])
        self.assertNotEqual(reply["id"], self.source)
        self.assert_fresh_copy(reply["id"])
        self.assertEqual(self.view(self.source), before)
        self.assertEqual(self.mail(), [])
        self.assertEqual(self.signup(reply["id"], people[2]), {"status": "going"})

    def test_a_cancelled_trip_copies_as_not_cancelled(self):
        self.ok("POST", f"/trips/{self.source}/cancel", {"reason": "Snow"}, self.org)
        self.assert_fresh_copy(self.copy(self.source)["id"])

    def test_a_past_trip_can_be_copied(self):
        self.at(AFTER)
        self.assert_fresh_copy(self.copy(self.source)["id"])

    def test_no_contacts_stays_no_contacts(self):
        self.ok("PATCH", f"/trips/{self.source}", {"contacts": []}, self.org)
        self.assertEqual(self.view(self.copy(self.source)["id"])["contacts"], [])

    def test_recorded_in_the_log(self):
        new = self.copy(self.source)["id"]
        last = self.ok("GET", "/log", session=self.org)["log"][-1]
        self.assertEqual((last["action"], last["trip_id"]), ("trip_create", new))

    def test_bad_start_times_are_refused_and_create_nothing(self):
        path = f"/trips/{self.source}/copy"
        self.refused(400, "POST", path, {}, self.org)
        for bad in (None, "", "next week", 7, True, [NEXT], "2027-04-01T12:00:00Z",
                    "2020-01-01T00:00:00Z"):
            self.refused(400, "POST", path, {"starts_at": bad}, self.org)
        self.assertEqual(len(self.trips()), 1)

    def test_no_such_trip(self):
        self.refused(404, "POST", "/trips/999/copy", {"starts_at": NEXT}, self.org)
        self.refused(404, "POST", "/trips/999/copy", {}, self.org)

    def test_organisers_only(self):
        a = self.member("Ann")
        body = {"starts_at": NEXT}
        self.refused(403, "POST", f"/trips/{self.source}/copy", body, a.session)
        self.refused(401, "POST", f"/trips/{self.source}/copy", body)
        self.assertEqual(len(self.trips()), 1)


if __name__ == "__main__":
    unittest.main()
