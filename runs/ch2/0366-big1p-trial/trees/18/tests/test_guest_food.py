import json
import unittest

from tests.support import ClubTest


class GuestFoodTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob = self.members("Ann Lee", "Bob Ray")
        self.walk = self.trip()

    def signup(self, who, **body):
        return self.ok("POST", f"/trips/{self.walk}/signup", body, who=who)

    def meal(self):
        nuts = {"item": "nuts", "per_person": 100, "unit": "g", "allergens": ["nuts"]}
        oats = {"item": "oats", "per_person": 50, "unit": "g"}
        self.ok("POST", f"/trips/{self.walk}/meals",
                {"name": "Porridge", "kind": "breakfast", "ingredients": [nuts], "variants": {"vegan": [oats]}})

    def shown(self):
        return self.ok("GET", f"/trips/{self.walk}/meals")["meals"][0]

    def line(self):
        return self.ok("GET", f"/trips/{self.walk}")["going"][0]

    def test_guest_counts_under_own_diet_and_can_change(self):
        self.meal()
        self.signup(self.ann, guest_name="Gil", guest_diet="vegan")
        self.assertEqual(self.shown()["diets"], {"none": 1, "vegan": 1})
        items = self.ok("GET", f"/trips/{self.walk}/shopping")["items"]
        self.assertEqual({i["item"]: i["quantity"] for i in items if i["item"] in ("nuts", "oats")},
                         {"nuts": 100, "oats": 50})
        self.signup(self.ann, guest_diet="none", guest_allergies=[" Nuts "])
        self.assertEqual(self.line()["guest_allergies"], ["nuts"])
        self.assertEqual(self.shown()["allergy_flags"], [{"allergen": "nuts", "people": 1}])
        self.assertTrue(self.mails("meal_allergy"))
        self.signup(self.ann, guest_name="Gil")  # nothing given: nothing changes
        self.assertEqual(self.line()["guest_allergies"], ["nuts"])

    def test_member_and_guest_are_two_people_with_an_allergy(self):
        self.meal()
        self.ok("PUT", "/diet", {"allergies": ["nuts"]}, who=self.ann)
        self.signup(self.ann, guest_name="Gil", guest_allergies=["nuts"])
        self.assertEqual(self.shown()["allergy_flags"], [{"allergen": "nuts", "people": 2}])

    def test_defaults_and_bad_values(self):
        for body in ({"guest_diet": "carnivore"}, {"guest_diet": None}, {"guest_allergies": "nuts"}):
            self.refused(400, "POST", f"/trips/{self.walk}/signup", {"guest_name": "Gil", **body}, who=self.ann)
        self.signup(self.ann)
        self.assertEqual((self.line()["guest_diet"], self.line()["guest_allergies"]), ("none", []))

    def test_rooms_show_the_guest(self):
        self.ok("PUT", f"/trips/{self.walk}/rooms", {"rooms": [{"name": "A", "beds": 4}]})
        self.signup(self.ann, guest_name="Gil")
        self.signup(self.bob)
        room = self.ok("GET", f"/trips/{self.walk}/cabins")["rooms"][0]
        self.assertEqual([o["guest_name"] for o in room["occupants"]], ["Gil", None])

    def test_export_loads_with_and_without_the_new_fields(self):
        self.signup(self.ann, guest_name="Gil", guest_diet="vegan", guest_allergies=["nuts"])
        export = self.ok("GET", "/export")
        for old, expected in ((False, ("vegan", ["nuts"])), (True, ("none", []))):
            if old:
                booking = export["trips"][0]["going"][0]
                del booking["guest_diet"], booking["guest_allergies"]
            path = self.data / "import.json"
            path.write_text(json.dumps(export))
            (self.data / "club.json").unlink(missing_ok=True)
            for saved in self.data.glob("*.json"):
                if saved.name not in ("import.json", "config.json"):
                    saved.unlink()
            self.open(IMPORT_FILE=str(path))
            self.assertEqual((self.line()["guest_diet"], self.line()["guest_allergies"]), expected)


if __name__ == "__main__":
    unittest.main()
