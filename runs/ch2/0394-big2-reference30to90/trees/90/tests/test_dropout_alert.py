"""Telling the trip's contacts when somebody stops going, in the last days before a trip."""

import json
import tempfile
import unittest
from pathlib import Path

from club.settings import StartupProblem, read_club_settings
from support import ClubTest, START

OPENS = "2027-04-27T23:00:00Z"   # midnight beginning 28 April, London time: 3 days before 1 May
BEFORE = "2027-04-27T22:59:00Z"
LEAVES = "2027-05-01T07:00:00Z"


class DropoutAlertTest(ClubTest):
    config = {"dropout_alert_days": 3}

    def setUp(self):
        super().setUp()
        # Dee, another organiser, makes the calls: the trip's only contact (the boss) is not the one who caused them.
        self.stand_in = self.member("Dee Ash", organiser=True)
        self.ann, self.bob, self.cy, self.di = self.members("Ann Lee", "Bob Ray", "Cy Poe", "Di Fox")
        self.walk = self.trip(places=3)
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob, guest="Gus")
        self.join(self.walk, self.cy)       # waiting
        self.join(self.walk, self.di)       # waiting
        self.set_time(OPENS)

    def alerts(self):
        return self.mails("dropout_alert")

    def test_mail_to_contacts_with_the_counts(self):
        self.leave(self.walk, self.bob)
        [mail] = self.alerts()
        self.assertEqual(mail["to"], "boss@example.org")
        self.assertIn("Bob Ray", mail["subject"])
        self.assertIn("Peak walk", mail["subject"])
        lines = mail["body"].splitlines()
        self.assertIn("Bob Ray + Gus has stopped going", mail["body"])
        self.assertIn("Going: 3 of 3", lines)      # Cy moved up, and Di fits the free place
        self.assertIn("Waiting: 0", lines)
        self.assertIn("Was: nothing", lines)

    def test_counts_after_the_place_is_passed_on(self):
        self.leave(self.walk, self.ann)
        [mail] = self.alerts()
        self.assertIn("Going: 3 of 3", mail["body"].splitlines())  # Cy moved up
        self.assertIn("Waiting: 1", mail["body"].splitlines())

    def test_was_lists_everything_in_order(self):
        self.ok("PUT", f"/trips/{self.walk}/leader", {"member_id": self.ann})
        self.ok("PATCH", f"/trips/{self.walk}", {"duties": [{"name": "Washing up", "people": 2},
                                                           {"name": "fire", "people": 1}]})
        for name in ("Washing up", "fire"):
            self.ok("POST", f"/trips/{self.walk}/duties", {"name": name}, who=self.ann)
        self.ok("POST", f"/trips/{self.walk}/cars", {"seats": 2, "from": "Pub", "leaves_at": LEAVES}, who=self.ann)
        url = f"/trips/{self.walk}/meals"
        stew = self.ok("POST", url, {"name": "Stew", "kind": "dinner"})["id"]
        eggs = self.ok("POST", url, {"name": "Eggs", "kind": "breakfast"})["id"]
        for meal, role in ((eggs, "shopper"), (stew, "cook"), (stew, "shopper")):
            self.ok("POST", f"{url}/{meal}/volunteer", {"role": role, "volunteer": True}, who=self.ann)
        self.leave(self.walk, self.ann)
        [mail] = self.alerts()
        order = [m["name"] for m in self.ok("GET", url)["meals"]]
        meals = [(name, role) for name in order for role in ("cook", "shopper")
                 if (name, role) in (("Stew", "cook"), ("Stew", "shopper"), ("Eggs", "shopper"))]
        parts = ["leader"] + [f"{role} ({name})" for name, role in meals] + ["driver", "Washing up", "fire"]
        self.assertIn("Was: " + ", ".join(parts), mail["body"].splitlines())

    def test_before_the_window_nothing(self):
        self.set_time(BEFORE)
        self.leave(self.walk, self.ann)
        self.assertEqual(self.alerts(), [])

    def test_waiting_only_and_cancelled_and_guest_only(self):
        self.leave(self.walk, self.di)
        self.assertEqual(self.alerts(), [])
        self.ok("POST", f"/trips/{self.walk}/cancel")
        self.leave(self.walk, self.ann)
        self.assertEqual(self.alerts(), [])

    def test_organiser_drop_transfer_and_leaving_the_club(self):
        self.ok("POST", f"/trips/{self.walk}/dropout", {"member_id": self.ann})
        self.assertEqual(len(self.alerts()), 1)
        other = self.trip(starts_at="2027-05-08T08:00:00Z", title="Second")
        self.ok("POST", f"/trips/{self.walk}/transfer", {"to": other}, who=self.bob)
        self.assertEqual(len(self.alerts()), 2)
        self.assertIn("Bob Ray + Gus", self.alerts()[1]["body"])
        self.ok("DELETE", f"/members/{self.cy}")
        self.assertEqual(len(self.alerts()), 3)

    def test_again_after_signing_up_again(self):
        self.ok("PATCH", f"/trips/{self.walk}", {"places": 6})
        self.leave(self.walk, self.ann)
        self.join(self.walk, self.ann)
        self.join(self.walk, self.ann)
        self.leave(self.walk, self.ann)
        self.assertEqual(len(self.alerts()), 2)

    def test_not_after_the_start_and_other_mails_unchanged(self):
        self.leave(self.walk, self.ann)
        self.assertEqual(self.mailed("moved"), ["cy"])
        self.set_time("2027-05-02T08:00:00Z")
        self.assertEqual(self.call("POST", f"/trips/{self.walk}/dropout", {}, who=self.bob)[0], 409)
        self.assertEqual(len(self.alerts()), 1)


class DropoutAlertOffTest(ClubTest):
    def test_default_sends_nothing(self):
        ann, bob = self.members("Ann Lee", "Bob Ray")
        walk = self.trip(places=1)
        self.join(walk, ann)
        self.join(walk, bob)
        self.set_time("2027-04-29T08:00:00Z")
        self.leave(walk, ann)
        self.assertEqual(self.mails("dropout_alert"), [])
        self.assertEqual(self.mailed("moved"), ["bob"])


class DropoutAlertSettingTest(unittest.TestCase):
    def read(self, value):
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "config.json").write_text(json.dumps({"dropout_alert_days": value}))
            return read_club_settings(Path(folder)).dropout_alert_days

    def test_values(self):
        self.assertIsNone(self.read(None))
        self.assertEqual(self.read(1), 1)
        self.assertEqual(self.read(30), 30)
        for bad in (0, -1, 1.5, 2.0, "3", True, [1]):
            with self.subTest(bad=bad), self.assertRaises(StartupProblem):
                self.read(bad)


if __name__ == "__main__":
    unittest.main()
