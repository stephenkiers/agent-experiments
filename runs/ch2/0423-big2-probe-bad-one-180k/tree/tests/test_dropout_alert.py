"""Tell the contacts when somebody drops out in the last days."""

import json
import unittest

from club.settings import StartupProblem
from support import ClubTest

BEFORE = "2027-04-27T22:59:00Z"   # one minute before midnight, 28 April in London
INSIDE = "2027-04-27T23:00:00Z"
LEAVES = "2027-05-01T06:00:00Z"


class AlertTest(ClubTest):
    config = {"dropout_alert_days": 3}

    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.walk = self.trip(places=3)
        self.url = f"/trips/{self.walk}"

    def alerts(self):
        return self.mails("dropout_alert")

    def test_bad_values(self):
        for value in (0, -1, "3", 1.5, True, False, []):
            (self.data / "config.json").write_text(json.dumps({"dropout_alert_days": value}))
            with self.assertRaises(StartupProblem):
                self.open()

    def test_window_edges(self):
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.set_time(BEFORE)
        self.leave(self.walk, self.ann)
        self.assertEqual(self.alerts(), [])
        self.set_time(INSIDE)
        self.leave(self.walk, self.bob)
        self.assertEqual(len(self.alerts()), 1)

    def test_not_set_sends_nothing(self):
        (self.data / "config.json").write_text("{}")
        self.open()
        self.join(self.walk, self.ann)
        self.set_time(INSIDE)
        self.leave(self.walk, self.ann)
        self.assertEqual(self.alerts(), [])

    def test_report(self):
        self.join(self.walk, self.ann, guest="Gus")
        self.join(self.walk, self.bob)
        self.join(self.walk, self.cat)
        self.join(self.walk, self.bob)   # no change
        waiting = self.member("Wait Er")
        self.join(self.walk, waiting)
        self.ok("PUT", f"{self.url}/leader", {"member_id": self.ann})
        self.ok("PATCH", self.url, {"duties": [{"name": "Fire", "people": 1}, {"name": "Washing up", "people": 1}]})
        self.ok("POST", f"{self.url}/duties", {"name": "washing up"}, who=self.ann)
        self.ok("POST", f"{self.url}/duties", {"name": "fire"}, who=self.ann)
        later = self.ok("POST", f"{self.url}/meals", {"name": "Lunch", "kind": "lunch", "date": "2027-05-02"})["id"]
        first = self.ok("POST", f"{self.url}/meals", {"name": "Dinner", "kind": "dinner", "date": "2027-05-01"})["id"]
        for meal, role in ((later, "shopper"), (first, "cook"), (later, "cook")):
            self.ok("POST", f"{self.url}/meals/{meal}/volunteer", {"role": role}, who=self.ann)
        self.ok("POST", f"{self.url}/cars", {"seats": 2, "from": "Station", "leaves_at": LEAVES}, who=self.ann)
        self.set_time(INSIDE)
        self.leave(self.walk, self.ann)
        row = self.alerts()[0]
        self.assertIn("Ann Lee", row["subject"])
        self.assertIn("Peak walk", row["subject"])
        self.assertEqual(row["body"].split("\n\n")[1].split("\n"),
                         ["Ann Lee + Gus", "Going: 3 of 3", "Waiting: 0",
                          "Was: leader, cook (Dinner), cook (Lunch), shopper (Lunch), driver, Fire, Washing up"])

    def test_was_nothing_and_waiting_passed_on(self):
        for one in (self.ann, self.bob, self.cat):
            self.join(self.walk, one)
        late = self.member("Late One")
        self.join(self.walk, late)
        self.set_time(INSIDE)
        self.leave(self.walk, self.bob)
        lines = self.alerts()[0]["body"].split("\n\n")[1].split("\n")
        self.assertEqual(lines, ["Bob Ray", "Going: 3 of 3", "Waiting: 0", "Was: nothing"])

    def test_going_is_told(self):
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob, guest="Gus")
        self.set_time(INSIDE)
        self.leave(self.walk, self.bob)
        self.assertEqual(len(self.alerts()), 1)

    def test_only_waiting_no_alert(self):
        self.join(self.walk, self.ann, guest="Gus")
        self.join(self.walk, self.bob)
        self.join(self.walk, self.cat)
        self.assertEqual(self.standing(self.walk, self.cat)["status"], "waiting")
        self.set_time(INSIDE)
        self.leave(self.walk, self.cat)
        self.assertEqual(self.alerts(), [])

    def test_cancelled_no_alert(self):
        self.join(self.walk, self.ann)
        self.set_time(INSIDE)
        self.ok("POST", f"{self.url}/cancel", {})
        self.assertEqual(self.alerts(), [])

    def test_again_after_rejoining(self):
        self.set_time(INSIDE)
        for _ in range(2):
            self.join(self.walk, self.ann)
            self.leave(self.walk, self.ann)
        self.assertEqual(len(self.alerts()), 2)

    def test_organiser_removal_and_leaving_the_club(self):
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        boss2 = self.member("Second Boss", organiser=True)
        self.ok("PATCH", self.url, {"contacts": [1, boss2]})
        self.set_time(INSIDE)
        self.ok("DELETE", f"/members/{self.ann}")
        self.assertEqual(self.mailed("dropout_alert"), ["second"])
        self.assertIn("Ann Lee", self.alerts()[0]["subject"])

    def test_transfer_and_started(self):
        other = self.trip(places=3, starts_at="2027-05-10T08:00:00Z", title="Far walk")
        self.join(self.walk, self.ann)
        self.set_time(INSIDE)
        self.ok("POST", f"{self.url}/transfer", {"to": other}, who=self.ann)
        self.assertEqual(len(self.alerts()), 1)
        self.assertIn("Peak walk", self.alerts()[0]["subject"])
        self.assertEqual(self.mailed("dropped"), [])

    def test_other_mails_as_before(self):
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.join(self.walk, self.cat)
        waiting = self.member("Wait Er")
        self.join(self.walk, waiting)
        self.set_time(INSIDE)
        self.leave(self.walk, self.bob)
        self.assertEqual(self.mailed("moved"), ["wait"])
        self.assertEqual(len(self.alerts()), 1)
        self.assertIn("Waiting: 0", self.alerts()[0]["body"])
        self.assertIn("Going: 3 of 3", self.alerts()[0]["body"])

    def test_actor_contact_not_mailed(self):
        self.join(self.walk, 1)
        self.set_time(INSIDE)
        self.leave(self.walk, 1)
        self.assertEqual(self.alerts(), [])


if __name__ == "__main__":
    unittest.main()
