"""Change 68: what the trip's only contact did is told to the club in their place."""

import unittest

from support import AFTER, BOSS, ClubTest

LINE = "Sent to you because the trip's only contact did this."
CLUB = "club@example.org"
OPENS = "2027-04-27T23:00:00Z"   # inside the last 3 days


class OnlyContactTest(ClubTest):
    config = {"dropout_alert_days": 3, "club_contact": CLUB}

    def setUp(self):
        super().setUp()
        self.bo = self.member("Bo Hill", organiser=True)
        self.ann, self.cy = self.members("Ann Lee", "Cy Poe")
        self.walk = self.trip()
        self.url = f"/trips/{self.walk}"
        self.ok("PATCH", self.url, {"contacts": [self.bo]})
        self.join(self.walk, self.ann)
        self.join(self.walk, self.cy)
        self.join(self.walk, self.bo)
        self.set_time(OPENS)

    def drop_ann(self, who):
        self.ok("POST", f"{self.url}/dropout", {"member_id": self.ann}, who=who)

    def test_goes_to_the_club_contact_with_the_line(self):
        self.drop_ann(self.bo)
        [mail] = self.mails("dropout_alert")
        self.assertEqual(mail["to"], CLUB)
        self.assertEqual(mail["reply_to"], [CLUB])
        self.assertEqual(mail["body"].splitlines()[-1], LINE)
        self.assertIn("Ann Lee", mail["body"])

    def test_without_a_club_contact_the_first_organiser(self):
        (self.data / "config.json").write_text('{"dropout_alert_days": 3}')
        self.open()
        self.drop_ann(self.bo)
        [mail] = self.mails("dropout_alert")
        self.assertEqual(mail["to"], BOSS)
        self.assertEqual(mail["body"].splitlines()[-1], LINE)

    def test_someone_else_calling_changes_nothing(self):
        self.drop_ann(1)
        [mail] = self.mails("dropout_alert")
        self.assertEqual(mail["to"], "bo@example.org")
        self.assertNotIn(LINE, mail["body"])

    def test_nobody_when_it_would_go_to_the_caller(self):
        self.ok("PATCH", self.url, {"contacts": [1]})
        (self.data / "config.json").write_text('{"dropout_alert_days": 3}')
        self.open()
        self.drop_ann(1)
        self.assertEqual(self.mails("dropout_alert"), [])

    def test_the_other_contact_gets_it_and_nobody_else(self):
        dee = self.member("Dee Ash", organiser=True)
        self.ok("PATCH", self.url, {"contacts": [self.bo, dee]})
        self.drop_ann(self.bo)
        [mail] = self.mails("dropout_alert")
        self.assertEqual(mail["to"], "dee@example.org")
        self.assertNotIn(LINE, mail["body"])

    def test_a_contact_who_left_the_club_does_not_count(self):
        dee = self.member("Dee Ash", organiser=True)
        self.ok("PATCH", self.url, {"contacts": [self.bo, dee]})
        self.ok("DELETE", f"/members/{dee}")
        before = len(self.mails("dropout_alert"))
        self.drop_ann(self.bo)
        mails = self.mails("dropout_alert")[before:]
        self.assertEqual([m["to"] for m in mails], [CLUB])
        self.assertEqual(mails[0]["body"].splitlines()[-1], LINE)

    def test_leaving_oneself_as_the_only_contact(self):
        self.leave(self.walk, self.bo)
        [mail] = self.mails("dropout_alert")
        self.assertEqual(mail["to"], CLUB)
        self.assertIn(LINE, mail["body"])

    def test_late_deposit_and_too_few_from_the_contacts_own_call(self):
        self.ok("PATCH", self.url, {"deposit": "10", "deposit_by": "2027-04-01", "needs_at_least": 9,
                                    "decide_by": "2027-04-01"}, who=self.bo)
        late = self.mails("deposit_late_contacts")[0]
        self.assertEqual(late["to"], CLUB)
        self.assertEqual(late["body"].splitlines()[-1], LINE)
        self.assertEqual(len(self.mails("deposit_late_contacts")), 3)  # one for each of Ann, Cy and Bo
        [few] = self.mails("too_few")
        self.assertEqual(few["to"], CLUB)
        self.assertEqual(few["body"].splitlines()[-1], LINE)

    def test_not_told_again_when_another_contact_arrives(self):
        self.drop_ann(self.bo)
        dee = self.member("Dee Ash", organiser=True)
        self.ok("PATCH", self.url, {"contacts": [self.bo, dee]})
        self.assertEqual(len(self.mails("dropout_alert")), 1)

    def test_over_budget_by_the_contacts_own_cost(self):
        self.ok("PATCH", self.url, {"budget": "10"})
        self.ok("POST", f"{self.url}/costs", {"description": "x", "amount": "500"}, who=self.bo)
        [mail] = self.mails("over_budget")
        self.assertEqual(mail["to"], CLUB)
        self.assertEqual(mail["body"].splitlines()[-1], LINE)

    def test_low_stars_goes_on_without_the_line(self):
        self.set_time(AFTER)
        self.ok("PUT", f"{self.url}/feedback", {"stars": 1}, who=self.bo)
        [mail] = self.mails("low_stars")
        self.assertEqual(mail["to"], CLUB)
        self.assertNotIn(LINE, mail["body"])

    def test_nothing_changes_for_a_trip_with_no_contact(self):
        self.ok("PATCH", self.url, {"contacts": []})
        self.drop_ann(self.bo)
        [mail] = self.mails("dropout_alert")
        self.assertEqual(mail["to"], CLUB)
        self.assertNotIn(LINE, mail["body"])


if __name__ == "__main__":
    unittest.main()
