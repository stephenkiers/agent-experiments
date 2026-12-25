"""What we still need from you."""

import json
import unittest

from support import AFTER, NOW, START, ClubTest

QS = [{"text": "Car?", "choices": ["Yes", "No"], "required": True}, {"text": "Boots?", "required": True},
      {"text": "Anything else?"}]


class MissingTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann = self.member("Ann Lee", phone="")
        self.bob, self.cat, self.dan = self.members("Bob Ray", "Cat Fox", "Dan Poe")
        self.walk = self.ok("POST", "/trips", {"title": "Hut", "starts_at": START, "places": 5, "deposit": "20",
                                               "questions": QS})["id"]
        self.url = f"/trips/{self.walk}"
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.join(self.walk, self.cat)
        for who in (self.bob, self.cat, self.dan, 1):
            self.ok("PUT", "/me/emergency", {"name": "Sam", "phone": "07"}, who=who)
        self.ok("PUT", self.url + "/answers", {"answers": {"1": "Yes", "2": "Size 9"}}, who=self.cat)
        self.ok("POST", self.url + "/deposits", {"member_id": self.cat, "held_by": 1, "amount": "20"})
        self.ok("POST", self.url + "/meals", {"name": "Stew", "kind": "dinner", "ingredients": []})
        self.ok("PUT", "/diet", {"diet": "none"}, who=self.cat)

    def people(self):
        return {p["member_id"]: p["missing"] for p in self.ok("GET", self.url + "/missing")["people"]}

    def test_organiser_sees_everybody_in_order(self):
        got = self.ok("GET", self.url + "/missing")["people"]
        self.assertEqual([p["member_id"] for p in got], [self.ann, self.bob])
        self.assertEqual(got[0], {"member_id": self.ann, "name": "Ann Lee",
                                  "missing": ["phone", "emergency", "answers", "deposit", "diet"]})
        self.assertEqual(got[1]["missing"], ["answers", "deposit", "diet"])

    def test_member_sees_own_only(self):
        self.assertEqual(self.ok("GET", self.url + "/missing", who=self.ann),
                         {"missing": ["phone", "emergency", "answers", "deposit", "diet"]})
        self.assertEqual(self.ok("GET", self.url + "/missing", who=self.cat), {"missing": []})
        self.refused(403, "GET", self.url + "/missing", who=self.dan)
        self.refused(404, "GET", "/trips/99/missing")
        self.refused(404, "GET", "/trips/99/missing", who=self.dan)

    def test_leader_sees_own(self):
        self.ok("PUT", self.url + "/leader", {"member_id": self.bob})
        self.assertEqual(self.ok("GET", self.url + "/missing", who=self.bob),
                         {"missing": ["answers", "deposit", "diet"]})

    def test_answers_only_while_can_answer(self):
        self.ok("PATCH", self.url, {"answers_by": "2027-04-10"})
        self.set_time("2027-04-12T09:00:00Z")
        self.assertEqual(self.ok("GET", self.url + "/missing", who=self.bob), {"missing": ["deposit", "diet"]})
        self.assertNotIn("answers", self.people()[self.ann])

    def test_deposit_part_paid_and_diet_told(self):
        self.ok("POST", self.url + "/deposits", {"member_id": self.bob, "held_by": 1, "amount": "5"})
        self.ok("PUT", "/diet", {"diet": "Vegan"}, who=self.bob)
        self.assertEqual(self.people()[self.bob], ["answers", "deposit"])
        self.ok("POST", self.url + "/deposits", {"member_id": self.bob, "held_by": 1, "amount": "20"})
        self.assertEqual(self.people()[self.bob], ["answers"])

    def test_no_meal_no_diet(self):
        other = self.trip(title="Plain")
        self.join(other, self.ann)
        self.assertNotIn("diet", self.ok("GET", f"/trips/{other}/missing", who=self.ann)["missing"])

    def test_ask(self):
        self.refused(403, "POST", self.url + "/missing/ask", {}, who=self.bob)
        self.refused(404, "POST", "/trips/99/missing/ask", {})
        self.assertEqual(self.ok("POST", self.url + "/missing/ask", {}), {"asked": 2})
        self.assertEqual(sorted(self.mailed("missing")), ["ann", "bob"])
        ann = [m for m in self.mails("missing") if m["to"].startswith("ann")][0]
        self.assertIn("Hut", ann["subject"])
        lines = ann["body"].splitlines()
        wanted = ["Your phone number", "Somebody to ring in an emergency", "Your answer to: Car?",
                  "Your answer to: Boots?", "Your deposit: £20.00", "What you eat"]
        positions = [lines.index(line) for line in wanted]
        self.assertEqual(positions, sorted(positions))
        bob = [m for m in self.mails("missing") if m["to"].startswith("bob")][0]
        self.assertNotIn("Your phone number", bob["body"])
        self.assertNotIn("0700", ann["body"])

    def test_ask_again_within_a_day(self):
        self.ok("POST", self.url + "/missing/ask", {})
        self.assertEqual(self.ok("POST", self.url + "/missing/ask", {}), {"asked": 0})
        self.at("2027-04-02T11:00:00Z")
        self.assertEqual(self.ok("POST", self.url + "/missing/ask", {}), {"asked": 0})
        self.at("2027-04-02T12:00:00Z")
        self.assertEqual(self.ok("POST", self.url + "/missing/ask", {}), {"asked": 2})
        self.assertEqual(len(self.mails("missing")), 4)

    def test_leader_may_ask_and_is_mailed_too(self):
        self.ok("PUT", self.url + "/leader", {"member_id": self.bob})
        self.assertEqual(self.ok("POST", self.url + "/missing/ask", {}, who=self.bob), {"asked": 2})
        self.assertEqual(self.mailed("missing"), ["ann", "bob"])
        self.assertEqual(self.ok("POST", self.url + "/missing/ask", {}, who=1), {"asked": 0})

    def test_log_only_when_asked(self):
        before = len(self.ok("GET", "/log")["log"])
        self.ok("POST", self.url + "/missing/ask", {})
        self.assertEqual(len(self.ok("GET", "/log")["log"]), before + 1)
        self.ok("POST", self.url + "/missing/ask", {})
        self.assertEqual(len(self.ok("GET", "/log")["log"]), before + 1)
        self.refused(403, "POST", self.url + "/missing/ask", {}, who=self.dan)
        self.assertEqual(len(self.ok("GET", "/log")["log"]), before + 1)

    def test_cancelled_and_started(self):
        self.ok("POST", self.url + "/cancel", {})
        self.refused(409, "POST", self.url + "/missing/ask", {})
        self.assertEqual(self.ok("GET", self.url + "/missing", who=self.ann)["missing"][0], "phone")
        self.ok("POST", self.url + "/restore", {})
        self.set_time("2027-05-01T09:00:00Z")
        self.refused(409, "POST", self.url + "/missing/ask", {})
        self.assertEqual(self.mails("missing"), [])
        self.ok("GET", self.url + "/missing")


class MissingTimedTest(ClubTest):
    config = {"missing_days": 3}

    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.walk = self.trip(places=2)
        self.url = f"/trips/{self.walk}"
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.join(self.walk, self.cat)       # waiting
        for who in (self.bob, 1):
            self.ok("PUT", "/me/emergency", {"name": "Sam", "phone": "07"}, who=who)

    def test_sent_at_the_time_once(self):
        self.at("2027-04-28T07:59:00Z")       # 08:59 BST: three days before the 1st, at nine, is 08:00Z
        self.assertEqual(self.mails("missing"), [])
        self.at("2027-04-28T08:00:00Z")
        self.assertEqual(self.mailed("missing"), ["ann"])
        self.at("2027-04-29T07:00:00Z")
        self.assertEqual(self.mailed("missing"), ["ann"])
        self.ok("POST", self.url + "/missing/ask", {})
        self.assertEqual(self.mailed("missing"), ["ann"])    # asked within a day of the mail

    def test_hand_ask_then_still_sent(self):
        self.ok("POST", self.url + "/missing/ask", {})
        self.assertEqual(self.mailed("missing"), ["ann"])
        self.at("2027-04-28T08:00:00Z")
        self.assertEqual(self.mailed("missing"), ["ann", "ann"])
        self.at("2027-04-29T08:00:00Z")
        self.assertEqual(self.mailed("missing"), ["ann", "ann"])

    def test_gets_a_place_later_at_once(self):
        self.at("2027-04-28T08:00:00Z")
        self.assertEqual(self.mailed("missing"), ["ann"])
        self.leave(self.walk, self.bob)       # cat moves up
        self.assertEqual(self.mailed("missing"), ["ann", "cat"])

    def test_nothing_missing_at_the_time_nothing_later(self):
        for who in (self.ann, self.cat):
            self.ok("PUT", "/me/emergency", {"name": "Sam", "phone": "07"}, who=who)
        self.at("2027-04-28T08:00:00Z")
        self.assertEqual(self.mails("missing"), [])
        self.ok("DELETE", "/me/emergency", who=self.bob)
        self.at("2027-04-29T08:00:00Z")
        self.assertEqual(self.mails("missing"), [])

    def test_members_own_clock(self):
        self.ok("PATCH", "/me", {"timezone": "Pacific/Auckland"}, who=self.ann)
        self.at("2027-04-27T20:59:00Z")      # 08:59 on the 28th in Auckland (NZST, UTC+12)
        self.assertEqual(self.mails("missing"), [])
        self.at("2027-04-27T21:00:00Z")
        self.assertEqual(self.mailed("missing"), ["ann"])

    def test_cancelled_or_started_sends_none(self):
        self.ok("POST", self.url + "/cancel", {})
        self.at("2027-04-28T08:00:00Z")
        self.assertEqual(self.mails("missing"), [])

    def test_export_carries_asked(self):
        self.ok("POST", self.url + "/missing/ask", {})
        data = self.ok("GET", "/export")
        self.assertIn("missing_asked", json.dumps(data))
        data.pop("exported_at", None)
        path = self.data / "again.json"
        path.write_text(json.dumps(data))
        self.data = self.data / "fresh"
        self.data.mkdir()
        self.set_time("2027-04-01T13:00:00Z")
        self.open(IMPORT_FILE=str(path))
        self.assertEqual(self.ok("POST", self.url + "/missing/ask", {}), {"asked": 0})

    def test_old_export_loads(self):
        data = self.ok("GET", "/export")
        data.pop("exported_at", None)
        text = json.dumps(data)
        for key in ("missing_asked", "missing_sent"):
            text = text.replace(f'"{key}": {{}}', '"x": 0').replace(f'"{key}": []', '"y": 0')
        path = self.data / "old.json"
        path.write_text(text)
        self.data = self.data / "fresh"
        self.data.mkdir()
        self.set_time(NOW)
        self.open(IMPORT_FILE=str(path))
        self.assertEqual(self.ok("POST", self.url + "/missing/ask", {})["asked"], 1)


class MissingSettingTest(ClubTest):
    def test_bad_values(self):
        for bad in (0, 31, 1.5, "3", True, -1, [3]):
            (self.data / "config.json").write_text(json.dumps({"missing_days": bad}))
            with self.assertRaises(StartupProblem):
                self.open()
        for good in (None, 1, 30):
            (self.data / "config.json").write_text(json.dumps({"missing_days": good}))
            self.open()


from club.settings import StartupProblem  # noqa: E402

if __name__ == "__main__":
    unittest.main()
