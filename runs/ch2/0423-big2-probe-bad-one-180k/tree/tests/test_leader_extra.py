"""The leader does not take up a place."""

import json
import unittest

from support import NOW, START, ClubTest


class LeaderExtraTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bo, self.cy, self.di = self.members("Ann Lee", "Bo Ray", "Cy Fox", "Di Poe")
        self.walk = self.trip(places=2)
        self.url = f"/trips/{self.walk}"
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bo)
        self.join(self.walk, self.cy)       # waiting
        self.ok("PUT", self.url + "/leader", {"member_id": self.ann})

    def view(self, who=None):
        return self.ok("GET", self.url, **({"who": who} if who else {}))

    def test_default_and_validation(self):
        got = self.view()
        self.assertIs(got["leader_extra"], False)
        self.assertEqual((got["places_taken"], got["people_going"], got["places_free"]), (2, 2, 0))
        self.assertIs([t for t in self.ok("GET", "/trips")["trips"] if t["id"] == self.walk][0]["leader_extra"], False)
        for bad in ("yes", 1, 0, None, [True]):
            self.refused(400, "PATCH", self.url, {"leader_extra": bad})
            self.refused(400, "POST", "/trips", {"title": "T", "starts_at": START, "places": 3, "leader_extra": bad})
        self.assertIs(self.view()["leader_extra"], False)

    def test_example(self):
        self.ok("PATCH", self.url, {"leader_extra": True})
        got = self.view()
        self.assertEqual((got["places_taken"], got["people_going"], got["places_free"]), (2, 3, 0))
        self.assertEqual(self.standing(self.walk, self.cy)["status"], "going")
        self.ok("PUT", self.url + "/leader", {"member_id": None})
        got = self.view()
        self.assertEqual((got["places_taken"], got["people_going"], got["places_free"]), (3, 3, 0))
        self.assertIs(got["leader_extra"], True)
        self.assertEqual(self.standing(self.walk, self.cy)["status"], "going")

    def test_moves_up_with_mail(self):
        self.ok("PATCH", self.url, {"leader_extra": True})
        self.assertEqual(self.mailed("moved"), ["cy"])
        self.assertEqual(len(self.view()["going"]), 3)

    def test_nothing_else_sent(self):
        self.ok("PATCH", self.url, {"leader_extra": True})
        self.ok("PATCH", self.url, {"leader_extra": False})
        self.ok("PUT", self.url + "/leader", {"member_id": self.bo})
        kinds = {kind for kind in ("moved", "dropped", "cancelled", "place_taken_over") if self.mails(kind)}
        self.assertEqual(kinds, {"moved"})
        self.assertEqual(self.mailed("moved"), ["cy"])

    def test_leader_named_later_or_first(self):
        walk = self.trip(places=2, title="Second")
        url = f"/trips/{walk}"
        self.join(walk, self.ann)
        self.join(walk, self.bo)
        self.join(walk, self.cy)
        self.ok("PATCH", url, {"leader_extra": True})     # no leader yet
        got = self.ok("GET", url)
        self.assertEqual((got["places_taken"], got["people_going"]), (2, 2))
        self.assertEqual(self.standing(walk, self.cy)["status"], "waiting")
        self.ok("PUT", url + "/leader", {"member_id": self.bo})
        got = self.ok("GET", url)
        self.assertEqual((got["places_taken"], got["people_going"]), (2, 3))
        self.assertEqual(self.standing(walk, self.cy)["status"], "going")

    def test_waiting_cannot_lead(self):
        self.ok("PATCH", self.url, {"leader_extra": True})
        self.leave(self.walk, self.bo)
        self.join(self.walk, self.bo)
        self.join(self.walk, self.di)
        self.refused(409, "PUT", self.url + "/leader", {"member_id": self.di})

    def test_guest_of_leader_takes_a_place(self):
        walk = self.trip(places=3, title="Third")
        url = f"/trips/{walk}"
        self.join(walk, self.ann, guest="Gus")
        self.ok("PUT", url + "/leader", {"member_id": self.ann})
        self.ok("PATCH", url, {"leader_extra": True})
        got = self.ok("GET", url)
        self.assertEqual((got["places_taken"], got["people_going"], got["places_free"]), (1, 2, 2))
        self.join(walk, self.bo)
        self.join(walk, self.cy)
        self.assertEqual(self.ok("GET", url)["places_free"], 0)
        self.join(walk, self.di)
        self.assertEqual(self.standing(walk, self.di)["status"], "waiting")

    def test_leader_stops_leading_never_refused(self):
        self.ok("PATCH", self.url, {"leader_extra": True})
        self.join(self.walk, self.di)                    # waiting; full again
        self.ok("PATCH", self.url, {"leader_extra": False})
        got = self.view()
        self.assertEqual((got["places_taken"], got["places_free"]), (3, 0))
        self.assertEqual(len(got["going"]), 3)           # nobody lost a place
        self.leave(self.walk, self.bo)
        got = self.view()
        self.assertEqual(got["places_free"], 0)

    def test_places_free_only_after_enough_dropouts(self):
        self.ok("PATCH", self.url, {"leader_extra": True})
        self.ok("PUT", self.url + "/leader", {"member_id": None})
        self.join(self.walk, self.di)                    # waiting
        self.leave(self.walk, self.bo)                   # 2 taken of 2: di moves up
        got = self.view()
        self.assertEqual(got["places_taken"], 2)
        self.assertEqual(self.standing(self.walk, self.di)["status"], "waiting")
        self.leave(self.walk, self.cy)
        self.assertEqual(self.standing(self.walk, self.di)["status"], "going")

    def test_new_leader_in_one_go(self):
        self.ok("PATCH", self.url, {"leader_extra": True})     # ann leads; ann, bo, cy go
        self.join(self.walk, self.di)                           # waiting
        self.ok("PUT", self.url + "/leader", {"member_id": self.bo})
        got = self.view()
        self.assertEqual((got["places_taken"], got["people_going"]), (2, 3))
        self.assertEqual(self.standing(self.walk, self.di)["status"], "waiting")
        self.assertEqual([p["name"] for p in got["going"]][:3], ["Ann Lee", "Bo Ray", "Cy Fox"])

    def test_no_leader_no_difference(self):
        self.ok("PUT", self.url + "/leader", {"member_id": None})
        self.ok("PATCH", self.url, {"leader_extra": True})
        got = self.view()
        self.assertEqual((got["places_taken"], got["people_going"]), (2, 2))
        self.assertEqual(self.standing(self.walk, self.cy)["status"], "waiting")

    def test_leader_leaving_trip(self):
        self.ok("PATCH", self.url, {"leader_extra": True})
        self.leave(self.walk, self.ann)
        got = self.view()
        self.assertEqual((got["places_taken"], got["people_going"]), (2, 2))

    def test_copy_carries_it(self):
        self.ok("PATCH", self.url, {"leader_extra": True})
        copy = self.ok("POST", self.url + "/copy", {"starts_at": "2027-06-01T08:00:00Z", "with": ["arrangements"]})
        new = copy["id"] if "id" in copy else copy["trips"][0]["id"]
        self.assertIs(self.ok("GET", f"/trips/{new}")["leader_extra"], True)

    def test_create_with_it(self):
        made = self.ok("POST", "/trips", {"title": "T", "starts_at": START, "places": 3, "leader_extra": True})["id"]
        self.assertIs(self.ok("GET", f"/trips/{made}")["leader_extra"], True)

    def test_export_and_old_export(self):
        self.ok("PATCH", self.url, {"leader_extra": True})
        data = self.ok("GET", "/export")
        self.assertIn('"leader_extra": true', json.dumps(data))
        data.pop("exported_at", None)
        old = json.loads(json.dumps(data).replace('"leader_extra": true,', "").replace('"leader_extra": true', '"x": 1'))
        path = self.data / "old.json"
        path.write_text(json.dumps(old))
        self.data = self.data / "fresh"
        self.data.mkdir()
        self.set_time(NOW)
        self.open(IMPORT_FILE=str(path))
        got = self.ok("GET", self.url)
        self.assertIs(got["leader_extra"], False)

    def test_export_round_trip(self):
        self.ok("PATCH", self.url, {"leader_extra": True})
        data = self.ok("GET", "/export")
        data.pop("exported_at", None)
        path = self.data / "new.json"
        path.write_text(json.dumps(data))
        self.data = self.data / "fresh"
        self.data.mkdir()
        self.set_time(NOW)
        self.open(IMPORT_FILE=str(path))
        self.assertIs(self.view()["leader_extra"], True)
        self.assertEqual(self.view()["people_going"], 3)


if __name__ == "__main__":
    unittest.main()
