from tests.support import ORGANISER, ServerTest, wait_for


class ReminderTest(ServerTest):
    def test_reminder_goes_at_nine_club_time_two_days_before_to_those_going(self) -> None:
        ann, bob = self.member("Ann A"), self.member("Bob B")
        trip = self.trip()
        self.sign_up(trip, ann)
        self.sign_up(trip, bob)
        self.set_time("2027-05-08T07:59:00Z")
        self.assertFalse(wait_for(lambda: bool(self.mail("reminder")), 1))
        self.set_time("2027-05-08T08:00:00Z")  # 09:00 in London in summer
        self.assertTrue(wait_for(lambda: bool(self.mail("reminder")), 2))
        self.assertEqual([m["to"] for m in self.mail("reminder")], [ann.email])
        self.assertIn("at 09:00", self.mail("reminder")[0]["body"])

    def test_late_place_is_reminded_at_once_and_only_once(self) -> None:
        ann = self.member("Ann A")
        trip = self.trip()
        self.set_time("2027-05-09T12:00:00Z")
        self.sign_up(trip, ann)
        self.assertEqual(len(self.mail("reminder")), 1)
        self.assertFalse(wait_for(lambda: len(self.mail("reminder")) > 1, 1))

    def test_new_start_time_brings_a_new_reminder(self) -> None:
        ann = self.member("Ann A")
        trip = self.trip()
        self.sign_up(trip, ann)
        self.set_time("2027-05-08T09:00:00Z")
        self.assertTrue(wait_for(lambda: len(self.mail("reminder")) == 1))
        later = {"starts_at": "2027-05-20T08:00:00Z"}
        self.call("PATCH", f"/trips/{trip}", later, self.organiser)
        self.assertEqual(len(self.mail("trip_change", ann.email)), 1)
        self.set_time("2027-05-18T09:00:00Z")
        self.assertTrue(wait_for(lambda: len(self.mail("reminder")) == 2))


class EmptyPlaceTest(ServerTest):
    def test_contacts_hear_once_of_an_empty_place_six_hours_before(self) -> None:
        other = self.member("Oz O", organiser=True)
        trip = self.trip()
        self.call("PATCH", f"/trips/{trip}", {"contacts": [other.id]}, self.organiser)
        self.set_time("2027-05-10T02:00:00Z")
        self.assertTrue(wait_for(lambda: bool(self.mail("empty_place")), 2))
        self.assertFalse(wait_for(lambda: len(self.mail("empty_place")) > 1, 1))
        self.assertEqual(self.mail("empty_place")[0]["to"], other.email)

    def test_with_no_contacts_the_club_contact_hears(self) -> None:
        trip = self.trip()
        self.call("PATCH", f"/trips/{trip}", {"contacts": []}, self.organiser)
        self.set_time("2027-05-10T02:00:00Z")
        self.assertTrue(wait_for(lambda: bool(self.mail("empty_place")), 2))
        self.assertEqual(self.mail("empty_place")[0]["to"], ORGANISER)
