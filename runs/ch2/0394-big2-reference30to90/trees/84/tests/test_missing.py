"""What we still need: who is missing what, asking by hand, the timed mail, and the setting."""

import json
import tempfile
import unittest
from pathlib import Path

from club.settings import StartupProblem
from support import ClubTest, START

DUE = "2027-04-28T08:00:00Z"        # 3 days before, 09:00 club time (BST)
JUST_BEFORE = "2027-04-28T07:59:59Z"
CONTACT = {"name": "Sam", "phone": "07700 900123"}


class MissingTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cy, self.dee = self.members("Ann Lee", "Bo Kay", "Cy Poe", "Dee Fox")
        self.ok("PATCH", f"/members/{self.bob}", {"phone": ""})
        self.walk = self.trip(places=3)
        self.url = f"/trips/{self.walk}/missing"
        for who in (self.ann, self.bob, self.cy, self.dee):  # dee is waiting
            self.join(self.walk, who)
        for who in (self.ann, self.cy):
            self.ok("PUT", "/me/emergency", CONTACT, who=who)

    def people(self, who=1):
        return {p["member_id"]: p["missing"] for p in self.ok("GET", self.url, who=who)["people"]}


class ListTest(MissingTest):
    def test_organiser_sees_everyone_going_with_something_missing(self):
        reply = self.ok("GET", self.url)
        self.assertEqual(reply["people"], [{"member_id": self.bob, "name": "Bo Kay",
                                            "missing": ["phone", "emergency"]}])

    def test_phone_and_emergency_order_and_sign_up_order(self):
        self.ok("DELETE", "/me/emergency", who=self.ann)
        self.assertEqual([p["member_id"] for p in self.ok("GET", self.url)["people"]], [self.ann, self.bob])

    def test_member_sees_own_only(self):
        self.assertEqual(self.ok("GET", self.url, who=self.bob), {"missing": ["phone", "emergency"]})
        self.assertEqual(self.ok("GET", self.url, who=self.ann), {"missing": []})

    def test_refused_and_not_found(self):
        self.refused(403, "GET", self.url, who=self.dee)  # waiting
        other = self.member("Eve Ray")
        self.refused(403, "GET", self.url, who=other)
        self.refused(404, "GET", "/trips/99/missing")
        self.assertEqual(self.call("GET", self.url, who=None)[0], 401)

    def test_leader_who_is_not_an_organiser_sees_own_only(self):
        self.ok("PUT", f"/trips/{self.walk}/leader", {"member_id": self.bob})
        self.assertEqual(self.ok("GET", self.url, who=self.bob), {"missing": ["phone", "emergency"]})

    def test_answers(self):
        self.ok("PATCH", f"/trips/{self.walk}", {"questions": [
            {"text": "Crampons?", "choices": ["Yes", "No"], "required": True},
            {"text": "Train", "required": False}, {"text": "Boots\nsize?", "required": True}],
            "answers_by": "2027-04-20"})
        self.assertEqual(self.people()[self.ann], ["answers"])
        self.ok("PUT", f"/trips/{self.walk}/answers", {"answers": {"1": "Yes", "3": "42"}}, who=self.ann)
        self.assertNotIn(self.ann, self.people())
        self.ok("PUT", f"/trips/{self.walk}/answers", {"answers": {"3": None}}, who=self.ann)
        self.assertEqual(self.people()[self.ann], ["answers"])
        self.at("2027-04-21T12:00:00Z")  # the last day has gone: they can no longer answer
        self.assertNotIn(self.ann, self.people())
        self.assertEqual(self.people()[self.bob], ["phone", "emergency"])

    def test_deposit(self):
        self.ok("PATCH", f"/trips/{self.walk}", {"deposit": "10.00"})
        self.assertEqual(self.people()[self.ann], ["deposit"])
        self.ok("POST", f"/trips/{self.walk}/deposits", {"member_id": self.ann, "held_by": 1, "amount": "4.00"})
        self.assertEqual(self.people()[self.ann], ["deposit"])
        self.ok("POST", f"/trips/{self.walk}/deposits", {"member_id": self.ann, "held_by": 1})
        self.assertNotIn(self.ann, self.people())
        self.assertEqual(self.people()[self.bob], ["phone", "emergency", "deposit"])

    def test_diet_needs_a_meal(self):
        self.assertNotIn(self.ann, self.people())
        self.ok("POST", f"/trips/{self.walk}/meals", {"name": "Stew", "kind": "dinner", "ingredients": []})
        self.assertEqual(self.people()[self.ann], ["diet"])
        self.ok("PUT", "/diet", {"diet": "none"}, who=self.ann)
        self.assertNotIn(self.ann, self.people())
        self.assertEqual(self.people()[self.bob], ["phone", "emergency", "diet"])

    def test_cancelled_trip_still_answers(self):
        self.ok("POST", f"/trips/{self.walk}/cancel")
        self.assertEqual(self.ok("GET", self.url)["people"][0]["member_id"], self.bob)


class AskTest(MissingTest):
    def test_ask_mails_those_missing_something(self):
        self.assertEqual(self.ok("POST", f"{self.url}/ask"), {"asked": 1})
        self.assertEqual(self.mailed("missing"), ["bo"])
        mail = self.mails("missing")[0]
        self.assertIn("Peak walk", mail["subject"])
        lines = mail["body"].splitlines()
        self.assertEqual(lines[lines.index("Your phone number") + 1], "Somebody to ring in an emergency")

    def test_body_lines_in_order(self):
        self.ok("PATCH", f"/trips/{self.walk}", {"deposit": "20.00", "questions": [
            {"text": "Crampons?", "required": True}, {"text": "Boots?", "required": True}]})
        self.ok("POST", f"/trips/{self.walk}/meals", {"name": "Stew", "kind": "dinner", "ingredients": []})
        self.ok("POST", f"{self.url}/ask")
        body = [m for m in self.mails("missing") if m["to"].startswith("bo@")][0]["body"]
        lines = [l for l in body.splitlines() if l]
        start = lines.index("Your phone number")
        self.assertEqual(lines[start:start + 6], [
            "Your phone number", "Somebody to ring in an emergency", "Your answer to: Crampons?",
            "Your answer to: Boots?", "Your deposit: £20.00", "What you eat"])

    def test_not_twice_within_a_day(self):
        self.ok("POST", f"{self.url}/ask")
        self.at("2027-04-02T11:59:00Z")
        self.assertEqual(self.ok("POST", f"{self.url}/ask"), {"asked": 0})
        self.at("2027-04-02T12:00:00Z")
        self.assertEqual(self.ok("POST", f"{self.url}/ask"), {"asked": 1})
        self.assertEqual(self.mailed("missing"), ["bo", "bo"])

    def test_nothing_missing_asks_nobody(self):
        self.ok("PATCH", f"/members/{self.bob}", {"phone": "07"})
        self.ok("PUT", "/me/emergency", CONTACT, who=self.bob)
        self.assertEqual(self.ok("POST", f"{self.url}/ask"), {"asked": 0})
        self.assertEqual(self.mails("missing"), [])

    def test_who_may_ask(self):
        self.refused(403, "POST", f"{self.url}/ask", who=self.cy)
        self.refused(403, "POST", f"{self.url}/ask", who=self.dee)
        self.refused(404, "POST", "/trips/99/missing/ask")
        self.ok("PUT", f"/trips/{self.walk}/leader", {"member_id": self.cy})
        self.assertEqual(self.ok("POST", f"{self.url}/ask", who=self.cy), {"asked": 1})

    def test_cancelled_or_started_is_refused(self):
        self.ok("POST", f"/trips/{self.walk}/cancel")
        self.assertTrue(self.refused(409, "POST", f"{self.url}/ask"))
        self.assertEqual(self.mails("missing"), [])
        self.ok("POST", f"/trips/{self.walk}/restore")
        self.set_time("2027-05-01T09:00:00Z")
        self.assertTrue(self.refused(409, "POST", f"{self.url}/ask"))
        self.assertEqual(self.ok("GET", self.url)["people"][0]["member_id"], self.bob)


class TimedTest(MissingTest):
    config = {"missing_days": 3}

    def test_sent_once_at_the_hour(self):
        self.at(JUST_BEFORE)
        self.assertEqual(self.mails("missing"), [])
        self.at(DUE)
        self.assertEqual(self.mailed("missing"), ["bo"])
        self.at("2027-04-30T10:00:00Z")
        self.assertEqual(self.mailed("missing"), ["bo"])

    def test_sent_also_after_a_hand_ask(self):
        self.ok("POST", f"{self.url}/ask")
        self.at(DUE)
        self.assertEqual(self.mailed("missing"), ["bo", "bo"])

    def test_member_zone_decides(self):
        self.ok("PATCH", f"/members/{self.bob}", {"timezone": "Asia/Tokyo"})
        self.at("2027-04-28T00:00:00Z")
        self.assertEqual(self.mailed("missing"), ["bo"])

    def test_nothing_missing_then_nothing_later(self):
        self.at(DUE)
        self.ok("DELETE", "/me/emergency", who=self.ann)
        self.at("2027-04-29T10:00:00Z")
        self.assertEqual(self.mailed("missing"), ["bo"])

    def test_late_place_gets_it_at_once(self):
        self.at(DUE)
        self.leave(self.walk, self.cy)  # dee moves up, and has no emergency contact
        self.assertEqual(self.mailed("missing"), ["bo", "dee"])
        self.leave(self.walk, self.dee)
        self.join(self.walk, self.dee)
        self.assertEqual(self.mailed("missing").count("dee"), 1)

    def test_cancelled_or_started_sends_none(self):
        self.ok("POST", f"/trips/{self.walk}/cancel")
        self.at(DUE)
        self.assertEqual(self.mails("missing"), [])
        self.ok("POST", f"/trips/{self.walk}/restore")
        self.assertEqual(self.mailed("missing"), ["bo"])
        late = self.trip(starts_at="2027-05-10T08:00:00Z", title="Late walk")
        self.join(late, self.bob)
        self.at("2027-05-11T00:00:00Z")
        self.assertEqual([m for m in self.mails("missing") if "Late" in m["subject"]], [])

    def test_off_by_default(self):
        other = tempfile.TemporaryDirectory()
        self.addCleanup(other.cleanup)
        (Path(other.name) / "config.json").write_text("{}")
        self.open(DATA_DIR=other.name)
        self.assertIsNone(self.office.settings.missing_days)


class OffTest(MissingTest):
    def test_no_setting_sends_nothing(self):
        self.at("2027-04-30T10:00:00Z")
        self.assertEqual(self.mails("missing"), [])


class SettingTest(ClubTest):
    def check(self, value):
        folder = Path(tempfile.mkdtemp(dir=self.data))
        (folder / "config.json").write_text(json.dumps({"missing_days": value}))
        self.open(DATA_DIR=str(folder))

    def test_good_values(self):
        for value in (None, 1, 30):
            self.check(value)
            self.assertEqual(self.office.settings.missing_days, value)

    def test_bad_values_stop_the_server(self):
        for value in (0, 31, -1, 1.5, "3", True, [], {}):
            with self.subTest(value=value):
                with self.assertRaises(StartupProblem) as caught:
                    self.check(value)
                self.assertNotIn("\n", str(caught.exception))


class ExportTest(MissingTest):
    config = {"missing_days": 3}

    def test_export_carries_who_was_asked_and_when(self):
        self.ok("POST", f"{self.url}/ask")
        self.at(DUE)
        trip = self.ok("GET", "/export")["trips"][0]
        self.assertEqual(trip["missing_noted"], [self.ann, self.bob, self.cy])
        self.assertEqual(list(trip["missing_asked"]), [str(self.bob)])
        source = self.data / "export.json"
        source.write_text(json.dumps(self.ok("GET", "/export")))
        other = self.data / "again"
        self.open(DATA_DIR=str(other), IMPORT_FILE=str(source))
        before = len(self.mails("missing"))
        self.at("2027-04-30T10:00:00Z")
        self.assertEqual(len(self.mails("missing")), before)
        self.assertEqual(self.office.record.trips[self.walk].missing_asked[self.bob].isoformat()[:10], "2027-04-28")
        self.assertEqual(self.ok("POST", f"{self.url}/ask"), {"asked": 0})  # asked a day ago, before the restart

    def test_old_export_loads(self):
        export = self.ok("GET", "/export")
        for trip in export["trips"]:
            del trip["missing_noted"], trip["missing_asked"]
        source = self.data / "old.json"
        source.write_text(json.dumps(export))
        self.open(DATA_DIR=str(self.data / "new"), IMPORT_FILE=str(source))
        trip = self.office.record.trips[self.walk]
        self.assertEqual((trip.missing_noted, trip.missing_asked), ([], {}))


if __name__ == "__main__":
    unittest.main()
