"""Club time, reminders and cancellation."""

from __future__ import annotations

from support import ServiceCase


class ClubTimeTest(ServiceCase):
    def test_time_without_an_offset_is_club_time(self) -> None:
        ann = self.member("ann")
        trip = self.trip(starts_at="2027-06-12T09:00")
        self.assertEqual(self.view(trip, ann.session)["starts_at"], "2027-06-12T08:00:00Z")
        self.signup(trip, self.boss, member_id=ann.id)
        self.assertIn("at 09:00", self.mail("signed_up_for_you")[0]["body"])

    def test_changed_time_without_an_offset_is_club_time(self) -> None:
        trip = self.trip()
        self.assertEqual(self.change(trip, starts_at="2027-06-12T09:00")[0], 200)
        self.assertEqual(self.view(trip, self.boss)["starts_at_local"], "2027-06-12 09:00")

    def test_time_skipped_by_the_clock_change_is_refused(self) -> None:
        reply = self.call("POST", "/trips", {"title": "Night", "starts_at": "2028-03-26T01:30", "places": 1},
                          self.boss)
        self.assertEqual(reply[0], 400)


class ReminderTest(ServiceCase):
    def test_sent_at_nine_club_time(self) -> None:
        ann = self.member("ann")
        self.signup(self.trip(), ann.session)
        self.clock("2027-05-08T07:59:59Z")
        self.settle()
        self.assertEqual(self.mail("reminder"), [])
        self.clock("2027-05-08T08:00:00Z")
        self.settle()
        self.assertEqual(len(self.mail("reminder", ann.email)), 1)

    def test_late_sign_up_is_reminded_and_restart_sends_no_second_one(self) -> None:
        ann = self.member("ann")
        self.clock("2027-05-08T09:00:00Z")
        self.signup(self.trip(), ann.session)
        self.stop()
        self.start()
        self.settle()
        self.assertEqual(len(self.mail("reminder", ann.email)), 1)


class CancellationTest(ServiceCase):
    def test_everyone_is_told_and_the_trip_stays_listed(self) -> None:
        ann, bob = self.member("ann"), self.member("bob")
        trip = self.trip()
        self.signup(trip, ann.session)
        self.signup(trip, bob.session)
        self.assertEqual(self.call("POST", f"/trips/{trip}/cancel", {}, self.boss)[0], 200)
        self.assertEqual(len(self.mail("trip_cancelled")), 2)
        self.assertTrue(self.call("GET", "/trips", session=ann.session)[1]["trips"][0]["cancelled"])
