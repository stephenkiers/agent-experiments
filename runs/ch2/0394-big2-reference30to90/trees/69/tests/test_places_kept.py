"""Change 47: places kept back for the leader's friends."""

import json

from support import ClubTest, LATE


class PlacesKeptTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat, self.dan = self.members("Ann Lee", "Bob Ray", "Cat Poe", "Dan Fox")
        self.boss = 1

    def make(self, places=4, kept=2):
        return self.ok("POST", "/trips", {"title": "T", "starts_at": "2027-05-01T08:00:00Z",
                                          "places": places, "places_kept": kept})["id"]

    def view(self, trip, who=None):
        return self.ok("GET", f"/trips/{trip}", who=who or self.boss)

    def signup(self, trip, who, **body):
        return self.call("POST", f"/trips/{trip}/signup", {"member_id": who, **body})

    def test_default_zero_and_listed(self):
        trip = self.trip(places=3)
        for view in (self.view(trip), self.ok("GET", "/trips")["trips"][0]):
            self.assertEqual((view["places_kept"], view["places_free"]), (0, 3))

    def test_validation(self):
        base = {"title": "T", "starts_at": "2027-05-01T08:00:00Z", "places": 3}
        for bad in (-1, True, "1", 1.5, None, 4):
            self.refused(400, "POST", "/trips", {**base, "places_kept": bad})
        trip = self.make(3, 2)
        for bad in (-1, False, "1", None, 4):
            self.refused(400, "PATCH", f"/trips/{trip}", {"places_kept": bad})
        self.refused(400, "PATCH", f"/trips/{trip}", {"places": 1, "title": "New"})
        view = self.view(trip)
        self.assertEqual((view["places"], view["places_kept"], view["title"]), (3, 2, "T"))
        self.ok("PATCH", f"/trips/{trip}", {"places": 1, "places_kept": 1})

    def test_kept_places_are_not_free(self):
        trip = self.make(3, 2)
        self.assertEqual(self.view(trip)["places_free"], 1)
        self.assertEqual(self.join(trip, self.ann)["status"], "going")
        self.assertEqual(self.join(trip, self.bob)["status"], "waiting")
        view = self.view(trip)
        self.assertEqual((view["places"], view["places_taken"], view["places_free"]), (3, 1, 0))

    def test_lowering_passes_places_on(self):
        trip = self.make(3, 2)
        self.join(trip, self.ann)
        self.join(trip, self.bob)
        self.assertEqual(self.standing(trip, self.bob)["status"], "waiting")
        self.ok("PATCH", f"/trips/{trip}", {"places_kept": 1})
        self.assertEqual(self.standing(trip, self.ann)["status"], "going")
        self.assertEqual(self.standing(trip, self.bob)["status"], "going")
        self.assertEqual(self.mailed("moved"), ["bob"])

    def test_raising_takes_nobody_off(self):
        trip = self.make(2, 0)
        self.join(trip, self.ann)
        self.join(trip, self.bob)
        self.ok("PATCH", f"/trips/{trip}", {"places_kept": 2})
        view = self.view(trip)
        self.assertEqual((view["places_taken"], view["places_kept"], view["places_free"]), (2, 2, 0))

    def test_use_kept(self):
        trip = self.make(3, 2)
        self.join(trip, self.ann)
        self.assertEqual(self.join(trip, self.bob)["status"], "waiting")
        status, reply = self.signup(trip, self.cat, use_kept=True)
        self.assertEqual((status, reply["status"]), (200, "going"))
        self.assertEqual(self.view(trip)["places_kept"], 1)
        self.assertEqual(self.standing(trip, self.bob)["position"], 1)  # still waiting
        self.assertEqual(self.mailed("booked"), ["cat"])
        status, _ = self.signup(trip, self.dan, use_kept=True, guest_name="Pal")
        self.assertEqual(status, 409)
        self.assertEqual(self.standing(trip, self.dan)["status"], "none")
        self.assertEqual(self.view(trip)["places_kept"], 1)

    def test_use_kept_with_guest_and_by_organiser_for_self(self):
        trip = self.make(4, 2)
        self.assertEqual(self.signup(trip, self.ann, use_kept=True, guest_name="Pal")[0], 200)
        view = self.view(trip)
        self.assertEqual((view["places_taken"], view["places_kept"], view["places_free"]), (2, 0, 2))
        self.refused(409, "POST", f"/trips/{trip}/signup", {"use_kept": True})  # nothing kept is left

    def test_waiting_person_leaves_list_with_guest(self):
        trip = self.make(2, 1)
        self.join(trip, self.ann)
        self.join(trip, self.bob, guest="Pal")
        self.join(trip, self.cat)
        status, reply = self.signup(trip, self.bob, use_kept=True)
        self.assertEqual(status, 409)  # a pair needs two places kept
        self.assertEqual(self.standing(trip, self.bob), {"status": "waiting", "position": 1})
        self.ok("PATCH", f"/trips/{trip}", {"places": 3, "places_kept": 2})
        self.assertEqual(self.signup(trip, self.bob, use_kept=True)[1]["status"], "going")
        self.assertEqual(self.standing(trip, self.cat), {"status": "waiting", "position": 1})
        view = self.view(trip)
        self.assertEqual((view["places_taken"], view["places_kept"]), (3, 0))

    def test_refusals(self):
        trip = self.make(3, 2)
        self.assertEqual(self.call("POST", f"/trips/{trip}/signup", {"use_kept": True}, who=self.ann)[0], 403)
        self.assertEqual(self.call("POST", f"/trips/{trip}/signup", {"use_kept": False}, who=self.ann)[0], 403)
        for bad in ("true", 1, None):
            self.assertEqual(self.signup(trip, self.ann, use_kept=bad)[0], 400)
        self.assertEqual(self.view(trip)["places_kept"], 2)
        self.at("2027-05-02T08:00:00Z")
        self.assertEqual(self.signup(trip, self.ann, use_kept=True)[0], 409)
        self.assertEqual(self.view(trip)["places_kept"], 2)

    def test_already_going_changes_nothing(self):
        trip = self.make(3, 1)
        self.join(trip, self.ann)
        self.assertEqual(self.signup(trip, self.ann, use_kept=True)[1]["status"], "going")
        self.assertEqual(self.view(trip)["places_kept"], 1)
        self.assertEqual(self.signup(trip, self.ann, use_kept=False)[1]["status"], "going")

    def test_dropping_out_frees_an_ordinary_place(self):
        trip = self.make(2, 1)
        self.signup(trip, self.ann, use_kept=True)
        self.join(trip, self.bob)
        self.join(trip, self.cat)
        self.leave(trip, self.ann)
        view = self.view(trip)
        self.assertEqual((view["places_kept"], view["places_taken"]), (0, 2))
        self.assertEqual(self.standing(trip, self.cat)["status"], "going")

    def test_late_window_offers_ignore_kept(self):
        trip = self.make(2, 1)
        self.join(trip, self.ann)
        self.join(trip, self.bob)
        self.at(LATE)
        self.assertEqual(self.standing(trip, self.bob)["status"], "waiting")
        self.ok("PATCH", f"/trips/{trip}", {"places_kept": 0})
        self.assertEqual(self.standing(trip, self.bob)["status"], "offered")

    def test_export_and_old_export(self):
        trip = self.make(3, 2)
        data = self.ok("GET", "/export")
        self.assertEqual(data["trips"][0]["places_kept"] if isinstance(data["trips"], list)
                         else data["trips"][str(trip)]["places_kept"], 2)
        trips = data["trips"]
        for item in (trips if isinstance(trips, list) else trips.values()):
            item.pop("places_kept")
        data.pop("exported_at")
        source = self.data / "old.json"
        source.write_text(json.dumps(data))
        fresh = self.data / "fresh"
        fresh.mkdir()
        self.data = fresh
        self.set_time("2027-04-01T12:00:00Z")
        self.open(IMPORT_FILE=str(source))
        view = self.view(trip)
        self.assertEqual((view["places_kept"], view["places_free"]), (0, 3))
