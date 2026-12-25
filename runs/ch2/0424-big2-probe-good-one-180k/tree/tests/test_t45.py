import json

from club.settings import StartupProblem
from support import ClubTest

DAY = "2027-04-28T07:59:00Z"      # one minute before 09:00 London, three days before the trip
HOUR = "2027-04-28T08:00:00Z"


class JoiningNote(ClubTest):
    config = {"joining_note_days": 3}

    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cy, self.dan = self.members("Ann Lee", "Bob Ray", "Cy Dee", "Dan Fox")
        self.walk = self.trip(places=3)
        self.url = f"/trips/{self.walk}"
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.join(self.walk, self.cy)
        self.join(self.walk, self.dan)      # waiting

    def note(self, who):
        return self.ok("GET", f"{self.url}/note", who=who)["text"]

    def test_timing_and_once(self):
        self.at(DAY)
        self.assertEqual(self.mails("joining_note"), [])
        self.at(HOUR)
        self.assertEqual(sorted(self.mailed("joining_note")), ["ann", "bob", "cy"])
        self.at("2027-04-29T12:00:00Z")
        self.ok("PATCH", self.url, {"starts_at": "2027-05-05T08:00:00Z"})
        self.ok("PATCH", "/me", {"timezone": "Asia/Bishkek"}, who=self.ann)
        self.at("2027-05-02T12:00:00Z")
        self.assertEqual(len(self.mails("joining_note")), 3)

    def test_member_zone_sets_the_hour(self):
        self.ok("PATCH", "/me", {"timezone": "Asia/Bishkek"}, who=self.ann)   # UTC+6: 09:00 is 03:00Z
        self.at("2027-04-28T03:00:00Z")
        self.assertEqual(self.mailed("joining_note"), ["ann"])

    def test_late_arrival_gets_it_at_once(self):
        self.at("2027-04-30T12:00:00Z")
        self.assertEqual(len(self.mails("joining_note")), 3)
        other = self.trip(places=5, title="Other")
        self.at("2027-04-30T13:00:00Z")
        self.join(other, self.dan)
        self.assertEqual(self.mailed("joining_note")[-1], "dan")
        self.assertEqual(len(self.mails("joining_note")), 4)
        self.at("2027-04-30T14:00:00Z")
        self.assertEqual(len(self.mails("joining_note")), 4)

    def test_none_when_cancelled_or_started(self):
        self.ok("POST", f"{self.url}/cancel", {})
        other = self.trip(places=3, title="Later")
        self.join(other, self.ann)
        self.at("2027-04-27T12:00:00Z")
        self.assertEqual(self.mails("joining_note"), [])
        self.at("2027-05-30T12:00:00Z")
        self.assertEqual(self.mails("joining_note"), [])

    def test_off_by_default(self):
        (self.data / "config.json").write_text("{}")
        self.open()
        self.at("2027-04-30T12:00:00Z")
        self.assertEqual(self.mails("joining_note"), [])
        self.assertIn("When:", self.note(self.ann))

    def test_bad_settings(self):
        for bad in (0, 15, 1.5, "3", True, [], -1):
            (self.data / "config.json").write_text(json.dumps({"joining_note_days": bad}))
            with self.assertRaises(StartupProblem) as caught:
                self.open()
            self.assertNotIn("\n", str(caught.exception))
        for good in (1, 14, None):
            (self.data / "config.json").write_text(json.dumps({"joining_note_days": good}))
            self.open()

    def test_body_lines(self):
        self.ok("PATCH", self.url, {"meeting_point": "Church car park"})
        self.ok("PUT", f"{self.url}/leader", {"member_id": self.bob})
        self.ok("PUT", f"{self.url}/rooms", {"rooms": [{"name": "Oak", "beds": 2}, {"name": "Elm", "beds": 1}]})
        self.ok("POST", f"{self.url}/meals", {"name": "Stew", "kind": "dinner", "date": "2027-05-01",
                                              "ingredients": [{"item": "beef", "per_person": 100, "unit": "g"}]})
        self.ok("POST", f"{self.url}/meals", {"name": "Eggs", "kind": "breakfast", "date": "2027-05-02",
                                              "ingredients": [{"item": "egg", "per_person": 2, "unit": "each"}]})
        meals = [m["id"] for m in self.ok("GET", f"{self.url}/meals")["meals"]]
        self.ok("POST", f"{self.url}/meals/{meals[1]}/attendance", {"eating": False}, who=self.cy)
        car = self.ok("POST", f"{self.url}/cars", {"seats": 2, "from": "Station", "leaves_at": "2027-05-01T06:00:00Z"},
                      who=self.ann)["id"]
        self.ok("POST", f"{self.url}/cars/{car}/ride", {}, who=self.bob)
        text = self.note(self.bob)
        lines = text.split("\n")
        self.assertEqual(lines[0], "When: Saturday 1 May 2027 at 09:00")
        self.assertEqual(lines[1], "Meet: Church car park")
        self.assertEqual(lines[2], "Leader: Bob Ray")
        self.assertTrue(lines[3].startswith("Room: "))
        self.assertEqual(lines[-2], "Lift: Ann L. from Station at Saturday 1 May 2027 at 07:00")
        self.assertEqual(lines[-1], "Meals: Stew, Eggs")
        self.assertEqual(self.note(self.ann).split("\n")[-2], "Lift: you are driving")
        self.assertEqual(self.note(self.cy).split("\n")[-1], "Meals: Stew")
        self.assertEqual(self.note(self.ann).split("\n")[2], "Leader: Bob R.")
        self.assertNotIn("@", text)

    def test_unknowns(self):
        lines = self.note(self.ann).split("\n")
        self.assertEqual(lines, ["When: Saturday 1 May 2027 at 09:00", "Meet: to be told", "Leader: none",
                                 "Room: not known yet", "Meals: none"])

    def test_sharing_and_no_bed(self):
        self.ok("PUT", f"{self.url}/rooms", {"rooms": [{"name": "Oak", "beds": 2}, {"name": "Elm", "beds": 1}]})
        text = self.note(self.ann)
        self.assertIn("Room: Oak", text)
        self.assertIn("Sharing with: Bob R.", text)
        self.assertIn("Sharing with: Ann L.", self.note(self.bob))
        self.assertNotIn("Sharing", self.note(self.cy))
        other = self.trip(places=2, title="Other")
        self.ok("POST", f"/trips/{other}/signup", {"bed": False}, who=self.cy)
        self.assertIn("Room: no bed needed", self.ok("GET", f"/trips/{other}/note", who=self.cy)["text"])

    def test_note_access(self):
        self.refused(403, "GET", f"{self.url}/note", who=self.dan)
        self.refused(403, "GET", f"{self.url}/note", who=1)
        self.refused(404, "GET", "/trips/99/note", who=self.ann)

    def test_mail_body_is_the_note(self):
        self.at(HOUR)
        mail = [m for m in self.mails("joining_note") if m["to"].startswith("ann")][0]
        self.assertIn(self.note(self.ann), mail["body"])

    def test_export(self):
        self.at(HOUR)
        export = self.ok("GET", "/export")
        self.assertEqual(sorted(export["trips"][0]["note_sent"]), [self.ann, self.bob, self.cy])
        (self.data / "state.json").unlink()
        (self.data / "again.json").write_text(json.dumps(export))
        self.open(IMPORT_FILE=str(self.data / "again.json"))
        self.at("2027-04-29T12:00:00Z")
        self.assertEqual(len(self.mails("joining_note")), 3)
        del export["trips"][0]["note_sent"]
        (self.data / "state.json").unlink()
        (self.data / "old.json").write_text(json.dumps(export))
        self.open(IMPORT_FILE=str(self.data / "old.json"))
        self.assertEqual(len(self.ok("GET", "/trips")["trips"]), 1)     # loads; with no record, notes are due again
