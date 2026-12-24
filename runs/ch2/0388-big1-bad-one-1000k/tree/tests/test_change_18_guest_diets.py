"""Change 18: what guests eat, and where they sleep."""

import json

from support import ClubTest


def food(item, per_person, unit="g", allergens=()):
    return {"item": item, "per_person": per_person, "unit": unit, "allergens": list(allergens)}


class GuestDietTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob = self.members("Ann Lee", "Bob Ray")
        self.walk = self.trip()
        self.url = f"/trips/{self.walk}"

    def signup(self, who, **body):
        return self.ok("POST", f"{self.url}/signup", body, who=who)

    def guest_lines(self):
        return {line["member_id"]: (line["guest_name"], line["guest_diet"], line["guest_allergies"])
                for line in self.ok("GET", self.url)["going"]}

    def test_a_guest_eats_as_none_without_saying(self):
        self.signup(self.ann, guest_name="Gus")
        self.signup(self.bob)
        self.assertEqual(self.guest_lines(), {self.ann: ("Gus", "none", []), self.bob: (None, "none", [])})

    def test_diet_and_allergies_are_kept_and_cleaned(self):
        self.signup(self.ann, guest_name="Gus", guest_diet="Vegan", guest_allergies=["Peanut", "peanut ", "Soy"])
        self.assertEqual(self.guest_lines()[self.ann], ("Gus", "vegan", ["peanut", "soy"]))

    def test_signing_up_again_changes_them(self):
        self.signup(self.ann, guest_name="Gus", guest_diet="vegan")
        self.signup(self.ann, guest_name="Gus", guest_allergies=["nuts"])
        self.assertEqual(self.guest_lines()[self.ann], ("Gus", "vegan", ["nuts"]))
        self.signup(self.ann, guest_diet="vegetarian", guest_allergies=[])
        self.assertEqual(self.guest_lines()[self.ann], ("Gus", "vegetarian", []))
        self.signup(self.ann)                                  # saying nothing changes nothing
        self.assertEqual(self.guest_lines()[self.ann], ("Gus", "vegetarian", []))

    def test_a_guest_added_later_can_come_with_a_diet(self):
        self.signup(self.ann)
        self.signup(self.ann, guest_name="Gus", guest_diet="vegan")
        self.assertEqual(self.guest_lines()[self.ann], ("Gus", "vegan", []))

    def test_bad_values_are_refused_and_change_nothing(self):
        self.signup(self.ann, guest_name="Gus", guest_diet="vegan")
        for body in [{"guest_diet": "carnivore"}, {"guest_diet": 5}, {"guest_diet": ["vegan"]},
                     {"guest_allergies": "nuts"}, {"guest_allergies": [1]}, {"guest_allergies": {"a": 1}}]:
            with self.subTest(body=body):
                self.refused(400, "POST", f"{self.url}/signup", {"guest_name": "Gus", **body}, who=self.ann)
                self.refused(400, "POST", f"{self.url}/signup", {"guest_name": "Zed", **body}, who=self.bob)
        self.assertEqual(self.guest_lines(), {self.ann: ("Gus", "vegan", [])})

    def test_guests_count_under_their_own_diet(self):
        self.ok("PUT", "/diet", {"diet": "vegetarian"}, who=self.ann)
        self.signup(self.ann, guest_name="Gus", guest_diet="vegan", guest_allergies=["peanut"])
        self.signup(self.bob)
        meal = self.ok("POST", f"{self.url}/meals", {"name": "Stew", "kind": "dinner", "ingredients": [
            food("beef", 100), food("satay", 10, allergens=["peanut"])],
            "variants": {"vegan": [food("beans", 80)]}})["id"]
        view = self.ok("GET", f"{self.url}/meals")["meals"][0]
        self.assertEqual((view["headcount"], view["diets"]), (3, {"vegetarian": 1, "vegan": 1, "none": 1}))
        self.assertEqual(view["allergy_flags"], [])             # the vegan variant has no peanut
        items = {line["item"]: line["quantity"] for line in self.ok("GET", f"{self.url}/shopping")["items"]}
        self.assertEqual(items, {"beans": 200, "beef": 100, "satay": 50})     # the vegetarian and the vegan guest eat beans; Bob, beef+satay (rounded up)

    def test_a_guests_allergy_raises_flags_and_mail(self):
        self.signup(self.ann, guest_name="Gus", guest_allergies=["Peanut"])
        meal = self.ok("POST", f"{self.url}/meals", {"name": "Stew", "kind": "dinner", "ingredients": [
            food("satay", 10, allergens=["peanut"])]})["id"]
        view = self.ok("GET", f"{self.url}/meals")["meals"][0]
        self.assertEqual(view["allergy_flags"], [{"allergen": "peanut", "people": 1}])
        self.assertEqual(len(self.mails("meal_allergy")), 1)

    def test_the_cook_brief_counts_guests_by_diet(self):
        self.signup(self.ann, guest_name="Gus", guest_diet="vegan", guest_allergies=["soy"])
        meal = self.ok("POST", f"{self.url}/meals", {"name": "Stew", "kind": "dinner"})["id"]
        self.ok("PATCH", f"{self.url}/meals/{meal}", {"cook": self.ann})
        self.ok("POST", f"{self.url}/meals/{meal}/brief")
        lines = self.mails("meal_cook")[0]["body"].split("\n")
        for line in ("Eating: 2", "none: 1", "vegan: 1", "Allergies: soy"):
            self.assertIn(line, lines)

    def test_a_place_taken_without_the_guest_drops_the_guests_needs(self):
        walk = self.trip(places=2)
        self.join(walk, self.bob)                                  # one place left, and a pair wants two
        self.ok("POST", f"/trips/{walk}/signup", {"guest_name": "Gus", "guest_diet": "vegan"}, who=self.ann)
        self.assertEqual(self.standing(walk, self.ann)["status"], "offered")
        self.ok("POST", f"/trips/{walk}/accept", who=self.ann)
        going = {l["member_id"]: l for l in self.ok("GET", f"/trips/{walk}")["going"]}
        self.assertEqual((going[self.ann]["guest_name"], going[self.ann]["guest_diet"],
                          going[self.ann]["guest_allergies"]), (None, "none", []))

    def test_organisers_see_guest_names_in_the_rooms_and_members_do_not_see_diets(self):
        self.ok("PUT", f"{self.url}/rooms", {"rooms": [{"name": "Oak", "beds": 4}]})
        self.signup(self.ann, guest_name="Gus", guest_diet="vegan")
        self.signup(self.bob)
        occupants = {o["member_id"]: o["guest_name"] for o in self.ok("GET", f"{self.url}/cabins")["rooms"][0]["occupants"]}
        self.assertEqual(occupants, {self.ann: "Gus", self.bob: None})
        text = json.dumps(self.ok("GET", self.url, who=self.bob))
        self.assertNotIn("vegan", text)

    def test_export_carries_them_and_old_exports_load(self):
        self.signup(self.ann, guest_name="Gus", guest_diet="vegan", guest_allergies=["soy"])
        data = self.ok("GET", "/export")
        booking = data["trips"][0]["going"][0]
        self.assertEqual((booking["guest_diet"], booking["guest_allergies"]), ("vegan", ["soy"]))
        del booking["guest_diet"], booking["guest_allergies"]
        source = self.data / "old.json"
        source.write_text(json.dumps(data))
        fresh = self.data / "fresh"
        fresh.mkdir()
        self.data = fresh
        self.set_time("2027-04-01T12:00:00Z")
        self.open(IMPORT_FILE=str(source))
        self.assertEqual(self.guest_lines()[self.ann], ("Gus", "none", []))
