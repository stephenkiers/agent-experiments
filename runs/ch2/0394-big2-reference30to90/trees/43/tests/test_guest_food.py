"""What guests eat, and where they sleep."""

import json
import unittest

from support import ClubTest


class GuestFoodTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob = self.members("Ann Lee", "Bob Ray")
        self.walk = self.trip()
        self.url = f"/trips/{self.walk}"
        nuts = {"item": "Nuts", "per_person": 100, "unit": "g", "allergens": ["nuts"]}
        beans = {"item": "Beans", "per_person": 100, "unit": "g", "allergens": []}
        self.meal = self.ok("POST", f"{self.url}/meals", {"name": "Stew", "kind": "dinner", "ingredients": [nuts],
                                                          "variants": {"vegan": [beans]}})["id"]

    def sign_up(self, **body):
        return self.ok("POST", f"{self.url}/signup", body, who=self.ann)

    def line(self):
        entry = self.ok("GET", self.url)["going"][0]
        return entry["guest_name"], entry["guest_diet"], entry["guest_allergies"]

    def view(self):
        return self.ok("GET", f"{self.url}/meals")["meals"][0]

    def test_guest_counts_under_own_diet(self):
        self.sign_up(guest_name="Gus", guest_diet="Vegan", guest_allergies=["Eggs ", "eggs"])
        self.assertEqual(self.line(), ("Gus", "vegan", ["eggs"]))
        self.assertEqual(self.view()["diets"], {"none": 1, "vegan": 1})
        items = self.ok("GET", f"{self.url}/shopping")["items"]
        self.assertEqual({i["item"]: i["quantity"] for i in items}, {"beans": 100, "nuts": 100})
        self.ok("POST", f"{self.url}/meals/{self.meal}/volunteer", {"role": "cook"}, who=self.ann)
        body = self.mails("meal_cook")[-1]["body"]
        self.assertIn("vegan: 1", body)
        self.assertIn("Allergies: eggs", body)

    def test_signing_up_again_changes_them_and_raises_the_alarm(self):
        self.sign_up(guest_name="Gus")
        self.assertEqual(self.line(), ("Gus", "none", []))
        self.assertEqual(self.mails("meal_allergy"), [])
        self.sign_up(guest_allergies=["nuts"])
        self.assertEqual(self.view()["allergy_flags"], [{"allergen": "nuts", "people": 1}])
        self.assertEqual(len(self.mails("meal_allergy")), 1)
        self.sign_up()
        self.sign_up(guest_name="Gus", guest_diet="vegetarian")
        self.assertEqual(self.line(), ("Gus", "vegetarian", ["nuts"]))
        self.sign_up(guest_allergies=[])
        self.assertEqual(self.line(), ("Gus", "vegetarian", []))

    def test_member_and_guest_with_one_allergy_are_two_people(self):
        self.ok("PUT", "/diet", {"allergies": ["nuts"]}, who=self.ann)
        self.sign_up(guest_name="Gus", guest_allergies=["nuts"])
        self.assertEqual(self.view()["allergy_flags"], [{"allergen": "nuts", "people": 2}])

    def test_bad_values_change_nothing(self):
        for bad in [{"guest_diet": "carnivore"}, {"guest_diet": ""}, {"guest_diet": 3},
                    {"guest_allergies": "nuts"}, {"guest_allergies": [1]}]:
            with self.subTest(bad=bad):
                self.refused(400, "POST", f"{self.url}/signup", {"guest_name": "Gus", **bad}, who=self.ann)
        self.assertEqual(self.ok("GET", self.url)["going"], [])

    def test_no_guest_and_a_guest_left_behind(self):
        self.sign_up(guest_diet="vegan", guest_allergies=["nuts"])
        self.assertEqual(self.line(), (None, "none", []))
        small = self.trip(places=1)
        url = f"/trips/{small}"
        self.join(small, self.bob)
        self.ok("POST", f"{url}/signup", {"guest_name": "Gus", "guest_diet": "vegan"}, who=self.ann)
        self.assertEqual(self.ok("GET", url)["waiting"][0]["guest_diet"], "vegan")
        self.leave(small, self.bob)
        self.ok("POST", f"{url}/accept", who=self.ann)
        entry = self.ok("GET", url)["going"][0]
        self.assertEqual((entry["guest_name"], entry["guest_diet"], entry["guest_allergies"]), (None, "none", []))

    def test_cabins_name_the_guest(self):
        self.sign_up(guest_name="Gus")
        self.join(self.walk, self.bob)
        self.ok("PUT", f"{self.url}/rooms", {"rooms": [{"name": "Oak", "beds": 3}]})
        occupants = self.ok("GET", f"{self.url}/cabins")["rooms"][0]["occupants"]
        self.assertEqual({o["member_id"]: o["guest_name"] for o in occupants}, {self.ann: "Gus", self.bob: None})

    def test_export_carries_them_and_an_older_one_still_loads(self):
        self.sign_up(guest_name="Gus", guest_diet="vegan", guest_allergies=["eggs"])
        export = self.ok("GET", "/export")
        for old, expected in [(False, ("vegan", ["eggs"])), (True, ("none", []))]:
            if old:
                booking = export["trips"][0]["going"][0]
                del booking["guest_diet"], booking["guest_allergies"]
            path = self.data / "export.json"
            path.write_text(json.dumps(export))
            (self.data / "state.json").unlink()
            self.open(IMPORT_FILE=str(path))
            self.assertEqual(self.line(), ("Gus", *expected))


if __name__ == "__main__":
    unittest.main()
