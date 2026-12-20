"""Change 2: set up the next walk from the last one."""
from tests.support import BOSS, ClubTest

NEXT = "2027-06-05T09:00:00Z"
PLACE = "Car park by the church"


class CopyTrip(ClubTest):
    def setUp(self):
        super().setUp()
        self.mary = self.member("Mary Oakes")
        self.olive = self.member("Olive Green", organiser=True)
        self.walk = self.call("POST", "/trips", {
            "title": "Ridge walk", "starts_at": "2027-05-01T08:00:00Z", "places": 3,
            "meeting_point": PLACE}, self.boss, 201)["id"]
        self.contacts = [self.boss["member_id"], self.olive["member_id"]]
        self.call("PATCH", f"/trips/{self.walk}", {"contacts": self.contacts}, self.boss)

    def copy(self, trip, who=None, expect=201, **body):
        return self.call("POST", f"/trips/{trip}/copy", body, who or self.boss, expect)

    def trips(self):
        return self.call("GET", "/trips?past=true", who=self.boss)["trips"]

    def test_same_details_new_time_nobody_booked_no_mail(self):
        self.signup(self.walk, self.mary, guest_name="Sam")
        before, sent = self.view(self.walk), len(self.mail())
        new = self.copy(self.walk, starts_at=NEXT)
        self.assertEqual(list(new), ["id"])
        self.assertNotEqual(new["id"], self.walk)
        trip = self.view(new["id"])
        for field in ("title", "places", "meeting_point", "contacts"):
            self.assertEqual(trip[field], before[field], field)
        self.assertEqual(trip["starts_at"], NEXT)
        self.assertEqual((trip["places_taken"], trip["going"], trip["waiting"]), (0, [], []))
        self.assertFalse(trip["cancelled"])
        self.assertEqual(self.view(self.walk), before)
        self.assertEqual(len(self.mail()), sent)

    def test_contacts_are_the_originals_not_whoever_copies(self):
        self.call("PATCH", f"/trips/{self.walk}",
                  {"contacts": [self.boss["member_id"]]}, self.boss)
        new = self.copy(self.walk, self.olive, starts_at=NEXT)["id"]
        self.assertEqual(self.view(new)["contacts"], [self.boss["member_id"]])

    def test_cancelled_and_past_trips_can_be_copied(self):
        self.call("POST", f"/trips/{self.walk}/cancel", who=self.boss)
        new = self.copy(self.walk, starts_at=NEXT)["id"]
        self.assertFalse(self.view(new)["cancelled"])
        self.clock("2027-07-01T08:00:00Z")
        self.boss = self.login(BOSS)  # the first session has expired by now
        again = self.copy(new, starts_at="2027-08-01T08:00:00Z")["id"]
        self.assertEqual(self.view(again)["title"], "Ridge walk")

    def test_new_trip_works_like_any_other(self):
        new = self.copy(self.walk, starts_at=NEXT)["id"]
        self.assertEqual(self.signup(new, self.mary), {"status": "going"})
        self.at("2027-06-03T12:00:00Z")
        self.assertEqual(len(self.mail("reminder", self.mary["email"])), 1)

    def test_bad_or_missing_start_time_is_refused(self):
        for body in ({}, {"starts_at": None}, {"starts_at": ""}, {"starts_at": "soon"},
                     {"starts_at": 5}, {"starts_at": "2027-04-01T08:00:00Z"},
                     {"starts_at": "2027-03-01T08:00:00Z"}):
            reply = self.copy(self.walk, expect=400, **body)
            self.assertTrue(reply["message"], body)
        self.assertEqual(len(self.trips()), 1)

    def test_no_such_trip(self):
        self.copy(999, expect=404, starts_at=NEXT)
        self.copy(999, expect=404)

    def test_organisers_only(self):
        self.copy(self.walk, self.mary, 403, starts_at=NEXT)
        self.call("POST", f"/trips/{self.walk}/copy", {"starts_at": NEXT}, expect=401)
        self.assertEqual(len(self.trips()), 1)

    def test_recorded_in_the_log(self):
        new = self.copy(self.walk, self.olive, starts_at=NEXT)["id"]
        entry = self.call("GET", "/log", who=self.boss)["log"][-1]
        self.assertEqual((entry["action"], entry["by"], entry["trip_id"]),
                         ("trip_created", self.olive["email"], new))
