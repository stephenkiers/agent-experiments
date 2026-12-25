"""Who washes up: duties on a trip."""

import json
import unittest

from support import AFTER, NOW, START, ClubTest


class DutiesTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bo, self.cat, self.out = self.members("Ann Lee", "Bo King", "Cat Fox", "Out Side")
        self.walk = self.trip()
        self.url = f"/trips/{self.walk}/duties"
        for one in (self.ann, self.bo, self.cat):
            self.join(self.walk, one)
        self.ok("PATCH", f"/trips/{self.walk}", {"duties": [{"name": "Washing up", "people": 2},
                                                           {"name": "Fire", "people": 1}]})

    def take(self, who, name, **more):
        return self.ok("POST", self.url, {"name": name, **more}, who=who)

    def names(self, duty, who=1):
        got = self.ok("GET", self.url, who=who)["duties"]
        return [one["name"] for one in next(d for d in got if d["name"] == duty)["done_by"]]

    def test_set_and_show(self):
        got = self.ok("GET", self.url)
        self.assertEqual(got, {"duties": [{"name": "Washing up", "people": 2, "free": 2, "done_by": []},
                                          {"name": "Fire", "people": 1, "free": 1, "done_by": []}]})

    def test_bad_lists(self):
        for value in ("x", None, [1], [{"name": "A"}], [{"people": 1}], [{"name": "", "people": 1}],
                      [{"name": "  ", "people": 1}], [{"name": "x" * 61, "people": 1}],
                      [{"name": "a\nb", "people": 1}], [{"name": "A", "people": 0}],
                      [{"name": "A", "people": 1.5}], [{"name": "A", "people": True}],
                      [{"name": "A", "people": 1}, {"name": " a ", "people": 2}], [{"name": 3, "people": 1}]):
            self.refused(400, "PATCH", f"/trips/{self.walk}", {"duties": value})
            self.refused(400, "POST", "/trips", {"title": "T", "starts_at": START, "places": 3, "duties": value})
        self.ok("PATCH", f"/trips/{self.walk}", {"duties": [{"name": "x" * 60, "people": 1}]})

    def test_create_with_duties(self):
        walk = self.ok("POST", "/trips", {"title": "T", "starts_at": START, "places": 3,
                                          "duties": [{"name": " Cook ", "people": 2}]})["id"]
        self.assertEqual(self.ok("GET", f"/trips/{walk}/duties")["duties"][0]["name"], "Cook")

    def test_take_and_leave(self):
        self.take(self.bo, "washing up")
        self.take(self.ann, " WASHING UP ")
        self.take(self.ann, "washing up")   # twice: nothing
        self.take(self.ann, "fire")
        self.assertEqual(self.names("Washing up"), ["Bo King", "Ann Lee"])
        self.assertEqual(self.ok("GET", self.url)["duties"][0]["free"], 0)
        self.take(self.ann, "washing up", take=False)
        self.take(self.ann, "washing up", take=False)   # not on it: nothing
        self.assertEqual(self.names("Washing up"), ["Bo King"])

    def test_names_short_for_members(self):
        self.take(self.bo, "fire")
        self.assertEqual(self.names("Fire", who=self.ann), ["Bo K."])

    def test_refusals(self):
        self.take(self.bo, "washing up")
        self.take(self.ann, "washing up")
        self.refused(409, "POST", self.url, {"name": "washing up"}, who=self.cat)
        self.refused(409, "POST", self.url, {"name": "fire"}, who=self.out)
        self.refused(400, "POST", self.url, {"name": "fire", "take": "yes"}, who=self.cat)
        self.refused(400, "POST", self.url, {"take": True}, who=self.cat)
        self.refused(404, "POST", self.url, {"name": "sing"}, who=self.cat)
        self.refused(404, "POST", "/trips/99/duties", {"name": "fire"}, who=self.cat)
        self.refused(403, "POST", self.url, {"name": "fire", "member_id": self.bo}, who=self.cat)
        self.refused(403, "GET", self.url, who=self.out)
        self.refused(404, "GET", "/trips/99/duties")

    def test_cancelled_and_started(self):
        self.set_time(AFTER)
        self.refused(409, "POST", self.url, {"name": "fire"}, who=self.cat)
        self.set_time(NOW)
        self.ok("POST", f"/trips/{self.walk}/cancel", {})
        self.refused(409, "POST", self.url, {"name": "fire"}, who=self.cat)

    def test_organiser_for_someone(self):
        self.take(1, "fire", member_id=self.cat)
        self.assertEqual(self.names("Fire"), ["Cat Fox"])
        self.assertEqual(self.mailed("duty"), ["cat"])
        self.assertIn("put you down for", self.mails("duty")[0]["body"])
        self.assertIn("Fire", self.mails("duty")[0]["body"])
        self.take(1, "fire", member_id=self.cat)   # again: no more mail, no log
        self.take(1, "fire", member_id=self.cat, take=False)
        self.assertIn("taken you off", self.mails("duty")[1]["body"])
        self.assertEqual(len(self.mails("duty")), 2)
        actions = [e["action"] for e in self.ok("GET", "/log")["log"]]
        self.assertEqual(actions.count("put a member down for a duty"), 1)
        self.assertEqual(actions.count("took a member off a duty"), 1)
        self.refused(409, "POST", self.url, {"name": "fire", "member_id": self.out})
        self.take(1, "fire", member_id=self.cat)
        self.refused(409, "POST", self.url, {"name": "fire", "member_id": self.bo})

    def test_member_for_self_mailed_and_logged(self):
        before = len(self.ok("GET", "/log")["log"])
        self.take(self.bo, "fire", member_id=self.bo)
        self.assertEqual(self.mailed("duty"), ["bo"])
        self.assertEqual(len(self.ok("GET", "/log")["log"]), before + 1)

    def test_patch_fewer_and_dropped(self):
        for one in (self.ann, self.bo):
            self.take(one, "washing up")
        self.take(self.cat, "fire")
        self.ok("PATCH", f"/trips/{self.walk}", {"duties": [{"name": "WASHING UP", "people": 1}]})
        self.assertEqual(self.names("WASHING UP"), ["Ann Lee"])
        self.assertEqual(sorted(self.mailed("duty")[-2:]), ["bo", "cat"])
        self.assertTrue(all("taken you off" in m["body"] for m in self.mails("duty")[-2:]))

    def test_leaving_the_trip_frees_duties(self):
        self.take(self.bo, "fire")
        self.leave(self.walk, self.bo)
        self.at("2027-04-03T00:00:00Z")   # kept for a day first
        self.assertEqual(self.names("Fire"), [])
        self.join(self.walk, self.bo)
        self.assertEqual(self.names("Fire"), [])

    def test_sheet_and_note(self):
        self.take(self.ann, "washing up")
        self.take(self.bo, "washing up")
        self.take(self.ann, "fire")
        text = self.ok("GET", f"/trips/{self.walk}/sheet")["text"]
        self.assertTrue(text.endswith("Washing up: Ann Lee, Bo King\nFire: Ann Lee"), text)
        self.take(self.ann, "fire", take=False)
        self.assertTrue(self.ok("GET", f"/trips/{self.walk}/sheet")["text"].endswith("Fire: nobody"))
        note = self.ok("GET", f"/trips/{self.walk}/note", who=self.ann)["text"]
        self.assertTrue(note.endswith("\nDuties: Washing up"), note)
        self.assertNotIn("Duties", self.ok("GET", f"/trips/{self.walk}/note", who=self.cat)["text"])

    def test_copy_keeps_duties_not_people(self):
        self.take(self.ann, "fire")
        new = self.ok("POST", f"/trips/{self.walk}/copy", {"starts_at": "2027-06-01T08:00:00Z", "with": ["arrangements"]})["id"]
        self.assertEqual(self.ok("GET", f"/trips/{new}/duties")["duties"][1],
                         {"name": "Fire", "people": 1, "free": 1, "done_by": []})

    def test_export_and_old_export(self):
        self.take(self.ann, "fire")
        data = self.ok("GET", "/export")
        self.assertEqual(data["trips"][0]["duties"][1]["done_by"], [self.ann])
        for one in data["trips"]:
            one.pop("duties")
        path = self.data / "old.json"
        path.write_text(json.dumps(data))
        self.data = self.data / "fresh"
        self.data.mkdir()
        self.set_time(NOW)
        self.open(IMPORT_FILE=str(path))
        self.assertEqual(self.ok("GET", self.url)["duties"], [])


if __name__ == "__main__":
    unittest.main()
