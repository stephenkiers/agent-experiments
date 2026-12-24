"""What a member's guest eats, and the cabin and export views that show it."""

import json

from support import ClubTest


class GuestDietTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob = self.members("Ann", "Bob")
        self.walk = self.trip()
        self.url = f"/trips/{self.walk}"
        self.meal = self.ok("POST", f"{self.url}/meals", {"name": "Stew", "kind": "dinner", "ingredients": [
            {"item": "beef", "per_person": 100, "unit": "g", "allergens": ["Beef"]}],
            "variants": {"vegan": [{"item": "beans", "per_person": 80, "unit": "g", "allergens": ["soy"]}]}})["id"]

    def signup(self, who, **body):
        return self.ok("POST", f"{self.url}/signup", body, who=who)

    def meals(self):
        return self.ok("GET", f"{self.url}/meals")["meals"][0]

    def test_guest_counts_under_own_diet_and_allergies_flag(self):
        self.signup(self.ann, guest_name="Gus", guest_diet="Vegan", guest_allergies=["Soy", "soy"])
        meal = self.meals()
        self.assertEqual(meal["diets"], {"none": 1, "vegan": 1})
        self.assertEqual(meal["allergy_flags"], [{"allergen": "soy", "people": 1}])
        items = {i["item"]: i["quantity"] for i in self.ok("GET", f"{self.url}/shopping")["items"]}
        self.assertEqual(items, {"beef": 100, "beans": 100})  # 80 g rounded up

    def test_member_and_guest_with_same_allergy_are_two_people(self):
        self.ok("PUT", "/diet", {"allergies": ["beef"]}, who=self.ann)
        self.signup(self.ann, guest_name="Gus", guest_allergies=["beef"])
        self.assertEqual(self.meals()["allergy_flags"], [{"allergen": "beef", "people": 2}])
        self.assertTrue(self.mails("meal_allergy"))

    def test_default_guest_is_none(self):
        self.signup(self.ann, guest_name="Gus")
        self.assertEqual(self.meals()["diets"], {"none": 2})
        line = self.ok("GET", f"/trips/{self.walk}")["going"][0]
        self.assertEqual((line["guest_diet"], line["guest_allergies"]), ("none", []))

    def test_cook_mail_counts_guest_diet(self):
        self.signup(self.ann, guest_name="Gus", guest_diet="vegan", guest_allergies=["nuts"])
        self.ok("POST", f"{self.url}/meals/{self.meal}/volunteer", {"role": "cook"}, who=self.ann)
        lines = self.mails("meal_cook")[-1]["body"].splitlines()
        for line in ("none: 1", "vegan: 1", "Allergies: nuts"):
            self.assertIn(line, lines)

    def test_bad_values_refused_and_nothing_booked(self):
        for body in ({"guest_diet": "carnivore"}, {"guest_diet": 3}, {"guest_allergies": "nuts"},
                     {"guest_allergies": [1]}):
            status, reply = self.call("POST", f"{self.url}/signup", {"guest_name": "Gus", **body}, who=self.ann)
            self.assertEqual(status, 400)
            self.assertIn("message", reply)
        self.assertEqual(self.standing(self.walk, self.ann)["status"], "none")

    def test_signing_up_again_changes_them(self):
        self.signup(self.ann, guest_name="Gus", guest_diet="vegan")
        self.signup(self.ann, guest_allergies=["Egg"])
        line = self.ok("GET", self.url)["going"][0]
        self.assertEqual((line["guest_diet"], line["guest_allergies"]), ("vegan", ["egg"]))
        self.signup(self.ann, guest_name="Gus", guest_diet="vegetarian")
        line = self.ok("GET", self.url)["going"][0]
        self.assertEqual((line["guest_diet"], line["guest_allergies"]), ("vegetarian", ["egg"]))

    def test_diet_without_a_guest_is_refused(self):
        self.signup(self.ann)
        self.refused(400, "POST", f"{self.url}/signup", {"guest_diet": "vegan"}, who=self.ann)

    def test_adding_a_guest_later_takes_their_diet(self):
        self.signup(self.ann)
        self.signup(self.ann, guest_name="Gus", guest_diet="vegan")
        self.assertEqual(self.meals()["diets"], {"none": 1, "vegan": 1})

    def test_cabins_show_guest_name(self):
        self.signup(self.ann, guest_name="Gus")
        self.signup(self.bob)
        self.ok("PUT", f"{self.url}/rooms", {"rooms": [{"name": "Oak", "beds": 4}]})
        rooms = self.ok("GET", f"{self.url}/cabins")["rooms"]
        guests = {o["member_id"]: o["guest_name"] for o in rooms[0]["occupants"]}
        self.assertEqual(guests, {self.ann: "Gus", self.bob: None})

    def test_export_roundtrip_and_old_export(self):
        self.signup(self.ann, guest_name="Gus", guest_diet="vegan", guest_allergies=["soy"])
        data = self.ok("GET", "/export")
        booking = data["trips"][0]["going"][0]
        self.assertEqual((booking["guest_diet"], booking["guest_allergies"]), ("vegan", ["soy"]))
        for b in data["trips"][0]["going"]:
            del b["guest_diet"], b["guest_allergies"]
        source = self.data / "old.json"
        source.write_text(json.dumps(data))
        fresh = self.data / "fresh"
        fresh.mkdir()
        self.data = fresh
        self.open(IMPORT_FILE=str(source))
        self.assertEqual(self.meals()["diets"], {"none": 2})
