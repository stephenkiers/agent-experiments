"""What guests eat, and where they sleep."""

import json
import unittest

from support import ClubTest


class GuestDietTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob = self.members("Ann Lee", "Bob Ray")
        self.walk = self.trip()
        self.url = f"/trips/{self.walk}"
        self.meal = self.ok("POST", f"{self.url}/meals", {
            "name": "Stew", "kind": "dinner",
            "ingredients": [{"item": "beef", "per_person": 100, "unit": "g", "allergens": ["peanut"]}],
            "variants": {"vegan": [{"item": "beans", "per_person": 80, "unit": "g"}]}})["id"]

    def sign(self, who, **body):
        return self.ok("POST", f"{self.url}/signup", body, who=who)

    def meal_view(self):
        return self.ok("GET", f"{self.url}/meals")["meals"][0]

    def test_default_guest_eats_as_none(self):
        self.sign(self.ann, guest_name="Gus")
        self.assertEqual(self.meal_view()["diets"], {"none": 2})
        entry = self.ok("GET", self.url)["going"][0]
        self.assertEqual((entry["guest_diet"], entry["guest_allergies"]), ("none", []))
        self.sign(self.bob)
        self.assertEqual(self.ok("GET", self.url)["going"][1]["guest_diet"], "none")

    def test_guest_counts_under_own_diet_in_meals_shopping_and_mail(self):
        self.sign(self.ann, guest_name="Gus", guest_diet=" Vegan ", guest_allergies=["Peanut", "soy", "peanut"])
        view = self.meal_view()
        self.assertEqual(view["diets"], {"none": 1, "vegan": 1})
        self.assertEqual(view["allergy_flags"], [])  # the vegan dish has no peanut
        items = {l["item"]: l["quantity"] for l in self.ok("GET", f"{self.url}/shopping")["items"]}
        self.assertEqual(items, {"beef": 100, "beans": 100})  # each rounded up to a 100 g step
        self.ok("PATCH", f"{self.url}/meals/{self.meal}", {"cook": self.ann})
        self.ok("POST", f"{self.url}/meals/{self.meal}/brief")
        body = self.mails("meal_cook")[-1]["body"]
        self.assertIn("vegan: 1", body)
        self.assertIn("none: 1", body)
        self.assertIn("Allergies: peanut, soy", body)
        self.assertNotIn("Gus", body)
        entry = self.ok("GET", self.url)["going"][0]
        self.assertEqual((entry["guest_diet"], entry["guest_allergies"]), ("vegan", ["peanut", "soy"]))

    def test_guest_allergy_raises_a_flag_and_a_mail(self):
        self.sign(self.ann, guest_name="Gus", guest_allergies=["peanut"])
        self.assertEqual(self.meal_view()["allergy_flags"], [{"allergen": "peanut", "people": 1}])
        self.assertEqual(self.mailed("meal_allergy"), ["boss"])

    def test_signing_up_again_changes_them_and_leaves_omitted_ones(self):
        self.sign(self.ann, guest_name="Gus", guest_diet="vegetarian", guest_allergies=["nuts"])
        self.sign(self.ann, guest_diet="vegan")
        entry = self.ok("GET", self.url)["going"][0]
        self.assertEqual((entry["guest_diet"], entry["guest_allergies"]), ("vegan", ["nuts"]))
        self.sign(self.ann, guest_allergies=[])
        self.assertEqual(self.ok("GET", self.url)["going"][0]["guest_allergies"], [])

    def test_bad_values(self):
        for body in ({"guest_diet": "carnivore"}, {"guest_diet": 4}, {"guest_allergies": "nuts"},
                     {"guest_allergies": [1]}):
            self.refused(400, "POST", f"{self.url}/signup", {"guest_name": "Gus", **body}, who=self.ann)
        self.assertEqual(self.standing(self.walk, self.ann)["status"], "none")

    def test_waiting_entries_and_cabin_occupants(self):
        small = self.trip(places=1)
        self.join(small, self.bob)
        self.ok("POST", f"/trips/{small}/signup", {"guest_name": "Gus", "guest_diet": "vegan"}, who=self.ann)
        waiting = self.ok("GET", f"/trips/{small}")["waiting"][0]
        self.assertEqual((waiting["guest_name"], waiting["guest_diet"]), ("Gus", "vegan"))
        self.ok("PUT", f"{self.url}/rooms", {"rooms": [{"name": "Oak", "beds": 4, "accessible": False}]})
        self.sign(self.ann, guest_name="Gus")
        self.sign(self.bob)
        occupants = self.ok("GET", f"{self.url}/cabins")["rooms"][0]["occupants"]
        self.assertEqual([o["guest_name"] for o in occupants], ["Gus", None])

    def test_export_and_old_exports(self):
        self.sign(self.ann, guest_name="Gus", guest_diet="vegan", guest_allergies=["soy"])
        data = self.ok("GET", "/export")
        self.assertIn('"guest_diet": "vegan"', json.dumps(data))
        trips = data["trips"].values() if isinstance(data["trips"], dict) else data["trips"]
        for trip in trips:
            for booking in trip["going"] + trip["waiting"]:
                del booking["guest_diet"], booking["guest_allergies"], booking["guests"]
        source = self.data / "old.json"
        source.write_text(json.dumps(data))
        self.data = self.data / "fresh"
        self.data.mkdir()
        self.set_time("2027-04-01T12:00:00Z")
        self.open(IMPORT_FILE=str(source))
        entry = self.ok("GET", self.url)["going"][0]
        self.assertEqual((entry["guest_name"], entry["guest_diet"], entry["guest_allergies"]), ("Gus", "none", []))


if __name__ == "__main__":
    unittest.main()
