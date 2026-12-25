from support import AFTER, BOSS, ClubTest

FROM = "2027-04-23T23:00:00Z"      # inside the 7 days before 1 May
LINE = "Sent to you because the trip's only contact did this."


class Base(ClubTest):
    config = {"dropout_alert_days": 7}

    def setUp(self):
        super().setUp()
        self.ann, self.bo = self.members("Ann Lee", "Bo Ray")
        self.bea = self.member("Bea Org", organiser=True)
        self.walk = self.trip(places=5)
        self.url = f"/trips/{self.walk}"
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bo)
        self.ok("PATCH", self.url, {"contacts": [self.bea]})
        self.at(FROM)

    def alerts(self):
        return self.mails("dropout_alert")


class WithClubContact(Base):
    config = {"dropout_alert_days": 7, "club_contact": "hello@example.org"}

    def test_goes_to_the_club_contact_with_the_line(self):
        self.ok("POST", f"{self.url}/dropout", {"member_id": self.ann}, who=self.bea)
        [mail] = self.alerts()
        self.assertEqual(mail["to"], "hello@example.org")
        self.assertIn(LINE, mail["body"])
        self.assertEqual(mail["body"].rstrip().splitlines()[-1], LINE)
        self.assertIn("Ann Lee", mail["subject"])

    def test_normal_mail_when_someone_else_did_it(self):
        self.leave(self.walk, self.ann)
        [mail] = self.alerts()
        self.assertEqual(mail["to"], "bea@example.org")
        self.assertNotIn(LINE, mail["body"])

    def test_one_mail_each_time(self):
        self.ok("POST", f"{self.url}/dropout", {"member_id": self.ann}, who=self.bea)
        self.ok("POST", f"{self.url}/dropout", {"member_id": self.bo}, who=self.bea)
        self.assertEqual([m["to"] for m in self.alerts()], ["hello@example.org"] * 2)
        self.ok("PATCH", self.url, {"contacts": [self.bea, 1]})            # another contact later: nothing new
        self.assertEqual(len(self.alerts()), 2)

    def test_only_contact_is_the_boss_so_club_contact_gets_it(self):
        self.ok("PATCH", self.url, {"contacts": [1]})
        self.ok("POST", f"{self.url}/dropout", {"member_id": self.ann})
        [mail] = self.alerts()
        self.assertEqual(mail["to"], "hello@example.org")
        self.assertIn(LINE, mail["body"])

    def test_trip_with_no_contact_has_no_line(self):
        self.office.record.trips[self.walk].contacts = []
        self.leave(self.walk, self.ann)
        [mail] = self.alerts()
        self.assertEqual(mail["to"], "hello@example.org")
        self.assertNotIn(LINE, mail["body"])

    def test_low_stars_has_no_line(self):
        self.join(self.walk, self.bea)
        self.ok("PUT", f"{self.url}/leader", {"member_id": self.bea})
        self.at(AFTER)
        self.ok("PUT", f"{self.url}/feedback", {"stars": 1, "comment": "Awful"}, who=self.bea)
        [mail] = self.mails("low_stars")
        self.assertEqual(mail["to"], "hello@example.org")
        self.assertNotIn(LINE, mail["body"])

    def test_too_few_set_by_the_contact(self):
        self.at("2027-04-20T12:00:00Z")
        self.ok("PATCH", self.url, {"needs_at_least": 5, "decide_by": "2027-04-19"}, who=self.bea)
        [mail] = self.mails("too_few")
        self.assertEqual(mail["to"], "hello@example.org")
        self.assertIn(LINE, mail["body"])

    def test_deposit_day_set_by_the_contact(self):
        self.at("2027-04-20T12:00:00Z")
        self.ok("PATCH", self.url, {"deposit": "10", "deposit_by": "2027-04-19"}, who=self.bea)
        mails = self.mails("deposit_late_contacts")
        self.assertTrue(mails)                                     # one for each who is short
        self.assertEqual({m["to"] for m in mails}, {"hello@example.org"})
        self.assertTrue(all(LINE in m["body"] for m in mails))

    def test_over_budget_through_the_contacts_cost(self):
        self.ok("PATCH", self.url, {"budget": "10"}, who=self.bea)
        self.ok("POST", f"{self.url}/costs", {"description": "Hut", "amount": "50"}, who=self.bea)
        [mail] = self.mails("over_budget")
        self.assertEqual(mail["to"], "hello@example.org")
        self.assertIn(LINE, mail["body"])

    def test_two_contacts_one_made_the_call_is_as_before(self):
        cat = self.member("Cat Org", organiser=True)
        self.ok("PATCH", self.url, {"contacts": [self.bea, cat]})
        self.ok("POST", f"{self.url}/dropout", {"member_id": self.ann}, who=self.bea)
        self.assertEqual(self.mailed("dropout_alert"), ["cat"])
        self.assertNotIn(LINE, self.alerts()[0]["body"])

    def test_contact_who_has_left_does_not_stop_it(self):
        cat = self.member("Cat Org", organiser=True)
        self.ok("PATCH", self.url, {"contacts": [self.bea, cat]})
        self.ok("DELETE", f"/members/{cat}")
        self.ok("POST", f"{self.url}/dropout", {"member_id": self.ann}, who=self.bea)
        [mail] = self.alerts()
        self.assertEqual(mail["to"], "hello@example.org")
        self.assertIn(LINE, mail["body"])

    def test_contact_who_is_no_longer_an_organiser_does_not_count(self):
        cat = self.member("Cat Org", organiser=True)
        self.ok("PATCH", self.url, {"contacts": [self.bea, cat]})
        self.office.record.members[cat].organiser = False
        self.ok("POST", f"{self.url}/dropout", {"member_id": self.ann}, who=self.bea)
        [mail] = self.alerts()
        self.assertEqual(mail["to"], "hello@example.org")

    def test_address_of_the_doer_gets_nothing(self):
        self.ok("PATCH", "/me", {"second_email": "hello@example.org"}, who=self.bea)
        self.ok("POST", f"{self.url}/dropout", {"member_id": self.ann}, who=self.bea)
        self.assertEqual(self.alerts(), [])

    def test_timed_mail_is_not_a_calls_mail(self):
        self.ok("PATCH", self.url, {"contacts": [self.bea], "needs_at_least": 5, "decide_by": "2027-04-26"},
                who=self.bea)
        self.set_time("2027-04-27T12:00:00Z")       # the day passed; the contact's next call must not hide it
        self.ok("GET", "/me", who=self.bea)
        [mail] = self.mails("too_few")
        self.assertEqual(mail["to"], "bea@example.org")
        self.assertNotIn(LINE, mail["body"])


class WithoutClubContact(Base):
    def test_goes_to_the_first_organiser(self):
        self.ok("POST", f"{self.url}/dropout", {"member_id": self.ann}, who=self.bea)
        [mail] = self.alerts()
        self.assertEqual(mail["to"], BOSS)
        self.assertIn(LINE, mail["body"])

    def test_nobody_when_it_is_the_callers_own_address(self):
        self.ok("PATCH", self.url, {"contacts": [1]})
        self.ok("POST", f"{self.url}/dropout", {"member_id": self.ann})
        self.assertEqual(self.alerts(), [])

    def test_first_organisers_second_address_too(self):
        self.ok("PATCH", "/me", {"second_email": "boss2@example.org"}, who=1)
        self.ok("POST", f"{self.url}/dropout", {"member_id": self.ann}, who=self.bea)
        self.assertEqual(sorted(m["to"] for m in self.alerts()), ["boss2@example.org", BOSS])

    def test_first_organiser_second_address_is_the_callers(self):
        self.ok("PATCH", "/me", {"second_email": "boss2@example.org"}, who=1)
        self.ok("PATCH", self.url, {"contacts": [1]})
        self.ok("POST", f"{self.url}/dropout", {"member_id": self.ann})
        self.assertEqual(self.alerts(), [])
