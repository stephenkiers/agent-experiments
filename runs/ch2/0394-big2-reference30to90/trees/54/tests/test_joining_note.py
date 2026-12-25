"""The joining note: one mail with everything in it, some days before the trip."""

import json
import tempfile
import unittest
from pathlib import Path

from club.settings import StartupProblem
from support import ClubTest, START

DUE = "2027-04-28T08:00:00Z"        # 3 days before, 09:00 club time (BST)
JUST_BEFORE = "2027-04-28T07:59:59Z"
LEAVES = "2027-05-01T05:30:00Z"     # 06:30 club time


class NoteTest(ClubTest):
    config = {"joining_note_days": 3}
    places = 4

    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cy, self.dee = self.members("Ann Lee", "Bo Kay", "Cy Poe", "Dee Fox")
        self.walk = self.trip(places=self.places)
        for who in (self.ann, self.bob, self.cy):
            self.join(self.walk, who)

    def note(self, who):
        return self.ok("GET", f"/trips/{self.walk}/note", who=who)["text"]

    def lines(self, who):
        return [l for l in self.note(who).splitlines() if l.split(":")[0] in
                ("When", "Meet", "Leader", "Room", "Sharing with", "Lift", "Meals")]


class WhenSentTest(NoteTest):
    def test_sent_once_at_the_hour(self):
        self.at(JUST_BEFORE)
        self.assertEqual(self.mailed("joining_note"), [])
        self.at(DUE)
        self.assertEqual(self.mailed("joining_note"), ["ann", "bo", "cy"])
        self.assertIn("Peak walk", self.mails("joining_note")[0]["subject"])
        self.at("2027-04-29T10:00:00Z")
        self.assertEqual(len(self.mails("joining_note")), 3)
        self.assertEqual(len(self.mails("reminder")), 3)  # the reminder is as before

    def test_late_joiner_gets_it_at_once_and_waiting_get_none(self):
        self.at(DUE)
        self.join(self.walk, self.dee)
        self.assertEqual(self.mailed("joining_note")[-1], "dee")
        self.leave(self.walk, self.dee)
        self.join(self.walk, self.dee)
        self.assertEqual(self.mailed("joining_note").count("dee"), 1)

    def test_not_twice_when_trip_or_zone_moves(self):
        self.at(DUE)
        self.ok("PATCH", f"/trips/{self.walk}", {"starts_at": "2027-05-03T08:00:00Z"})
        self.ok("PATCH", f"/members/{self.ann}", {"timezone": "Asia/Tokyo"})
        self.at("2027-05-01T00:00:00Z")
        self.assertEqual(len(self.mails("joining_note")), 3)

    def test_member_zone_decides_day_and_hour(self):
        self.ok("PATCH", f"/members/{self.ann}", {"timezone": "Asia/Tokyo"})  # 09:00 on the 28th is 00:00Z
        self.at("2027-04-28T00:00:00Z")
        self.assertEqual(self.mailed("joining_note"), ["ann"])

    def test_cancelled_or_started_sends_none(self):
        self.ok("POST", f"/trips/{self.walk}/cancel")
        self.at(DUE)
        self.assertEqual(self.mails("joining_note"), [])
        self.assertEqual(self.mails("joining_note"), [])
        self.ok("POST", f"/trips/{self.walk}/restore")
        self.assertEqual(len(self.mails("joining_note")), 3)  # back on, and due: now it is sent
        started = self.trip(starts_at="2027-05-10T08:00:00Z", title="Late walk")
        self.join(started, self.ann)
        self.at("2027-05-11T00:00:00Z")  # the clock jumps past the start: nothing falls due
        self.assertEqual([m["subject"] for m in self.mails("joining_note") if "Late" in m["subject"]], [])

    def test_survives_restart_and_export(self):
        self.at(DUE)
        self.open()
        self.at("2027-04-29T00:00:00Z")
        self.assertEqual(len(self.mails("joining_note")), 3)
        export = self.ok("GET", "/export")
        self.assertEqual(sorted(export["trips"][0]["joining_noted"]), [self.ann, self.bob, self.cy])


class OffTest(ClubTest):
    def test_default_sends_nothing_but_note_is_readable(self):
        ann = self.member("Ann Lee")
        walk = self.trip()
        self.join(walk, ann)
        self.at("2027-04-30T00:00:00Z")
        self.assertEqual(self.mails("joining_note"), [])
        self.assertIn("When: ", self.ok("GET", f"/trips/{walk}/note", who=ann)["text"])


class ContentTest(NoteTest):
    def test_bare_trip(self):
        self.assertEqual(self.lines(self.ann), [
            "When: Saturday 1 May 2027 at 09:00", "Meet: to be told", "Leader: none",
            "Room: not known yet", "Meals: none"])

    def test_full_note(self):
        self.ok("PATCH", f"/trips/{self.walk}", {"meeting_point": "the station"})
        self.ok("PUT", f"/trips/{self.walk}/leader", {"member_id": self.bob})
        self.ok("PUT", f"/trips/{self.walk}/rooms", {"rooms": [{"name": "Oak", "beds": 2}, {"name": "Elm", "beds": 2}]})
        self.ok("POST", f"/trips/{self.walk}/cars", {"seats": 2, "from": "the station", "leaves_at": LEAVES}, who=self.bob)
        car = self.ok("GET", f"/trips/{self.walk}/cars")["cars"][0]["id"]
        self.ok("POST", f"/trips/{self.walk}/cars/{car}/ride", {}, who=self.cy)
        for name, date in (("Lunch", "2027-05-02"), ("Dinner", "2027-05-01")):
            self.ok("POST", f"/trips/{self.walk}/meals", {"name": name, "kind": "dinner", "date": date,
                    "ingredients": [{"item": "x", "per_person": 1, "unit": "g", "allergens": []}]})
        meals = self.ok("GET", f"/trips/{self.walk}/meals")["meals"]
        lunch = next(m for m in meals if m["name"] == "Lunch")["id"]
        self.ok("POST", f"/trips/{self.walk}/meals/{lunch}/attendance", {"eating": False}, who=self.cy)
        room = {m: r["name"] for r in self.ok("GET", f"/trips/{self.walk}/cabins")["rooms"]
                for m in [o["member_id"] for o in r["occupants"]]}
        ann = self.lines(self.ann)
        self.assertEqual(ann[:3], ["When: Saturday 1 May 2027 at 09:00", "Meet: the station", "Leader: Bo K."])
        self.assertEqual(ann[3], f"Room: {room[self.ann]}")
        self.assertEqual(ann[-1], "Meals: Dinner, Lunch")
        self.assertEqual(self.lines(self.bob)[-2], "Lift: you are driving")
        cy = self.lines(self.cy)
        self.assertEqual(cy[-2], "Lift: Bo K. from the station at Saturday 1 May 2027 at 06:30")
        self.assertEqual(cy[-1], "Meals: Dinner")
        # sharing line: names others in the same room, short for non-organisers, only when there are some
        mates = [m for m in room if room[m] == room[self.ann] and m != self.ann]
        sharing = [l for l in ann if l.startswith("Sharing with: ")]
        self.assertEqual(len(sharing), 1 if mates else 0)
        if sharing:
            self.assertEqual(ann.index(sharing[0]), 4)

    def test_sharing_line_follows_room_line(self):
        self.ok("PUT", f"/trips/{self.walk}/rooms", {"rooms": [{"name": "Oak", "beds": 3}]})
        bob = self.lines(self.bob)
        self.assertEqual(bob[3], "Room: Oak")
        self.assertEqual(bob[4], "Sharing with: Ann L., Cy P.")

    def test_no_bed_and_held_rooms(self):
        self.ok("PUT", f"/trips/{self.walk}/rooms", {"rooms": [{"name": "Oak", "beds": 3}]})
        trip = self.office.record.trips[self.walk]
        trip.going[1].bed = False
        self.assertEqual(self.lines(self.bob)[3], "Room: no bed needed")
        self.assertFalse(any(l.startswith("Sharing") for l in self.lines(self.bob)))
        trip.rooms_held = True
        self.assertEqual(self.lines(self.cy)[3], "Room: not known yet")
        self.assertEqual(len([l for l in self.lines(self.cy) if l.startswith("Sharing")]), 0)

    def test_mailed_body_matches_note(self):
        self.at(DUE)
        mail = self.mails("joining_note")[0]
        self.assertEqual(mail["body"], self.note(self.ann))


class AccessTest(NoteTest):
    places = 3

    def test_who_may_read_it(self):
        self.join(self.walk, self.dee)  # a fourth place is free, so make dee wait on a full trip
        self.assertEqual(self.ok("GET", f"/trips/{self.walk}/note", who=self.cy)["text"].count("When: "), 1)
        for who in (self.dee, 1):  # waiting; an organiser not going
            self.assertTrue(self.refused(403, "GET", f"/trips/{self.walk}/note", who=who))
        self.refused(404, "GET", "/trips/99/note", who=self.ann)


class SettingTest(unittest.TestCase):
    def test_bad_values_stop_the_server(self):
        from club.startup import open_club
        from support import HOME
        for bad in (0, 15, -1, 2.5, "3", True, [3]):
            with tempfile.TemporaryDirectory() as folder:
                (Path(folder) / "config.json").write_text(json.dumps({"joining_note_days": bad}))
                with self.assertRaises(StartupProblem) as caught:
                    open_club({"DATA_DIR": folder}, HOME)
                self.assertNotIn("\n", str(caught.exception))
        for good in (1, 14, None):
            with tempfile.TemporaryDirectory() as folder:
                (Path(folder) / "config.json").write_text(json.dumps({"joining_note_days": good}))
                open_club({"DATA_DIR": folder}, HOME)


class OldExportTest(ClubTest):
    def test_export_without_the_marks_loads(self):
        ann = self.member("Ann Lee")
        self.join(self.trip(), ann)
        export = self.ok("GET", "/export")
        for trip in export["trips"]:
            del trip["joining_noted"]
        source = self.data / "old.json"
        source.write_text(json.dumps(export))
        other = self.data / "new"
        self.open(DATA_DIR=str(other), IMPORT_FILE=str(source))
        self.assertEqual(self.office.record.trips[1].joining_noted, [])


if __name__ == "__main__":
    unittest.main()
