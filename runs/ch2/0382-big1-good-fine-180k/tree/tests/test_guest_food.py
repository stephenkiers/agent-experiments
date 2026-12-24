"""What guests eat, and who is in their room."""

import json
import unittest

from support import ClubTest


class GuestFoodTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob = self.members("Ann Lee", "Bob Ray")
        self.walk = self.trip()
        self.url = f"/trips/{self.walk}"

    def signup(self, who, **body):
        return self.ok("POST", f"{self.url}/signup", body, who=who)

    def entry(self, member, key="going"):
        entries = self.ok("GET", self.url)[key]
        return next(e for e in entries if e["member_id"] == member)

    def food_of(self, member, key="going"):
        entry = self.entry(member, key)
        return entry["guest_diet"], entry["guest_allergies"]

    def meal(self, **extra):
        body = {"name": "Stew", "kind": "dinner",
                "ingredients": [{"item": "beef", "per_person": 100, "unit": "g", "allergens": ["celery"]}],
                "variants": {"vegan": [{"item": "beans", "per_person": 100, "unit": "g", "allergens": ["soy"]}]}}
        return self.ok("POST", f"{self.url}/meals", {**body, **extra})["id"]

    def view(self):
        return self.ok("GET", f"{self.url}/meals")["meals"][0]

    def test_guest_counts_under_their_own_diet(self):
        self.signup(self.ann, guest_name="Gus", guest_diet="Vegan", guest_allergies=["Soy", "soy "])
        self.meal(cook=self.ann)
        self.assertEqual(self.view()["diets"], {"none": 1, "vegan": 1})
        self.assertEqual(self.view()["allergy_flags"], [{"allergen": "soy", "people": 1}])
        self.assertEqual({line["item"]: line["quantity"] for line in self.ok("GET", f"{self.url}/shopping")["items"]},
                         {"beans": 100, "beef": 100})
        self.ok("POST", f"{self.url}/meals/1/brief")
        brief = self.mails("meal_cook")[-1]["body"]
        self.assertIn("vegan: 1", brief)
        self.assertIn("Allergies: soy", brief)
        self.assertIn("ann", self.mailed("meal_allergy"))

    def test_member_and_guest_with_one_allergy_are_two_people(self):
        self.ok("PUT", "/diet", {"allergies": ["celery"]}, who=self.ann)
        self.signup(self.ann, guest_name="Gus", guest_allergies=["celery"])
        self.meal()
        self.assertEqual(self.view()["allergy_flags"], [{"allergen": "celery", "people": 2}])

    def test_signing_up_again_changes_only_what_is_given(self):
        self.signup(self.ann, guest_name="Gus")
        self.assertEqual(self.food_of(self.ann), ("none", []))
        self.signup(self.ann, guest_diet="vegan", guest_allergies=["nuts"])
        self.signup(self.ann, guest_name="Gus")
        self.assertEqual(self.food_of(self.ann), ("vegan", ["nuts"]))
        self.signup(self.ann, guest_allergies=[])
        self.assertEqual(self.food_of(self.ann), ("vegan", []))

    def test_bad_values_change_nothing(self):
        self.signup(self.ann)
        for body in [{"guest_diet": "carnivore"}, {"guest_diet": 3}, {"guest_diet": ""},
                     {"guest_allergies": "nuts"}, {"guest_allergies": [1]}]:
            with self.subTest(body=body):
                self.refused(400, "POST", f"{self.url}/signup", {"guest_name": "Gus", **body}, who=self.ann)
                self.assertIsNone(self.entry(self.ann)["guest_name"])
        self.refused(400, "POST", f"{self.url}/signup", {"guest_allergies": ["nuts"]}, who=self.bob)
        self.assertEqual(len(self.ok("GET", self.url)["going"]), 1)

    def test_guest_left_behind_takes_their_food_with_them(self):
        walk = self.trip(places=1)
        url = f"/trips/{walk}"
        self.join(walk, self.ann)
        self.ok("POST", f"{url}/signup", {"guest_name": "Gus", "guest_diet": "vegan"}, who=self.bob)
        waiting = self.ok("GET", url)["waiting"][0]
        self.assertEqual((waiting["guest_diet"], waiting["guest_allergies"]), ("vegan", []))
        self.leave(walk, self.ann)
        self.ok("POST", f"{url}/accept", who=self.bob)
        going = self.ok("GET", url)["going"][0]
        self.assertEqual((going["guest_name"], going["guest_diet"]), (None, "none"))

    def test_rooms_name_the_guest_for_organisers(self):
        self.signup(self.ann, guest_name="Gus")
        self.signup(self.bob)
        self.ok("PUT", f"{self.url}/rooms", {"rooms": [{"name": "Oak", "beds": 4}]})
        occupants = self.ok("GET", f"{self.url}/cabins")["rooms"][0]["occupants"]
        self.assertEqual([o["guest_name"] for o in occupants], ["Gus", None])

    def test_export_carries_guest_food_and_old_exports_load(self):
        self.signup(self.ann, guest_name="Gus", guest_diet="vegan", guest_allergies=["nuts"])
        data = self.ok("GET", "/export")
        booking = data["trips"][0]["going"][0]
        self.assertEqual((booking["guest_diet"], booking["guest_allergies"]), ("vegan", ["nuts"]))
        for old in (False, True):
            with self.subTest(old=old):
                if old:
                    del booking["guest_diet"], booking["guest_allergies"]
                source = self.data / "export.json"
                source.write_text(json.dumps(data))
                self.open(DATA_DIR=str(self.data / f"fresh{old}"), IMPORT_FILE=str(source))
                loaded = self.office.record.trips[self.walk].going[0]
                self.assertEqual((loaded.guest_diet, loaded.guest_allergies),
                                 ("none", []) if old else ("vegan", ["nuts"]))


if __name__ == "__main__":
    unittest.main()
