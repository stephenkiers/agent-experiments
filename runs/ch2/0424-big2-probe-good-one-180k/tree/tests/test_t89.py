import json

from support import ClubTest, START


class Family(ClubTest):
    config = {"guest_limit": 3}

    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cy, self.dan = self.members("Ann Lee", "Bob Ray", "Cy Dee", "Dan Fox")
        self.walk = self.trip(places=10)
        self.url = f"/trips/{self.walk}"

    def sign(self, who, *names, **more):
        guests = [{"name": n} if isinstance(n, str) else n for n in names]
        return self.call("POST", f"{self.url}/signup", {"guests": guests, **more}, who=who)

    def line(self, who=None):
        going = self.ok("GET", self.url)["going"]
        return next(g for g in going if g["member_id"] == who)

    # ----- signing up ---------------------------------------------------------------------------

    def test_family_sign_up_and_shown(self):
        status, reply = self.sign(self.ann, {"name": "Gus", "diet": "vegan", "allergies": ["Nuts"]}, "Hal", "Ivy")
        self.assertEqual((status, reply["status"]), (200, "going"))
        line = self.line(self.ann)
        self.assertEqual(line["guests"], ["Gus", "Hal", "Ivy"])
        self.assertEqual(line["guest_name"], "Gus + Hal + Ivy")
        self.assertEqual((line["guest_diet"], line["guest_allergies"]), ("vegan", ["nuts"]))
        self.assertEqual(line["guest_details"], [{"name": "Gus", "diet": "vegan", "allergies": ["nuts"]},
                                                  {"name": "Hal", "diet": "none", "allergies": []},
                                                  {"name": "Ivy", "diet": "none", "allergies": []}])
        self.join(self.walk, self.bob)
        self.assertEqual(self.line(self.bob)["guests"], [])
        self.assertIsNone(self.line(self.bob)["guest_name"])

    def test_limit_and_bad_lists(self):
        self.assertEqual(self.sign(self.ann, "A", "B", "C", "D")[0], 400)
        self.assertEqual(self.sign(self.ann, "Gus", "gus")[0], 400)
        self.assertEqual(self.call("POST", f"{self.url}/signup",
                                   {"guests": [{"name": "Gus"}], "guest_name": "Hal"}, who=self.ann)[0], 400)
        self.assertEqual(self.call("POST", f"{self.url}/signup", {"guests": "Gus"}, who=self.ann)[0], 400)
        self.assertEqual(self.call("POST", f"{self.url}/signup", {"guests": [{"name": ""}]}, who=self.ann)[0], 400)
        self.assertEqual(self.call("POST", f"{self.url}/signup", {"guests": [{"name": "A", "diet": "x"}]},
                                   who=self.ann)[0], 400)
        self.assertEqual(self.standing(self.walk, self.ann)["status"], "none")

    def test_places_taken_by_everyone(self):
        small = self.trip(places=4, title="Small")
        self.ok("POST", f"/trips/{small}/signup", {"guests": [{"name": "A"}, {"name": "B"}]}, who=self.ann)
        self.join(small, self.bob, guest="C")        # needs two, one free: waits
        self.assertNotEqual(self.standing(small, self.bob)["status"], "going")

    # ----- signing up again -----------------------------------------------------------------------

    def test_again_adds_and_updates_removes_nobody(self):
        self.sign(self.ann, "Gus")
        self.sign(self.ann, {"name": "gus", "diet": "vegan"}, "Hal")
        line = self.line(self.ann)
        self.assertEqual(line["guests"], ["Gus", "Hal"])
        self.assertEqual(line["guest_details"][0]["diet"], "vegan")
        self.sign(self.ann, "Hal")
        self.assertEqual(self.line(self.ann)["guests"], ["Gus", "Hal"])
        self.assertEqual(self.sign(self.ann)[0], 200)
        self.assertEqual(self.line(self.ann)["guests"], ["Gus", "Hal"])

    def test_again_over_limit_is_409_and_unchanged(self):
        self.sign(self.ann, "A", "B")
        status, _ = self.sign(self.ann, "C", "D")
        self.assertEqual(status, 409)
        self.assertEqual(self.line(self.ann)["guests"], ["A", "B"])
        self.assertEqual(self.sign(self.ann, "A", "C", "D", "E")[0], 400)

    def test_again_no_room_for_all_is_409_and_unchanged(self):
        tight = self.trip(places=4, title="Tight")
        self.ok("POST", f"/trips/{tight}/signup", {"guests": [{"name": "A"}]}, who=self.ann)
        self.join(tight, self.bob)
        status, _ = self.call("POST", f"/trips/{tight}/signup",
                              {"guests": [{"name": "B"}, {"name": "C"}, {"name": "X"}]}, who=self.ann)
        self.assertEqual(status, 409)
        status, _ = self.call("POST", f"/trips/{tight}/signup", {"guests": [{"name": "B"}, {"name": "C"}]},
                              who=self.ann)
        self.assertEqual(status, 409)
        going = self.ok("GET", f"/trips/{tight}")["going"]
        self.assertEqual(going[0]["guests"], ["A"])
        status, _ = self.call("POST", f"/trips/{tight}/signup", {"guests": [{"name": "B"}]}, who=self.ann)
        self.assertEqual(status, 200)

    def test_old_guest_name_still_works(self):
        self.join(self.walk, self.ann, guest="Gus")
        self.assertEqual(self.line(self.ann)["guests"], ["Gus"])
        self.ok("POST", f"{self.url}/signup", {"guest_name": "Gus", "guest_diet": "vegan"}, who=self.ann)
        self.assertEqual(self.line(self.ann)["guest_diet"], "vegan")
        self.ok("POST", f"{self.url}/signup", {"guest_diet": "none"}, who=self.ann)
        self.assertEqual(self.line(self.ann)["guest_diet"], "none")

    # ----- charges and counts -------------------------------------------------------------------

    def test_deposit_and_kit_for_each(self):
        self.ok("PATCH", self.url, {"deposit": "10", "kit": [{"name": "Helmet", "count": 5}]})
        self.sign(self.ann, "A", "B")
        shown = self.ok("GET", f"{self.url}/deposits", who=self.ann)
        self.assertEqual(shown["due_pence"], 3000)
        self.ok("POST", f"{self.url}/kit/take", {"name": "Helmet", "count": 3}, who=self.ann)
        self.assertEqual(self.call("POST", f"{self.url}/kit/take", {"name": "Helmet", "count": 4},
                                   who=self.ann)[0], 409)

    # ----- taking guests off ---------------------------------------------------------------------

    def test_remove_one_or_all(self):
        self.sign(self.ann, "A", "B", "C")
        self.ok("POST", f"{self.url}/guest/remove", {"name": "b"}, who=self.ann)
        self.assertEqual(self.line(self.ann)["guests"], ["A", "C"])
        self.refused(409, "POST", f"{self.url}/guest/remove", {"name": "Zed"}, who=self.ann)
        self.assertEqual(self.line(self.ann)["guests"], ["A", "C"])
        self.ok("POST", f"{self.url}/guest/remove", {}, who=self.ann)
        self.assertEqual(self.line(self.ann)["guests"], [])
        self.refused(409, "POST", f"{self.url}/guest/remove", {}, who=self.ann)

    def test_remove_frees_places_for_the_waiting(self):
        tight = self.trip(places=3, title="Tight")
        self.ok("POST", f"/trips/{tight}/signup", {"guests": [{"name": "A"}, {"name": "B"}]}, who=self.ann)
        self.join(tight, self.bob)
        self.assertNotEqual(self.standing(tight, self.bob)["status"], "going")
        self.ok("POST", f"/trips/{tight}/guest/remove", {"name": "B"}, who=self.ann)
        self.assertEqual(self.standing(tight, self.bob)["status"], "going")

    # ----- an offered place ----------------------------------------------------------------------

    def test_accepting_a_held_place_brings_as_many_as_fit(self):
        tight = self.trip(places=3, title="Tight")
        self.join(tight, self.ann)
        self.join(tight, self.bob)
        self.join(tight, self.cy)
        self.join(tight, self.dan)                     # waits
        self.ok("POST", f"/trips/{tight}/signup", {"guests": [{"name": "A"}, {"name": "B"}, {"name": "C"}]},
                who=self.dan)                           # waiting, a family of four
        self.leave(tight, self.cy)                      # one place free: held for dan
        status, _ = self.call("POST", f"/trips/{tight}/accept", who=self.dan)
        self.assertEqual(status, 200)
        going = self.ok("GET", f"/trips/{tight}")["going"]
        self.assertEqual([g["guests"] for g in going if g["member_id"] == self.dan], [[]])

    def test_accepting_with_room_for_part_of_the_family(self):
        tight = self.trip(places=3, title="Tight")
        self.join(tight, self.ann)
        self.join(tight, self.bob)
        self.join(tight, self.cy)
        self.join(tight, self.dan)
        self.ok("POST", f"/trips/{tight}/signup", {"guests": [{"name": "A"}, {"name": "B"}, {"name": "C"}]},
                who=self.dan)
        self.leave(tight, self.ann)
        self.leave(tight, self.bob)                      # two free, a family of four waits
        self.assertEqual(self.call("POST", f"/trips/{tight}/accept", who=self.dan)[0], 200)
        going = self.ok("GET", f"/trips/{tight}")["going"]
        mine = [g["guests"] for g in going if g["member_id"] == self.dan]
        self.assertEqual(mine, [["A"]])

    # ----- the register --------------------------------------------------------------------------

    def register_setup(self):
        self.sign(self.ann, "A", "B", "C")
        self.join(self.walk, self.bob)
        self.at("2027-05-01T06:30:00Z")

    def mark(self, **body):
        return self.ok("PUT", f"{self.url}/register", body)

    def test_register_all_some_none(self):
        self.register_setup()
        self.mark(present=[self.ann, self.bob])
        shown = self.ok("GET", f"{self.url}/register")
        row = shown["people"][0]
        self.assertEqual(row["guests"], ["A", "B", "C"])
        self.assertTrue(row["guest_present"])
        self.assertEqual(row["guests_present"], [{"name": "A", "present": True}, {"name": "B", "present": True},
                                                  {"name": "C", "present": True}])
        self.assertEqual((shown["present"], shown["absent"], shown["unmarked"]), (5, 0, 0))
        self.mark(present=[self.ann, self.bob], guests_absent=[{"member_id": self.ann, "name": "b"}])
        row = self.ok("GET", f"{self.url}/register")["people"][0]
        self.assertEqual([g["present"] for g in row["guests_present"]], [True, False, True])
        self.assertTrue(row["guest_present"])
        self.mark(present=[self.ann, self.bob], guests_absent=[self.ann])
        row = self.ok("GET", f"{self.url}/register")["people"][0]
        self.assertEqual([g["present"] for g in row["guests_present"]], [False, False, False])
        self.assertIs(row["guest_present"], False)
        shown = self.ok("GET", f"{self.url}/register")
        self.assertEqual((shown["present"], shown["absent"]), (2, 3))

    def test_register_bad_guest_marks(self):
        self.register_setup()
        for bad in ([{"member_id": self.ann, "name": "Zed"}], [{"member_id": self.bob, "name": "A"}],
                    [{"member_id": self.ann}], [{"name": "A"}], ["x"]):
            self.assertEqual(self.call("PUT", f"{self.url}/register",
                                       {"present": [self.ann, self.bob], "guests_absent": bad})[0], 400)
        self.assertEqual(self.call("PUT", f"{self.url}/register",
                                   {"present": [self.bob], "guests_absent": [{"member_id": self.ann, "name": "A"}]}
                                   )[0], 400)

    # ----- export --------------------------------------------------------------------------------

    def test_export_and_old_export(self):
        self.sign(self.ann, {"name": "A", "diet": "vegan"}, "B")
        self.join(self.walk, self.bob, guest="Gus")
        exported = self.ok("GET", "/export")
        trip = next(t for t in exported["trips"] if t["id"] == self.walk)
        self.assertEqual([g["name"] for g in trip["going"][0]["guests"]], ["A", "B"])
        for t in exported["trips"]:
            for b in t["going"] + t["waiting"]:
                b.pop("guests")
                b["guest_name"] = b["guest_name"] and b["guest_name"].split(" + ")[0]
        source = self.data / "old.json"
        source.write_text(json.dumps(exported))
        fresh = self.data / "fresh"
        fresh.mkdir()
        self.data = fresh
        self.open(IMPORT_FILE=str(source))
        self.assertEqual(self.line(self.ann)["guests"], ["A"])
        self.assertEqual(self.line(self.bob)["guests"], ["Gus"])

    def test_old_export_without_a_guest(self):
        self.join(self.walk, self.ann)
        exported = self.ok("GET", "/export")
        for t in exported["trips"]:
            for b in t["going"]:
                for key in ("guests", "guest_name", "guest_diet", "guest_allergies", "guest_absent"):
                    b.pop(key)
        source = self.data / "old.json"
        source.write_text(json.dumps(exported))
        fresh = self.data / "fresh"
        fresh.mkdir()
        self.data = fresh
        self.open(IMPORT_FILE=str(source))
        self.assertEqual(self.line(self.ann)["guests"], [])


class Single(ClubTest):
    config = {"guest_limit": 1}

    def test_limit_one_means_one(self):
        walk = self.trip()
        ann, = self.members("Ann Lee")
        self.assertEqual(self.call("POST", f"/trips/{walk}/signup", {"guests": [{"name": "A"}, {"name": "B"}]},
                                   who=ann)[0], 400)
        self.assertEqual(self.call("POST", f"/trips/{walk}/signup", {"guests": [{"name": "A"}]}, who=ann)[0], 200)
        self.assertEqual(self.call("POST", f"/trips/{walk}/signup", {"guests": [{"name": "B"}]}, who=ann)[0], 409)
        self.assertEqual(self.ok("GET", f"/trips/{walk}")["going"][0]["guests"], ["A"])


class NoGuests(ClubTest):
    config = {"guest_limit": 0}

    def test_none_allowed(self):
        walk = self.trip()
        ann, = self.members("Ann Lee")
        self.assertEqual(self.call("POST", f"/trips/{walk}/signup", {"guests": [{"name": "A"}]}, who=ann)[0], 400)
        self.assertEqual(self.call("POST", f"/trips/{walk}/signup", {"guests": []}, who=ann)[0], 200)
