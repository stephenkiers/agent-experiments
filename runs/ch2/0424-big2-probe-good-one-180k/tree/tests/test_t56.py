import json

from support import ClubTest


class Duties(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bo, self.cy, self.eve = self.members("Ann Lee", "Bo King", "Cy Dee", "Eve Moss")
        self.walk = self.trip(places=10)
        self.url = f"/trips/{self.walk}/duties"
        for m in (self.ann, self.bo, self.cy):
            self.join(self.walk, m)
        self.ok("PATCH", f"/trips/{self.walk}", {"duties": [{"name": "Washing up", "people": 2},
                                                           {"name": "Cooking", "people": 1}]})

    def take(self, who, name="Washing up", **more):
        return self.call("POST", self.url, {"name": name, **more}, who=who)

    def view(self, who=1):
        return self.ok("GET", self.url, who=who)["duties"]

    def test_set_and_validation(self):
        self.assertEqual(self.view(), [{"name": "Washing up", "people": 2, "free": 2, "done_by": []},
                                       {"name": "Cooking", "people": 1, "free": 1, "done_by": []}])
        bad = [None, "x", {}, [1], [{"name": "A"}], [{"people": 1}], [{"name": "", "people": 1}],
               [{"name": "  ", "people": 1}], [{"name": "x" * 61, "people": 1}], [{"name": "a\nb", "people": 1}],
               [{"name": 5, "people": 1}], [{"name": "A", "people": 0}], [{"name": "A", "people": 1.5}],
               [{"name": "A", "people": "2"}], [{"name": "A", "people": True}],
               [{"name": "Wash", "people": 1}, {"name": " wash ", "people": 2}]]
        for value in bad:
            self.refused(400, "PATCH", f"/trips/{self.walk}", {"duties": value, "title": "X"})
            self.refused(400, "POST", "/trips", {"title": "T", "starts_at": "2027-07-01T08:00:00Z", "places": 3,
                                                 "duties": value})
        self.assertEqual(len(self.view()), 2)
        self.ok("PATCH", f"/trips/{self.walk}", {"duties": []})
        self.assertEqual(self.view(), [])
        made = self.ok("POST", "/trips", {"title": "T", "starts_at": "2027-07-01T08:00:00Z", "places": 3,
                                          "duties": [{"name": "x" * 60, "people": 3}]})["id"]
        self.assertEqual(len(self.ok("GET", f"/trips/{made}/duties")["duties"]), 1)

    def test_put_down_and_take_off(self):
        self.assertEqual(self.take(self.ann)[0], 200)
        self.assertEqual(self.take(self.ann, "WASHING UP")[0], 200)           # twice: nothing changes
        self.assertEqual(self.take(self.bo, " washing up ")[0], 200)
        self.assertEqual(self.take(self.ann, "cooking")[0], 200)              # several duties
        v = self.view(self.ann)
        self.assertEqual(v[0]["done_by"], [{"member_id": self.ann, "name": "Ann Lee", "kept_until": None},
                                          {"member_id": self.bo, "name": "Bo K.", "kept_until": None}])
        self.assertEqual((v[0]["free"], v[1]["free"]), (0, 0))
        self.assertEqual(self.view(1)[0]["done_by"][1]["name"], "Bo King")
        self.take(self.ann, take=False)
        self.assertEqual(self.take(self.ann, take=False)[0], 200)             # not on it: nothing changes
        self.assertEqual([p["member_id"] for p in self.view()[0]["done_by"]], [self.bo])
        self.assertEqual(self.take(self.cy)[0], 200)
        self.assertEqual([p["member_id"] for p in self.view()[0]["done_by"]], [self.bo, self.cy])

    def test_refusals(self):
        self.refused(409, "POST", self.url, {"name": "Washing up"}, who=self.eve)       # not going
        self.take(self.ann)
        self.take(self.bo)
        message = self.refused(409, "POST", self.url, {"name": "Washing up"}, who=self.cy)
        self.assertTrue(message)
        for bad in ("yes", 1, None, []):
            self.refused(400, "POST", self.url, {"name": "Washing up", "take": bad}, who=self.cy)
        self.refused(400, "POST", self.url, {}, who=self.cy)
        self.refused(404, "POST", self.url, {"name": "Singing"}, who=self.cy)
        self.refused(404, "POST", "/trips/99/duties", {"name": "x"}, who=self.cy)
        self.refused(404, "GET", "/trips/99/duties")
        self.refused(403, "GET", self.url, who=self.eve)
        self.refused(403, "POST", self.url, {"name": "Cooking", "member_id": self.bo}, who=self.cy)
        self.ok("POST", f"/trips/{self.walk}/cancel", {})
        self.refused(409, "POST", self.url, {"name": "Cooking"}, who=self.cy)

    def test_started(self):
        self.at("2027-05-01T09:00:00Z")
        self.refused(409, "POST", self.url, {"name": "Cooking"}, who=self.cy)

    def test_organiser_for_someone_else_mails_and_logs(self):
        before = len(self.ok("GET", "/log")["log"])
        self.ok("POST", self.url, {"name": "cooking", "member_id": self.cy})
        self.ok("POST", self.url, {"name": "cooking", "member_id": self.cy})        # nothing changed
        mails = self.mails("duty")
        self.assertEqual(self.mailed("duty"), ["cy"])
        self.assertIn("put you down for", mails[0]["body"])
        self.assertIn("Cooking", mails[0]["body"])
        self.assertIn("Peak walk", mails[0]["body"])
        self.ok("POST", self.url, {"name": "cooking", "member_id": self.cy, "take": False})
        self.assertIn("taken you off", self.mails("duty")[1]["body"])
        self.refused(404, "POST", self.url, {"name": "cooking", "member_id": 99})
        self.assertEqual(len(self.ok("GET", "/log")["log"]) - before, 2)
        self.take(self.ann)                                  # members for themselves: a copy since Change 87, and logged
        self.assertEqual(len(self.mails("duty")), 3)
        self.assertEqual(len(self.ok("GET", "/log")["log"]) - before, 3)

    def test_patch_takes_off_latest_and_left_out(self):
        for who in (self.ann, self.bo, self.cy):
            self.take(who)
        self.take(self.ann, "cooking")
        self.ok("PATCH", f"/trips/{self.walk}", {"duties": [{"name": "washing up", "people": 1}]})
        self.assertEqual(self.mailed("duty")[-2:], ["bo", "ann"])
        self.assertEqual(self.view(), [{"name": "washing up", "people": 1, "free": 0,
                                        "done_by": [{"member_id": self.ann, "name": "Ann Lee",
                                                     "kept_until": None}]}])
        self.assertTrue(all("taken you off" in m["body"] for m in self.mails("duty")[-2:]))

    def test_patch_keeps_people_when_unchanged_or_more(self):
        self.take(self.ann)
        self.ok("PATCH", f"/trips/{self.walk}", {"duties": [{"name": "Cooking", "people": 3},
                                                           {"name": "Washing up", "people": 5}]})
        self.assertEqual([d["name"] for d in self.view()], ["Cooking", "Washing up"])
        self.assertEqual(len(self.view()[1]["done_by"]), 1)
        self.assertEqual(len(self.mails("duty")), 1)        # only her own copy from taking it

    def test_those_who_stop_going_are_freed(self):
        self.take(self.ann)
        self.take(self.bo)
        self.leave(self.walk, self.ann)
        self.ok("POST", f"/trips/{self.walk}/kept/release", {"member_id": self.ann})
        self.assertEqual([p["member_id"] for p in self.view()[0]["done_by"]], [self.bo])
        self.assertEqual(len(self.mails("duty")), 2)        # their own copies; nobody was taken off
        self.assertFalse(any("taken you off" in m["body"] for m in self.mails("duty")))

    def test_sheet_and_note(self):
        self.take(self.ann)
        self.take(self.bo)
        self.take(self.ann, "cooking")
        self.ok("PATCH", f"/trips/{self.walk}", {"kit": [{"name": "Map", "count": 1}]})
        text = self.ok("GET", f"/trips/{self.walk}/sheet")["text"]
        lines = text.split("\n")
        self.assertEqual(lines[-2:], ["Washing up: Ann Lee, Bo King", "Cooking: Ann Lee"])
        self.assertTrue(lines[-3].startswith("Kit:"))
        self.ok("POST", self.url, {"name": "cooking", "take": False, "member_id": self.ann})
        self.assertEqual(self.ok("GET", f"/trips/{self.walk}/sheet")["text"].split("\n")[-1], "Cooking: nobody")
        (self.data / "config.json").write_text(json.dumps({"joining_note_days": 7}))
        self.open()
        note = self.ok("GET", f"/trips/{self.walk}/note", who=self.ann)["text"]
        self.assertEqual(note.split("\n")[-1], "Duties: Washing up")
        self.take(self.ann, "cooking")
        note = self.ok("GET", f"/trips/{self.walk}/note", who=self.ann)["text"]
        self.assertEqual(note.split("\n")[-1], "Duties: Washing up, Cooking")
        self.assertNotIn("Duties", self.ok("GET", f"/trips/{self.walk}/note", who=self.cy)["text"])

    def test_copy_series_export(self):
        self.take(self.ann)
        copy = self.ok("POST", f"/trips/{self.walk}/copy", {"starts_at": "2027-09-01T08:00:00Z", "with": ["arrangements"]})["id"]
        self.assertEqual(self.ok("GET", f"/trips/{copy}/duties")["duties"] if False else
                         self.ok("GET", f"/trips/{copy}/duties", who=1)["duties"],
                         [{"name": "Washing up", "people": 2, "free": 2, "done_by": []},
                          {"name": "Cooking", "people": 1, "free": 1, "done_by": []}])
        ids = self.ok("POST", "/trips", {"title": "T", "starts_at": "2027-07-01T08:00:00Z", "places": 3,
                                         "duties": [{"name": "Tea", "people": 1}],
                                         "repeat": {"every_days": 7, "times": 2}})["ids"]
        self.assertEqual([len(self.ok("GET", f"/trips/{i}/duties")["duties"]) for i in ids], [1, 1])
        export = self.ok("GET", "/export")
        mine = [t for t in export["trips"] if t["id"] == self.walk][0]
        self.assertEqual(mine["duties"][0]["done_by"], [self.ann])
        for t in export["trips"]:
            del t["duties"]
        (self.data / "state.json").unlink()
        (self.data / "old.json").write_text(json.dumps(export))
        self.open(IMPORT_FILE=str(self.data / "old.json"))
        self.assertEqual(self.view(), [])
