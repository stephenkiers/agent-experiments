"""Sign-ups close before the start (`signup_closes_hours`, `signup_closes_day_before`)."""

import json
import unittest

from club.settings import StartupProblem
from support import ClubTest, START

CLOSED = "2027-04-30T07:00:00Z"   # 25 hours before the start
JUST_BEFORE = "2027-04-30T09:00:00Z"  # 23 hours before
EXACT = "2027-04-30T08:00:00Z"    # exactly 24 hours before


class ClosingTest(ClubTest):
    config = {"signup_closes_hours": 24}

    def test_refused_inside_the_closing_time(self):
        ann = self.member("Ann Lee")
        trip = self.trip()
        self.set_time(JUST_BEFORE)
        message = self.refused(409, "POST", f"/trips/{trip}/signup", {}, who=ann)
        self.assertIn("closed", message)
        self.assertEqual(self.standing(trip, ann), {"status": "none"})

    def test_open_before_and_exactly_at_the_closing_time(self):
        ann, bob = self.members("Ann Lee", "Bob Ray")
        trip = self.trip()
        self.set_time(CLOSED)
        self.assertEqual(self.join(trip, ann), {"status": "going"})
        self.set_time(EXACT)
        self.assertEqual(self.join(trip, bob), {"status": "going"})

    def test_waiting_list_and_organiser_signups_are_refused_too(self):
        ann, bob = self.members("Ann Lee", "Bob Ray")
        trip = self.trip(places=1)
        self.join(trip, ann)
        self.set_time(JUST_BEFORE)
        self.refused(409, "POST", f"/trips/{trip}/signup", {}, who=bob)
        self.refused(409, "POST", f"/trips/{trip}/signup", {"member_id": bob})

    def test_booked_member_can_repeat_but_not_add_a_guest(self):
        ann = self.member("Ann Lee")
        trip = self.trip()
        self.join(trip, ann)
        self.set_time(JUST_BEFORE)
        self.assertEqual(self.join(trip, ann), {"status": "going"})
        self.refused(409, "POST", f"/trips/{trip}/signup", {"guest_name": "Gus"}, who=ann)

    def test_dropping_out_still_works(self):
        ann = self.member("Ann Lee")
        trip = self.trip()
        self.join(trip, ann)
        self.set_time(JUST_BEFORE)
        self.leave(trip, ann)
        self.assertEqual(self.standing(trip, ann), {"status": "none"})

    def test_accepting_an_offered_place_still_works(self):
        ann, bob = self.members("Ann Lee", "Bob Ray")
        trip = self.trip(places=1)
        self.join(trip, ann)
        self.join(trip, bob)
        self.at("2027-04-30T10:00:00Z")  # inside the closing time
        self.leave(trip, ann)
        self.assertEqual(self.standing(trip, bob)["status"], "offered")
        self.assertEqual(self.ok("POST", f"/trips/{trip}/accept", {}, who=bob), {"status": "going"})


class DefaultTest(ClubTest):
    def test_default_keeps_signups_open_until_the_start(self):
        ann = self.member("Ann Lee")
        trip = self.trip()
        self.set_time("2027-05-01T07:59:00Z")
        self.assertEqual(self.join(trip, ann), {"status": "going"})


class SettingTest(ClubTest):
    def test_bad_values_stop_the_server(self):
        for value in ["soon", -1, None, True, [1], "24", float("nan"), float("inf")]:
            with self.subTest(value=value):
                (self.data / "config.json").write_text(json.dumps({"signup_closes_hours": value}))
                with self.assertRaises(StartupProblem) as caught:
                    self.open()
                self.assertNotIn("\n", str(caught.exception))

    def test_fractions_and_zero_are_fine(self):
        for value in [0, 0.5, 36]:
            (self.data / "config.json").write_text(json.dumps({"signup_closes_hours": value}))
            self.open()


# The trip is on 1 May; in London (BST) that date begins at 23:00 UTC on 30 April.
LAST_MOMENT = "2027-04-30T22:59:59Z"
MIDNIGHT = "2027-04-30T23:00:00Z"


class DayBeforeTest(ClubTest):
    config = {"signup_closes_day_before": True}

    def closes_at(self, trip, who=1):
        listed = self.ok("GET", "/trips", who=who)["trips"][0]["signup_closes_at"]
        self.assertEqual(self.ok("GET", f"/trips/{trip}", who=who)["signup_closes_at"], listed)
        return listed

    def test_open_until_the_day_before_ends(self):
        ann, bob = self.members("Ann Lee", "Bob Ray")
        trip = self.trip()
        self.assertEqual(self.closes_at(trip, ann), MIDNIGHT)
        self.set_time(LAST_MOMENT)
        self.assertEqual(self.join(trip, ann), {"status": "going"})
        self.set_time(MIDNIGHT)
        self.assertIn("closed", self.refused(409, "POST", f"/trips/{trip}/signup", {}, who=bob))
        self.refused(409, "POST", f"/trips/{trip}/signup", {"guest_name": "Gus"}, who=ann)
        self.leave(trip, ann)

    def test_accepting_an_offered_place_still_works(self):
        ann, bob = self.members("Ann Lee", "Bob Ray")
        trip = self.trip(places=1)
        self.join(trip, ann)
        self.join(trip, bob)
        self.at(MIDNIGHT)
        self.leave(trip, ann)
        self.assertEqual(self.ok("POST", f"/trips/{trip}/accept", {}, who=bob), {"status": "going"})

    def test_each_member_has_the_date_of_their_own_zone(self):
        ann = self.member("Ann Lee")
        self.ok("PATCH", "/me", {"timezone": "Asia/Bishkek"}, who=ann)
        trip = self.trip()
        self.assertEqual(self.closes_at(trip, ann), "2027-04-30T18:00:00Z")
        self.assertEqual(self.closes_at(trip), MIDNIGHT)
        self.set_time("2027-04-30T18:00:00Z")
        self.refused(409, "POST", f"/trips/{trip}/signup", {}, who=ann)
        self.refused(409, "POST", f"/trips/{trip}/signup", {"member_id": ann})


class BothSettingsTest(ClubTest):
    config = {"signup_closes_day_before": True, "signup_closes_hours": 12}

    def test_whichever_closes_first_applies(self):
        early = self.trip()  # 08:00: twelve hours before is earlier than midnight
        late = self.trip(starts_at="2027-05-01T17:00:00Z")  # midnight is earlier
        shown = [self.ok("GET", f"/trips/{t}")["signup_closes_at"] for t in (early, late)]
        self.assertEqual(shown, ["2027-04-30T20:00:00Z", MIDNIGHT])
        ann = self.member("Ann Lee")
        self.set_time("2027-04-30T20:00:01Z")
        self.refused(409, "POST", f"/trips/{early}/signup", {}, who=ann)
        self.assertEqual(self.join(late, ann), {"status": "going"})


class ClosingTimeShownTest(ClubTest):
    def shown(self, config):
        (self.data / "config.json").write_text(json.dumps(config))
        self.open()
        return self.ok("GET", "/trips")["trips"][0]["signup_closes_at"]

    def test_null_when_off_and_hours_alone(self):
        self.trip()
        self.assertIsNone(self.shown({}))
        self.assertEqual(self.shown({"signup_closes_hours": 24}), EXACT)
        self.assertTrue(self.shown({"signup_closes_hours": 1e9}))

    def test_bad_day_before_values_stop_the_server(self):
        for value in ["true", 1, 0, None, []]:
            with self.subTest(value=value), self.assertRaises(StartupProblem) as caught:
                self.shown({"signup_closes_day_before": value})
            self.assertNotIn("\n", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
