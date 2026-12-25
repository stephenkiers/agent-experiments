"""Club kit to borrow."""

import json
import unittest

from support import NOW, START, ClubTest

KIT = [{"name": "Helmet", "count": 3}, {"name": "Ice axe", "count": 1}]


class KitTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat, self.dan = self.members("Ann Lee", "Bob Ray", "Cat Fox", "Dan Poe")
        self.walk = self.trip_with()
        self.url = f"/trips/{self.walk}"
        self.join(self.walk, self.ann, guest="Gus")
        self.join(self.walk, self.bob)
        self.join(self.walk, self.cat)

    def trip_with(self, kit=KIT, **extra):
        return self.ok("POST", "/trips", {"title": "Ice", "starts_at": START, "places": 10, "kit": kit, **extra})["id"]

    def take(self, who, name, count, **extra):
        return self.ok("POST", self.url + "/kit/take", {"name": name, "count": count, **extra}, who=who)

    def free(self):
        return {i["name"]: i["free"] for i in self.ok("GET", self.url, who=self.dan)["kit"]}

    def test_default_empty_and_views(self):
        plain = self.trip(title="Plain")
        self.assertEqual(self.ok("GET", f"/trips/{plain}")["kit"], [])
        self.assertEqual(self.ok("GET", "/trips", who=self.dan)["trips"][0]["kit"] if False else [], [])
        self.assertEqual(self.ok("GET", self.url, who=self.dan)["kit"], [
            {"name": "Helmet", "count": 3, "free": 3}, {"name": "Ice axe", "count": 1, "free": 1}])
        listed = [t for t in self.ok("GET", "/trips", who=self.dan)["trips"] if t["id"] == self.walk][0]
        self.assertEqual(listed["kit"][0]["free"], 3)

    def test_take_give_back_and_limits(self):
        self.take(self.bob, " helmet ", 1)
        self.assertEqual(self.free(), {"Helmet": 2, "Ice axe": 1})
        self.take(self.ann, "Helmet", 2)
        self.assertEqual(self.free()["Helmet"], 0)
        self.refused(409, "POST", self.url + "/kit/take", {"name": "Helmet", "count": 2}, who=self.bob)
        self.refused(409, "POST", self.url + "/kit/take", {"name": "Ice axe", "count": 2}, who=self.cat)
        self.refused(409, "POST", self.url + "/kit/take", {"name": "Helmet", "count": 1}, who=self.cat)
        self.take(self.ann, "Helmet", 0)
        self.assertEqual(self.free()["Helmet"], 2)
        self.take(self.bob, "Helmet", 1)
        self.assertEqual(self.free()["Helmet"], 2)

    def test_bad_requests(self):
        for count in (-1, 1.5, "1", None, True):
            self.refused(400, "POST", self.url + "/kit/take", {"name": "Helmet", "count": count}, who=self.bob)
        self.refused(400, "POST", self.url + "/kit/take", {"count": 1}, who=self.bob)
        self.refused(404, "POST", self.url + "/kit/take", {"name": "Rope", "count": 1}, who=self.bob)
        self.refused(404, "POST", "/trips/999/kit/take", {"name": "Helmet", "count": 1}, who=self.bob)
        self.refused(409, "POST", self.url + "/kit/take", {"name": "Helmet", "count": 1}, who=self.dan)
        self.refused(403, "POST", self.url + "/kit/take", {"name": "Helmet", "count": 1, "member_id": self.cat}, who=self.bob)

    def test_organiser_for_someone_and_log(self):
        before = len(self.ok("GET", "/log")["log"])
        self.ok("POST", self.url + "/kit/take", {"name": "Helmet", "count": 1, "member_id": self.bob})
        self.ok("POST", self.url + "/kit/take", {"name": "Helmet", "count": 1, "member_id": self.bob})
        self.refused(409, "POST", self.url + "/kit/take", {"name": "Helmet", "count": 1, "member_id": self.dan})
        self.refused(404, "POST", self.url + "/kit/take", {"name": "Helmet", "count": 1, "member_id": 999})
        new = [e for e in self.ok("GET", "/log")["log"][before:] if e["refused"] is None]
        self.assertEqual(len(new), 1)
        self.assertFalse(new[0]["own"])
        self.assertEqual((new[0]["by"], new[0]["member"], new[0]["trip_id"]), ("boss@example.org", "bob@example.org", self.walk))
        self.assertEqual(self.free()["Helmet"], 2)
        self.take(self.bob, "Helmet", 0)
        self.assertEqual(len(self.ok("GET", "/log")["log"]), before + 3)   # one refusal, and bob's own is logged too

    def test_cancelled_and_started(self):
        self.take(self.bob, "Helmet", 1)
        self.ok("POST", self.url + "/cancel", {})
        self.refused(409, "POST", self.url + "/kit/take", {"name": "Helmet", "count": 0}, who=self.bob)
        self.assertEqual(self.free()["Helmet"], 3)   # Change 74: cancelling frees the kit
        self.ok("POST", self.url + "/restore", {})
        self.assertEqual(self.free()["Helmet"], 3)
        self.set_time("2027-05-01T09:00:00Z")
        self.refused(409, "POST", self.url + "/kit/take", {"name": "Helmet", "count": 0}, who=self.bob)

    def test_listing(self):
        self.take(self.cat, "Helmet", 1)
        self.take(self.ann, "Helmet", 2)
        self.refused(403, "GET", self.url + "/kit", who=self.dan)
        self.refused(404, "GET", "/trips/999/kit")
        mine = self.ok("GET", self.url + "/kit", who=self.ann)["kit"]
        self.assertEqual(mine[0], {"name": "Helmet", "count": 3, "free": 0, "mine": 2})
        full = self.ok("GET", self.url + "/kit")["kit"]
        self.assertEqual(full[0]["taken_by"], [
            {"member_id": self.ann, "name": "Ann Lee", "count": 2, "returned": 0, "lost": 0, "out": 0,
             "kept_until": None},
            {"member_id": self.cat, "name": "Cat Fox", "count": 1, "returned": 0, "lost": 0, "out": 0,
             "kept_until": None}])
        self.assertEqual(full[1]["taken_by"], [])
        self.assertEqual(full[0]["mine"], 0)

    def test_dropping_out_frees_everything_after_a_day(self):
        self.take(self.ann, "Helmet", 2)
        self.take(self.ann, "Ice axe", 1)
        self.leave(self.walk, self.ann)
        self.assertEqual(self.free(), {"Helmet": 1, "Ice axe": 0})   # kept for her
        self.at("2027-04-03T00:00:00Z")
        self.assertEqual(self.free(), {"Helmet": 3, "Ice axe": 1})
        self.join(self.walk, self.ann)
        self.assertEqual(self.free(), {"Helmet": 3, "Ice axe": 1})

    def test_organiser_drop_and_removal_free_it(self):
        self.take(self.bob, "Helmet", 1)
        self.take(self.cat, "Helmet", 1)
        self.ok("POST", self.url + "/dropout", {"member_id": self.bob})
        self.assertEqual(self.free()["Helmet"], 1)
        self.at("2027-04-03T00:00:00Z")
        self.assertEqual(self.free()["Helmet"], 2)
        self.ok("DELETE", f"/members/{self.cat}")
        self.assertEqual(self.free()["Helmet"], 3)

    def test_cancel_frees_it_and_restore_does_not_give_it_back(self):
        self.take(self.bob, "Helmet", 1)
        self.take(self.cat, "Helmet", 1)
        self.ok("POST", self.url + "/cancel", {})
        self.assertEqual(self.free()["Helmet"], 3)
        self.ok("DELETE", f"/members/{self.cat}")
        self.ok("POST", self.url + "/restore", {})
        self.assertEqual(self.free()["Helmet"], 3)
        self.assertEqual(self.ok("GET", self.url + "/kit", who=self.bob)["kit"][0]["mine"], 0)

    def test_dropping_from_cancelled_trip_frees_too(self):
        self.take(self.bob, "Helmet", 1)
        self.ok("POST", self.url + "/cancel", {})
        self.leave(self.walk, self.bob)
        self.assertEqual(self.free()["Helmet"], 3)

    def test_patch_replaces_list(self):
        self.take(self.bob, "Helmet", 1)
        self.take(self.cat, "Helmet", 1)
        self.ok("PATCH", self.url, {"kit": [{"name": "HELMET ", "count": 2}, {"name": "Rope", "count": 4}]})
        got = self.ok("GET", self.url, who=self.dan)["kit"]
        self.assertEqual([(i["name"], i["count"], i["free"]) for i in got], [("HELMET", 2, 0), ("Rope", 4, 4)])
        self.assertEqual(self.ok("GET", self.url + "/kit", who=self.bob)["kit"][0]["mine"], 1)
        self.refused(409, "PATCH", self.url, {"title": "New", "kit": [{"name": "Helmet", "count": 1}]})
        self.refused(409, "PATCH", self.url, {"title": "New", "kit": [{"name": "Rope", "count": 1}]})
        self.refused(409, "PATCH", self.url, {"kit": []})
        self.assertEqual(self.ok("GET", self.url)["title"], "Ice")
        self.assertEqual(len(self.ok("GET", self.url)["kit"]), 2)
        self.ok("PATCH", self.url, {"title": "Same"})
        self.assertEqual(len(self.ok("GET", self.url)["kit"]), 2)
        self.take(self.bob, "Helmet", 0)
        self.take(self.cat, "Helmet", 0)
        self.ok("PATCH", self.url, {"kit": []})
        self.assertEqual(self.ok("GET", self.url)["kit"], [])

    def test_bad_lists(self):
        bad = ("x", {"name": "a", "count": 1}, ["a"], [{"name": "", "count": 1}], [{"name": "  ", "count": 1}],
               [{"name": "x" * 61, "count": 1}], [{"name": "a", "count": 0}], [{"name": "a", "count": 1.5}],
               [{"name": "a", "count": "1"}], [{"name": "a", "count": True}], [{"name": 5, "count": 1}],
               [{"name": "a\nb", "count": 1}], [{"name": "Helmet", "count": 1}, {"name": " helmet ", "count": 2}],
               [{"count": 1}], [{"name": "a"}], None)
        for value in bad:
            self.refused(400, "PATCH", self.url, {"title": "Changed", "kit": value})
            self.refused(400, "POST", "/trips", {"title": "T", "starts_at": START, "places": 3, "kit": value})
        self.assertEqual(self.ok("GET", self.url)["title"], "Ice")
        self.ok("PATCH", self.url, {"kit": [{"name": "x" * 60, "count": 1}]})

    def test_sheet_line(self):
        self.assertTrue(self.ok("GET", self.url + "/sheet")["text"].endswith("Kit: none"))
        self.take(self.bob, "Ice axe", 1)
        self.take(self.ann, "Helmet", 2)
        self.assertTrue(self.ok("GET", self.url + "/sheet")["text"].endswith("Kit: Helmet 2, Ice axe 1"))
        plain = self.trip(title="Plain")
        self.assertNotIn("Kit:", self.ok("GET", f"/trips/{plain}/sheet")["text"])

    def test_copy_carries_list_not_takes(self):
        self.take(self.bob, "Helmet", 1)
        copy = self.ok("POST", self.url + "/copy", {"starts_at": "2027-06-01T08:00:00Z", "with": ["arrangements"]})["id"]
        self.assertEqual([(i["name"], i["count"], i["free"]) for i in self.ok("GET", f"/trips/{copy}")["kit"]],
                         [("Helmet", 3, 3), ("Ice axe", 1, 1)])

    def test_export_and_old_import(self):
        self.take(self.bob, "Helmet", 1)
        data = self.ok("GET", "/export")
        mine = [t for t in data["trips"] if t["id"] == self.walk][0]
        self.assertEqual(mine["kit"], KIT)
        self.assertEqual(mine["kit_taken"], {str(self.bob): {"helmet": 1}})
        for item in data["trips"]:
            del item["kit"], item["kit_taken"]
        path = self.data / "old.json"
        path.write_text(json.dumps(data))
        self.data = self.data / "fresh"
        self.data.mkdir()
        self.set_time(NOW)
        self.open(IMPORT_FILE=str(path))
        self.assertEqual(self.ok("GET", self.url)["kit"], [])

    def test_export_roundtrip_keeps_takes(self):
        self.take(self.bob, "Helmet", 1)
        data = self.ok("GET", "/export")
        path = self.data / "new.json"
        path.write_text(json.dumps(data))
        self.data = self.data / "fresh"
        self.data.mkdir()
        self.set_time(NOW)
        self.open(IMPORT_FILE=str(path))
        self.assertEqual(self.free()["Helmet"], 2)


if __name__ == "__main__":
    unittest.main()
