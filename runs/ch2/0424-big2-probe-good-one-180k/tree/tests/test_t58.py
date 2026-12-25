import json

from club.settings import StartupProblem
from support import AFTER, ClubTest

FROM = "2027-04-23T23:00:00Z"      # midnight starting 24 April in London: 7 days before 1 May
BEFORE = "2027-04-23T22:59:00Z"


class Alert(ClubTest):
    config = {"dropout_alert_days": 7}

    def setUp(self):
        super().setUp()
        self.ann, self.bo, self.cy, self.dee = self.members("Ann Lee", "Bo Ray", "Cy Dee", "Dee Fox")
        self.walk = self.trip(places=3)
        self.url = f"/trips/{self.walk}"
        for m in (self.ann, self.bo):
            self.join(self.walk, m)

    def alerts(self):
        return self.mails("dropout_alert")

    def test_setting_values(self):
        for bad in (0, -1, 1.5, "7", True, []):
            (self.data / "config.json").write_text(json.dumps({"dropout_alert_days": bad}))
            with self.assertRaises(StartupProblem) as caught:
                self.open()
            self.assertEqual(len(str(caught.exception).splitlines()), 1)
        (self.data / "config.json").write_text(json.dumps({"dropout_alert_days": None}))
        self.open()
        self.at(FROM)
        self.leave(self.walk, self.ann)
        self.assertEqual(self.alerts(), [])

    def test_default_sends_nothing(self):
        (self.data / "config.json").write_text("{}")
        self.open()
        self.at(FROM)
        self.leave(self.walk, self.ann)
        self.assertEqual(self.alerts(), [])

    def test_window_starts_at_local_midnight(self):
        self.at(BEFORE)
        self.leave(self.walk, self.ann)
        self.assertEqual(self.alerts(), [])
        self.at(FROM)
        self.leave(self.walk, self.bo)
        self.assertEqual(self.mailed("dropout_alert"), ["boss"])

    def test_not_after_start_and_nothing_later(self):
        self.at(AFTER)
        self.refused(409, "POST", f"{self.url}/dropout", {}, who=self.ann)
        self.assertEqual(self.alerts(), [])

    def test_mail_contents(self):
        self.at(FROM)
        self.leave(self.walk, self.ann)
        [mail] = self.alerts()
        self.assertEqual(mail["to"], "boss@example.org")
        self.assertIn("Ann Lee", mail["subject"])
        self.assertIn("Peak walk", mail["subject"])
        lines = mail["body"].split("\n")
        self.assertIn("Ann Lee has dropped out of Peak walk", mail["body"])
        self.assertIn("Going: 1 of 3", lines)
        self.assertIn("Waiting: 0", lines)
        self.assertIn("Was: nothing", lines)

    def test_waiting_passed_on_before_counting(self):
        walk = self.trip(places=2, title="Small")
        for m in (self.ann, self.bo, self.cy, self.dee):
            self.join(walk, m)
        self.at(FROM)
        self.leave(walk, self.ann)
        [mail] = [m for m in self.alerts() if "Small" in m["subject"]]
        lines = mail["body"].split("\n")
        self.assertIn("Going: 2 of 2", lines)
        self.assertIn("Waiting: 1", lines)

    def test_member_with_guest(self):
        walk = self.trip(places=5, title="Big")
        self.join(walk, self.ann, guest="Gus Hill")
        self.at(FROM)
        self.leave(walk, self.ann)
        [mail] = [m for m in self.alerts() if "Big" in m["subject"]]
        self.assertIn("Ann Lee + Gus Hill has dropped out", mail["body"])
        self.assertIn("Going: 0 of 5", mail["body"])

    def test_waiting_and_guest_only_and_cancelled_cause_none(self):
        self.join(self.walk, self.cy)
        self.join(self.walk, self.dee)      # cy is going (3 places), dee waits
        self.at(FROM)
        self.leave(self.walk, self.dee)
        self.assertEqual(self.alerts(), [])
        self.ok("POST", f"{self.url}/cancel", {})
        self.leave(self.walk, self.cy)
        self.assertEqual(self.alerts(), [])

    def test_was_lists_roles_in_order(self):
        walk = self.trip(places=6, title="Roles")
        for m in (self.ann, self.bo):
            self.join(walk, m)
        u = f"/trips/{walk}"
        self.ok("PUT", f"{u}/leader", {"member_id": self.ann})
        for name, kw in (("Stew", {"cook": self.ann, "shopper": self.bo}), ("Soup", {"shopper": self.ann})):
            self.ok("POST", f"{u}/meals", {"name": name, "kind": "dinner", "date": "2027-05-01",
                                           "ingredients": [{"item": "beef", "per_person": 1, "unit": "g"}], **kw})
        self.ok("POST", f"{u}/cars", {"seats": 2, "from": "Station", "leaves_at": "2027-05-01T06:00:00Z"},
                who=self.ann)
        self.ok("PATCH", u, {"duties": [{"name": "Washing up", "people": 2}, {"name": "Tea", "people": 1}]})
        self.ok("POST", f"{u}/duties", {"name": "tea"}, who=self.ann)
        self.ok("POST", f"{u}/duties", {"name": "washing up"}, who=self.ann)
        self.at(FROM)
        self.leave(walk, self.ann)
        [mail] = [m for m in self.alerts() if "Roles" in m["subject"]]
        self.assertIn("Was: leader, cook (Stew), shopper (Soup), driver, Washing up, Tea",
                      mail["body"].split("\n"))
        self.assertEqual(mail["body"].count("Was:"), 1)

    def test_organiser_removing_member_and_leaving_the_club(self):
        bea = self.member("Bea Org", organiser=True)
        self.ok("PATCH", self.url, {"contacts": [bea]})
        self.at(FROM)
        self.ok("POST", f"{self.url}/dropout", {"member_id": self.ann})
        self.assertEqual(self.mailed("dropped"), ["ann"])
        self.assertEqual(self.mailed("dropout_alert"), ["bea"])     # the organiser who did it is a contact no more
        self.ok("DELETE", f"/members/{self.bo}")
        self.assertEqual(self.mailed("dropout_alert"), ["bea", "bea"])
        self.assertIn("Bo Ray", self.alerts()[1]["subject"])

    def test_move_to_another_trip(self):
        other = self.trip(places=3, title="Other", starts_at="2027-06-01T08:00:00Z")
        self.at(FROM)
        self.ok("POST", f"{self.url}/transfer", {"to": other}, who=self.ann)
        [mail] = self.alerts()
        self.assertIn("Ann Lee", mail["subject"])
        self.assertIn("Peak walk", mail["subject"])

    def test_signing_up_again_and_dropping_again_is_told_again(self):
        self.at(FROM)
        self.leave(self.walk, self.ann)
        self.join(self.walk, self.ann)
        self.leave(self.walk, self.ann)
        self.assertEqual(len(self.alerts()), 2)

    def test_other_dropout_mails_still_sent(self):
        self.join(self.walk, self.cy)
        self.join(self.walk, self.dee)       # dee waits
        self.at(FROM)
        before = len(self.mails())
        self.leave(self.walk, self.ann)
        kinds = {m["kind"] for m in self.mails()[before:]}
        self.assertIn("dropout_alert", kinds)
        self.assertTrue(kinds - {"dropout_alert"})        # dee's mail about the free place

    def test_the_doer_is_not_mailed(self):
        self.at(FROM)
        self.ok("POST", f"{self.url}/dropout", {"member_id": self.ann})   # the organiser, a contact, did it
        self.assertEqual(self.mailed("dropout_alert"), [])


class FarOff(ClubTest):
    config = {"dropout_alert_days": 1}

    def test_one_day(self):
        ann, = self.members("Ann Lee")
        walk = self.trip()
        self.join(walk, ann)
        self.at("2027-04-29T22:59:00Z")      # 23:59 London on 29 April
        self.leave(walk, ann)
        self.assertEqual(len(self.mails("dropout_alert")), 0)
        self.join(walk, ann)
        self.at("2027-04-29T23:00:00Z")      # midnight into 30 April
        self.leave(walk, ann)
        self.assertEqual(self.mailed("dropout_alert"), ["boss"])
