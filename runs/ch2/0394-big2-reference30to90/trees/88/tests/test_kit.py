"""Club kit to borrow: the list on a trip, taking and giving back, and freeing it when people leave."""

import json
import unittest

from support import ClubTest, START

KIT = [{"name": "Helmet", "count": 3}, {"name": "ice axe", "count": 1}]


class KitTest(ClubTest):
    config = {"trip_sheet_hour": 18}

    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cy = self.members("Ann Lee", "Bob Ray", "Cy Poe")
        self.walk = self.trip()
        self.ok("PATCH", f"/trips/{self.walk}", {"kit": KIT})
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob, guest="Gus")

    def take(self, name, count, who, **extra):
        return self.call("POST", f"/trips/{self.walk}/kit/take", {"name": name, "count": count, **extra}, who=who)

    def free(self):
        return {k["name"]: k["free"] for k in self.ok("GET", f"/trips/{self.walk}")["kit"]}

    def test_empty_by_default_and_set_on_create(self):
        other = self.trip()
        self.assertEqual(self.ok("GET", f"/trips/{other}")["kit"], [])
        made = self.ok("POST", "/trips", {"title": "X", "starts_at": START, "places": 2, "kit": KIT})["id"]
        listed = [t for t in self.ok("GET", "/trips")["trips"] if t["id"] == made][0]
        self.assertEqual(listed["kit"], [{"name": "Helmet", "count": 3, "free": 3},
                                         {"name": "ice axe", "count": 1, "free": 1}])

    def test_bad_lists_are_400(self):
        for kit in ("x", [1], [{"count": 1}], [{"name": "", "count": 1}], [{"name": "a" * 61, "count": 1}],
                    [{"name": "a\nb", "count": 1}], [{"name": " Hat ", "count": 1}, {"name": "hat", "count": 2}],
                    [{"name": "a", "count": 0}], [{"name": "a", "count": 1.5}], [{"name": "a", "count": True}],
                    [{"name": "a", "count": "2"}], [{"name": 5, "count": 2}]):
            self.refused(400, "PATCH", f"/trips/{self.walk}", {"kit": kit})
            self.refused(400, "POST", "/trips", {"title": "X", "starts_at": START, "places": 2, "kit": kit})
        self.assertEqual(len(self.ok("GET", f"/trips/{self.walk}")["kit"]), 2)
        self.ok("PATCH", f"/trips/{self.walk}", {"kit": [{"name": "a" * 60, "count": 1}]})

    def test_take_and_give_back(self):
        status, reply = self.take("HELMET ", 1, self.ann)
        self.assertEqual(status, 200)
        self.assertEqual(self.free(), {"Helmet": 2, "ice axe": 1})
        self.assertEqual(self.take("helmet", 1, self.ann)[0], 200)  # sets, not adds
        self.assertEqual(self.free()["Helmet"], 2)
        self.assertEqual(self.take("helmet", 0, self.ann)[0], 200)
        self.assertEqual(self.free()["Helmet"], 3)

    def test_limits(self):
        self.assertEqual(self.take("helmet", 2, self.ann)[0], 409)  # no guest
        self.assertEqual(self.take("helmet", 2, self.bob)[0], 200)  # with a guest
        self.assertEqual(self.take("helmet", 3, self.bob)[0], 409)
        self.assertEqual(self.take("helmet", 2, self.ann)[0], 409)
        self.assertEqual(self.take("helmet", 1, self.ann)[0], 200)
        self.assertEqual(self.take("ice axe", 1, self.cy)[0], 409)  # not going
        for bad in (-1, 1.5, "1", True, None):
            self.assertEqual(self.take("helmet", bad, self.ann)[0], 400)
        self.assertEqual(self.take("rope", 1, self.ann)[0], 404)
        self.assertEqual(self.take("helmet", 1, self.ann, member_id=self.bob)[0], 403)

    def test_organiser_acts_for_others_and_sees_who(self):
        self.assertEqual(self.take("helmet", 1, 1, member_id=self.ann)[0], 200)
        self.assertEqual(self.take("helmet", 2, self.bob)[0], 200)
        self.assertEqual(self.take("helmet", 1, 1, member_id=self.cy)[0], 409)
        mine = self.ok("GET", f"/trips/{self.walk}/kit", who=self.bob)["kit"]
        self.assertEqual(mine[0], {"name": "Helmet", "count": 3, "free": 0, "mine": 2})
        full = self.ok("GET", f"/trips/{self.walk}/kit")["kit"]
        self.assertEqual(full[0]["taken_by"], [
            {"member_id": self.ann, "name": "Ann Lee", "count": 1, "returned": 0, "lost": 0, "out": 0, "kept_until": None},
            {"member_id": self.bob, "name": "Bob Ray", "count": 2, "returned": 0, "lost": 0, "out": 0, "kept_until": None}])
        self.assertEqual(full[1]["taken_by"], [])
        self.refused(403, "GET", f"/trips/{self.walk}/kit", who=self.cy)

    def test_patch_cannot_cut_below_what_is_taken(self):
        self.take("helmet", 1, self.ann)
        self.take("helmet", 2, self.bob)
        self.take("ice axe", 1, self.ann)
        self.refused(409, "PATCH", f"/trips/{self.walk}", {"kit": [{"name": "helmet", "count": 2}, KIT[1]]})
        self.refused(409, "PATCH", f"/trips/{self.walk}", {"title": "New", "kit": [KIT[0]]})
        self.assertEqual(self.ok("GET", f"/trips/{self.walk}")["title"], "Peak walk")
        self.ok("PATCH", f"/trips/{self.walk}", {"kit": [{"name": "HELMET", "count": 3}, KIT[1],
                                                       {"name": "rope", "count": 2}]})
        self.assertEqual(self.free(), {"HELMET": 0, "ice axe": 0, "rope": 2})

    def test_leaving_frees_kit_with_the_guests_part(self):
        self.take("helmet", 2, self.bob)
        self.take("helmet", 1, self.ann)
        self.leave(self.walk, self.bob)
        self.at("2027-04-02T13:00:00Z")
        self.assertEqual(self.free()["Helmet"], 2)
        self.ok("DELETE", f"/members/{self.ann}")
        self.assertEqual(self.free()["Helmet"], 3)

    def test_cancel_frees_kit_and_restore_does_not_give_it_back(self):
        self.take("helmet", 1, self.ann)
        self.take("helmet", 2, self.bob)
        self.ok("POST", f"/trips/{self.walk}/cancel")
        self.assertEqual(self.free()["Helmet"], 3)
        self.assertEqual(self.take("helmet", 0, self.ann)[0], 409)
        self.ok("POST", f"/trips/{self.walk}/restore")
        self.assertEqual(self.free(), {"Helmet": 3, "ice axe": 1})
        mine = self.ok("GET", f"/trips/{self.walk}/kit", who=self.bob)["kit"][0]
        self.assertEqual(mine["mine"], 0)

    def test_cannot_take_once_started(self):
        self.at("2027-05-01T09:00:00Z")
        self.assertEqual(self.take("helmet", 1, self.ann)[0], 409)

    def test_sheet_line(self):
        self.assertTrue(self.ok("GET", f"/trips/{self.walk}/sheet")["text"].endswith("Allergies: none\nKit: none\n"))
        self.take("ice axe", 1, self.ann)
        self.take("helmet", 2, self.bob)
        text = self.ok("GET", f"/trips/{self.walk}/sheet")["text"]
        self.assertTrue(text.endswith("Allergies: none\nKit: Helmet 2, ice axe 1\n"), text)
        plain = self.trip()
        self.assertNotIn("Kit", self.ok("GET", f"/trips/{plain}/sheet")["text"])

    def test_sheet_mail_has_kit_last(self):
        self.take("helmet", 1, self.ann)
        self.at("2027-04-30T17:00:00Z")
        self.assertTrue(self.mails("trip_sheet")[0]["body"].endswith("Kit: Helmet 1\n"))

    def test_export_and_old_export(self):
        self.take("helmet", 2, self.bob)
        exported = self.ok("GET", "/export")
        trip = [t for t in exported["trips"] if t["id"] == self.walk][0]
        self.assertEqual(trip["kit"][0]["taken"], [{"member_id": self.bob, "count": 2}])
        for t in exported["trips"]:
            del t["kit"]
        (self.data / "export.json").write_text(json.dumps(exported))
        folder = self.data / "fresh"
        folder.mkdir()
        self.data = folder
        self.open(IMPORT_FILE=str(self.data.parent / "export.json"))
        self.assertEqual(self.ok("GET", f"/trips/{self.walk}")["kit"], [])


if __name__ == "__main__":
    unittest.main()
