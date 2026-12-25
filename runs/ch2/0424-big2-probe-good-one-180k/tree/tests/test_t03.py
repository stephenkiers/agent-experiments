import json
from support import ClubTest


class HoldRoomPlan(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.walk = self.trip()
        self.ok("PUT", f"/trips/{self.walk}/rooms", {"rooms": [{"name": "Oak", "beds": 1}, {"name": "Elm", "beds": 2}]})

    def view(self, who):
        return self.ok("GET", f"/trips/{self.walk}/cabins", who=who)

    def test_permissions_and_404(self):
        self.refused(403, "POST", f"/trips/{self.walk}/cabins/hold", {}, who=self.ann)
        self.refused(403, "POST", f"/trips/{self.walk}/cabins/release", {}, who=self.ann)
        self.refused(404, "POST", "/trips/99/cabins/hold", {})

    def test_held_hides_and_release_catches_up(self):
        self.join(self.walk, self.ann)
        self.assertEqual(self.mailed("room"), ["ann"])
        self.ok("POST", f"/trips/{self.walk}/cabins/hold", {})
        self.ok("POST", f"/trips/{self.walk}/cabins/hold", {})
        self.join(self.walk, self.bob)
        self.assertEqual(self.view(self.bob), {"room": None, "mates": [], "held": True, "bed_price_pence": None})
        self.assertTrue(self.view(1)["held"])
        self.ok("POST", f"/trips/{self.walk}/cabins/place", {"member_id": self.ann, "room": "Elm"})
        self.assertEqual(self.mailed("roomchanged"), [])
        self.assertEqual(self.mailed("room"), ["ann"])
        self.ok("POST", f"/trips/{self.walk}/cabins/release", {})
        self.assertEqual(self.mailed("room"), ["ann", "bob"])
        self.assertEqual(self.mailed("roomchanged"), ["ann"])
        self.ok("POST", f"/trips/{self.walk}/cabins/release", {})
        self.assertFalse(self.view(self.bob)["held"])
        self.assertEqual(len(self.mails()), 3 + len(self.mails("reminder")))

    def test_moved_and_back_gives_nothing(self):
        self.join(self.walk, self.ann)
        self.ok("POST", f"/trips/{self.walk}/cabins/hold", {})
        self.ok("POST", f"/trips/{self.walk}/cabins/place", {"member_id": self.ann, "room": "Elm"})
        self.ok("POST", f"/trips/{self.walk}/cabins/place", {"member_id": self.ann, "room": "Oak"})
        self.ok("POST", f"/trips/{self.walk}/cabins/release", {})
        self.assertEqual(self.mailed("roomchanged"), [])

    def test_waiting_people_get_no_room_or_meal_mail(self):
        t = self.trip(places=1, title="Small")
        self.ok("PUT", f"/trips/{t}/rooms", {"rooms": [{"name": "Oak", "beds": 5}]})
        self.join(t, self.ann)
        self.join(t, self.bob)
        self.assertEqual(self.mailed("room"), ["ann"])

    def test_export_keeps_hold(self):
        self.ok("POST", f"/trips/{self.walk}/cabins/hold", {})
        export = self.ok("GET", "/export")
        self.assertTrue(export["trips"][0]["hut"]["held"])
        del export["trips"][0]["hut"]["held"]
        (self.data / "old.json").write_text(json.dumps(export))
        (self.data / "state.json").unlink()
        self.open(IMPORT_FILE=str(self.data / "old.json"))
        self.assertFalse(self.view(1)["held"])
