import json

from club.settings import StartupProblem
from support import ClubTest, START

CONTACT = {"name": "Sam", "phone": "0700 111"}


class Missing(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann = self.member("Ann Lee", organiser=False)
        self.bob = self.member("Bob Ray", phone="")
        self.cy = self.member("Cy Dee")
        self.dan = self.member("Dan Fox")
        self.walk = self.trip(places=3)
        self.url = f"/trips/{self.walk}"
        for member in (self.ann, self.bob, self.cy):
            self.join(self.walk, member)
        self.join(self.walk, self.dan)        # waiting
        for member in (self.ann, self.bob, self.cy):
            self.ok("PUT", "/me/emergency", CONTACT, who=member)
        self.ok("PUT", "/me/emergency", CONTACT, who=self.dan)
        self.ok("PUT", f"/trips/{self.walk}/leader", {"member_id": self.ann})

    def people(self):
        return self.ok("GET", f"{self.url}/missing")["people"]

    def test_phone_only(self):
        self.assertEqual(self.people(), [{"member_id": self.bob, "name": "Bob Ray", "missing": ["phone"]}])
        self.assertEqual(self.ok("GET", f"{self.url}/missing", who=self.bob), {"missing": ["phone"]})
        self.assertEqual(self.ok("GET", f"{self.url}/missing", who=self.cy), {"missing": []})

    def test_who_may_see(self):
        self.assertEqual(self.call("GET", f"{self.url}/missing", who=self.dan)[0], 403)
        self.assertEqual(self.call("GET", "/trips/999/missing")[0], 404)
        self.assertEqual(self.ok("GET", f"{self.url}/missing", who=self.ann), {"missing": []})

    def test_all_five_in_order(self):
        self.ok("PATCH", self.url, {"deposit": "20", "questions": [{"text": "Boots?", "required": True},
                                                                   {"text": "Soup?", "required": True},
                                                                   {"text": "Hat?", "required": False}]})
        self.ok("POST", f"{self.url}/meals", {"name": "Stew", "kind": "dinner", "date": "2027-05-01",
                                              "ingredients": []})
        words = {p["member_id"]: p["missing"] for p in self.people()}
        self.assertEqual(words[self.bob], ["phone", "answers", "deposit", "diet"])
        self.assertEqual(words[self.cy], ["answers", "deposit", "diet"])
        self.ok("PUT", "/diet", {"diet": "none"}, who=self.cy)
        self.ok("PUT", f"{self.url}/answers", {"answers": {"1": "yes", "2": "no"}}, who=self.cy)
        self.ok("POST", f"{self.url}/deposits", {"member_id": self.cy, "amount": "20", "held_by": self.cy})
        self.assertNotIn(self.cy, [p["member_id"] for p in self.people()])

    def test_ask_mails_lines(self):
        self.ok("PATCH", self.url, {"deposit": "20", "questions": [{"text": "Boots?", "required": True}]})
        self.assertEqual(self.ok("POST", f"{self.url}/missing/ask"), {"asked": 3})
        body = [m["body"] for m in self.mails("missing") if m["to"] == "bob@example.org"][0]
        lines = body.split("\n")
        at = lines.index("Your phone number")
        self.assertEqual(lines[at:at + 3], ["Your phone number", "Your answer to: Boots?", "Your deposit: £20.00"])
        self.assertEqual(sorted(self.mailed("missing")), ["ann", "bob", "cy"])
        self.assertIn("Peak walk", self.mails("missing")[0]["subject"])

    def test_ask_not_twice_in_24_hours(self):
        self.assertEqual(self.ok("POST", f"{self.url}/missing/ask"), {"asked": 1})
        self.assertEqual(self.ok("POST", f"{self.url}/missing/ask"), {"asked": 0})
        self.at("2027-04-02T11:59:00Z")
        self.assertEqual(self.ok("POST", f"{self.url}/missing/ask"), {"asked": 0})
        self.at("2027-04-02T12:00:00Z")
        self.assertEqual(self.ok("POST", f"{self.url}/missing/ask"), {"asked": 1})
        self.assertEqual(self.mailed("missing"), ["bob", "bob"])

    def test_who_may_ask(self):
        self.assertEqual(self.call("POST", f"{self.url}/missing/ask", {}, who=self.cy)[0], 403)
        self.assertEqual(self.call("POST", f"{self.url}/missing/ask", {}, who=self.dan)[0], 403)
        self.assertEqual(self.ok("POST", f"{self.url}/missing/ask", {}, who=self.ann), {"asked": 1})
        self.assertEqual(self.call("POST", "/trips/999/missing/ask")[0], 404)

    def test_cancelled_or_started(self):
        self.ok("POST", f"{self.url}/cancel", {})
        self.assertEqual(self.ok("GET", f"{self.url}/missing")["people"][0]["member_id"], self.bob)
        status, reply = self.call("POST", f"{self.url}/missing/ask")
        self.assertEqual(status, 409)
        self.assertTrue(reply["message"])
        self.assertEqual(self.mails("missing"), [])

    def test_started(self):
        self.at("2027-05-01T09:00:00Z")
        self.assertEqual(self.call("POST", f"{self.url}/missing/ask")[0], 409)

    def test_log_only_when_sent(self):
        before = len(self.ok("GET", "/log")["log"])
        self.ok("POST", f"{self.url}/missing/ask")
        self.assertEqual(len(self.ok("GET", "/log")["log"]), before + 1)
        self.ok("POST", f"{self.url}/missing/ask")
        self.assertEqual(len(self.ok("GET", "/log")["log"]), before + 1)

    def test_export_carries_asked_and_old_export_loads(self):
        self.ok("POST", f"{self.url}/missing/ask")
        export = self.ok("GET", "/export")
        trip = [t for t in export["trips"] if t["id"] == self.walk][0]
        self.assertEqual(list(trip["missing_asked"]), [str(self.bob)])
        source = self.data / "new.json"
        source.write_text(json.dumps(export))
        fresh = self.data / "fresh"
        fresh.mkdir()
        self.data = fresh
        self.set_time("2027-04-01T12:30:00Z")
        self.open(IMPORT_FILE=str(source))
        self.assertEqual(self.ok("POST", f"{self.url}/missing/ask"), {"asked": 0})
        for t in export["trips"]:
            t.pop("missing_asked"), t.pop("missing_timed")
        old = self.data / "old.json"
        old.write_text(json.dumps(export))
        again = self.data / "again"
        again.mkdir()
        self.data = again
        self.open(IMPORT_FILE=str(old))
        self.assertEqual(self.ok("POST", f"{self.url}/missing/ask"), {"asked": 1})


class TimedMissing(ClubTest):
    config = {"missing_days": 3}

    def setUp(self):
        super().setUp()
        self.ann = self.member("Ann Lee")
        self.bob = self.member("Bob Ray", phone="")
        self.walk = self.trip(places=3)
        self.url = f"/trips/{self.walk}"
        self.ok("PUT", "/me/emergency", CONTACT, who=self.ann)
        self.ok("PUT", "/me/emergency", CONTACT, who=self.bob)
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)

    def test_sent_once_at_the_hour(self):
        self.at("2027-04-28T07:59:00Z")
        self.assertEqual(self.mails("missing"), [])
        self.at("2027-04-28T08:00:00Z")
        self.assertEqual(self.mailed("missing"), ["bob"])
        self.at("2027-04-29T12:00:00Z")
        self.assertEqual(self.mailed("missing"), ["bob"])

    def test_sent_after_hand_ask_too(self):
        self.ok("POST", f"{self.url}/missing/ask")
        self.at("2027-04-28T08:00:00Z")
        self.assertEqual(self.mailed("missing"), ["bob", "bob"])

    def test_nothing_missing_then_nothing_later(self):
        self.at("2027-04-28T08:00:00Z")
        self.assertEqual(self.mailed("missing"), ["bob"])
        self.ok("PATCH", "/me", {"timezone": "Europe/London"}, who=self.ann)
        self.at("2027-04-29T12:00:00Z")
        self.assertEqual(self.mailed("missing"), ["bob"])

    def test_late_arrival_gets_it_at_once(self):
        carl = self.member("Carl Poe", phone="")
        self.ok("PUT", "/me/emergency", CONTACT, who=carl)
        self.at("2027-04-29T12:00:00Z")
        self.join(self.walk, carl)
        self.at("2027-04-29T12:01:00Z")
        self.assertIn("carl", self.mailed("missing"))

    def test_late_arrival_with_nothing_missing_gets_none(self):
        dee = self.member("Dee Poe")
        self.ok("PUT", "/me/emergency", CONTACT, who=dee)
        self.at("2027-04-29T12:00:00Z")
        self.join(self.walk, dee)
        self.at("2027-04-29T12:01:00Z")
        self.assertNotIn("dee", self.mailed("missing"))

    def test_not_for_a_cancelled_trip(self):
        self.ok("POST", f"{self.url}/cancel", {})
        self.at("2027-04-28T08:00:00Z")
        self.assertEqual(self.mails("missing"), [])


class MissingSetting(ClubTest):
    def test_off_by_default(self):
        self.assertIsNone(self.office.settings.missing_days)

    def test_bad_settings(self):
        for bad in (0, 31, 1.5, "3", True, [], -1):
            (self.data / "config.json").write_text(json.dumps({"missing_days": bad}))
            with self.assertRaises(StartupProblem) as caught:
                self.open()
            self.assertNotIn("\n", str(caught.exception))
        for good in (1, 30, None):
            (self.data / "config.json").write_text(json.dumps({"missing_days": good}))
            self.open()
