"""One note with everything in it."""

import json
import unittest

from club.settings import StartupProblem
from support import NOW, START, ClubTest

LEAVES = "2027-05-01T05:30:00Z"      # 06:30 club time
DUE = "2027-04-28T08:00:00Z"         # 3 days before, 09:00 club time


class NoteTest(ClubTest):
    config = {"joining_note_days": 3}

    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat, self.dan = self.members("Ann Lee", "Bob Ray", "Cat Fox", "Dan Poe")
        self.walk = self.trip(places=6)
        self.url = f"/trips/{self.walk}"
        for who in (self.ann, self.bob, self.cat):
            self.join(self.walk, who)
        self.join(self.walk, self.dan)

    def note(self, who):
        return self.ok("GET", self.url + "/note", who=who)["text"]

    def test_plain_note_lines_in_order(self):
        self.assertEqual(self.note(self.ann).split("\n"), [
            "When: Saturday 1 May 2027 at 09:00", "Meet: to be told", "Leader: none", "Room: not known yet",
            "Meals: none"])

    def test_full_note(self):
        self.ok("PATCH", self.url, {"meeting_point": "Station"})
        self.ok("PUT", self.url + "/rooms", {"rooms": [{"name": "Dorm", "beds": 2}, {"name": "Loft", "beds": 4}]})
        self.ok("PUT", self.url + "/leader", {"member_id": self.bob})
        car = self.ok("POST", self.url + "/cars", {"seats": 2, "from": "the station", "leaves_at": LEAVES},
                      who=self.bob)["id"]
        self.ok("POST", f"{self.url}/cars/{car}/ride", {}, who=self.ann)
        second = self.ok("POST", self.url + "/meals", {"name": "Stew", "kind": "dinner", "date": "2027-05-01"})["id"]
        self.ok("POST", self.url + "/meals", {"name": "Eggs", "kind": "breakfast", "date": "2027-04-30"})
        self.ok("POST", self.url + "/meals", {"name": "Soup", "kind": "lunch"})
        self.ok("POST", f"{self.url}/meals/{second}/attendance", {"eating": False}, who=self.ann)
        lines = self.note(self.ann).split("\n")
        self.assertEqual(lines[:3], ["When: Saturday 1 May 2027 at 09:00", "Meet: Station", "Leader: Bob R."])
        self.assertTrue(lines[3].startswith("Room: "))
        self.assertIn("Lift: Bob R. from the station at Saturday 1 May 2027 at 06:30", lines)
        self.assertEqual(lines[-1], "Meals: Eggs, Soup")
        self.assertEqual(self.note(self.bob).split("\n")[2], "Leader: Bob Ray")
        self.assertIn("Lift: you are driving", self.note(self.bob).split("\n"))
        self.assertNotIn("Lift", self.note(self.cat))
        keys = [line.split(":")[0] for line in self.note(self.ann).split("\n")]
        self.assertEqual(keys[0:3] + keys[-1:], ["When", "Meet", "Leader", "Meals"])

    def test_room_and_sharing(self):
        self.ok("PUT", self.url + "/rooms", {"rooms": [{"name": "Dorm", "beds": 2}, {"name": "Loft", "beds": 2}]})
        text = self.note(self.ann)
        lines = text.split("\n")
        room = next(line for line in lines if line.startswith("Room: "))
        names = {"Dorm", "Loft"}
        self.assertIn(room[6:], names)
        index = lines.index(room)
        self.assertTrue(lines[index + 1].startswith("Sharing with: "))
        self.assertNotIn("Ann", lines[index + 1])
        self.assertNotIn("@", text)

    def test_no_bed(self):
        self.ok("POST", self.url + "/signup", {"bed": False}, who=self.cat)
        self.assertIn("Room: no bed needed", self.note(self.cat).split("\n"))

    def test_only_those_going(self):
        self.refused(403, "GET", self.url + "/note", who=self.eve())
        self.refused(404, "GET", "/trips/99/note")

    def eve(self):
        return self.members("Eve Moss")[0]

    def test_waiting_cannot_read(self):
        small = self.trip(places=1)
        self.join(small, self.ann)
        self.join(small, self.bob)
        self.refused(403, "GET", f"/trips/{small}/note", who=self.bob)

    def test_sent_once_at_the_hour_where_the_member_is(self):
        self.ok("PATCH", "/me", {"timezone": "Asia/Bishkek"}, who=self.bob)  # 09:00 is 03:00Z there
        self.set_time("2027-04-28T02:59:00Z")
        self.ok("GET", self.url)
        self.assertEqual(self.mails("joining_note"), [])
        self.set_time("2027-04-28T03:00:00Z")
        self.ok("GET", self.url)
        self.assertEqual(self.mailed("joining_note"), ["bob"])
        self.set_time(DUE)
        self.ok("GET", self.url)
        self.assertEqual(sorted(self.mailed("joining_note")), ["ann", "bob", "cat", "dan"])
        mail = [m for m in self.mails("joining_note") if m["to"] == "bob@example.org"][0]
        self.assertEqual(mail["subject"], "Joining note for Peak walk")
        self.assertIn("When: Saturday 1 May 2027 at 14:00 (Asia/Bishkek)", mail["body"])
        self.assertEqual(mail["body"].strip(), self.note(self.bob).strip())
        self.ok("PATCH", f"/trips/{self.walk}", {"starts_at": "2027-05-02T08:00:00Z"})
        self.ok("PATCH", "/me", {"timezone": "Asia/Tokyo"}, who=self.ann)
        self.set_time("2027-04-29T12:00:00Z")
        self.ok("GET", self.url)
        self.assertEqual(len(self.mails("joining_note")), 4)

    def test_place_after_the_time_gets_it_at_once(self):
        self.set_time(DUE)
        self.ok("GET", self.url)
        eve = self.eve()
        self.join(self.walk, eve)  # their own action: they have the mail too
        self.assertIn("eve", self.mailed("joining_note"))
        self.ok("POST", self.url + "/signup", {"member_id": self.members("Fay Gray")[0]})
        self.assertIn("fay", self.mailed("joining_note"))

    def test_waiting_moving_up_after_the_time(self):
        small = self.trip(places=1)
        self.join(small, self.ann)
        self.join(small, self.bob)
        self.set_time(DUE)
        self.ok("GET", f"/trips/{small}")
        before = len(self.mails("joining_note"))
        self.leave(small, self.ann)  # bob moves up after the time: told at once
        self.assertEqual(len(self.mails("joining_note")), before + 1)
        self.assertEqual(self.mailed("joining_note")[-1], "bob")
        self.assertEqual(self.mails("joining_note")[-1]["subject"], "Joining note for Peak walk")

    def test_cancelled_or_started_send_none(self):
        self.ok("POST", self.url + "/cancel")
        self.set_time(DUE)
        self.ok("GET", self.url)
        self.assertEqual(self.mails("joining_note"), [])
        self.set_time("2027-05-01T09:00:00Z")
        self.assertEqual(self.mails("joining_note"), [])

    def test_export_keeps_who_has_had_it(self):
        self.set_time(DUE)
        self.ok("GET", self.url)
        data = self.ok("GET", "/export")
        saved = [t for t in data["trips"] if t["id"] == self.walk][0]
        self.assertEqual(sorted(saved["noted"]), sorted([self.ann, self.bob, self.cat, self.dan]))
        path = self.data / "new.json"
        path.write_text(json.dumps(data))
        self.data = self.data / "fresh"
        self.data.mkdir()
        self.set_time(DUE)
        self.open(IMPORT_FILE=str(path), **{})
        self.ok("GET", self.url)
        self.assertEqual(self.mails("joining_note"), [])  # nobody written to twice
        for t in data["trips"]:
            t.pop("noted", None)
        path.write_text(json.dumps(data))
        self.data = self.data / "again"
        self.data.mkdir()
        self.open(IMPORT_FILE=str(path))
        self.assertEqual(self.ok("GET", self.url)["title"], "Peak walk")


class NoSettingTest(ClubTest):
    def test_default_sends_nothing_but_note_still_readable(self):
        ann = self.member("Ann Lee")
        walk = self.trip()
        self.join(walk, ann)
        self.set_time("2027-04-30T12:00:00Z")
        self.ok("GET", f"/trips/{walk}")
        self.assertEqual(self.mails("joining_note"), [])
        self.assertIn("When: ", self.ok("GET", f"/trips/{walk}/note", who=ann)["text"])

    def test_bad_values_stop_startup(self):
        for bad in [0, 15, -1, 2.5, "3", True, []]:
            with self.subTest(bad=bad):
                (self.data / "config.json").write_text(json.dumps({"joining_note_days": bad}))
                with self.assertRaises(StartupProblem):
                    self.open()
        for good in [1, 14, None]:
            (self.data / "config.json").write_text(json.dumps({"joining_note_days": good}))
            self.open()


if __name__ == "__main__":
    unittest.main()
