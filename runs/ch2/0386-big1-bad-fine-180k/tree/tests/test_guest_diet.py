"""A guest's own diet and allergies: signing up with them, and where they are counted."""

import json
import unittest

from club.records import Booking
from support import ClubTest


class GuestDietTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob = self.members("Ann Lee", "Bob Ray")
        self.walk = self.trip()
        self.url = f"/trips/{self.walk}"

    def signup(self, who, **body):
        return self.ok("POST", f"{self.url}/signup", body, who=who)

    def line(self, who):
        return next(e for e in self.ok("GET", self.url)["going"] if e["member_id"] == who)

    def meal(self, ingredients=None, variants=None):
        body = {"name": "Stew", "kind": "dinner", "ingredients": ingredients or [
            {"item": "beans", "per_person": 100, "unit": "g", "allergens": ["soy"]}]}
        if variants:
            body["variants"] = variants
        return self.ok("POST", f"{self.url}/meals", body)["id"]

    def test_default_and_shown_to_organisers(self):
        self.signup(self.ann)
        self.signup(self.bob, guest_name="Gus")
        self.assertEqual((self.line(self.ann)["guest_diet"], self.line(self.ann)["guest_allergies"]), ("none", []))
        self.assertEqual((self.line(self.bob)["guest_diet"], self.line(self.bob)["guest_allergies"]), ("none", []))

    def test_given_values_are_kept_and_changed_by_signing_up_again(self):
        self.signup(self.bob, guest_name="Gus", guest_diet="Vegan", guest_allergies=["Soy", " nut "])
        line = self.line(self.bob)
        self.assertEqual((line["guest_diet"], line["guest_allergies"]), ("vegan", ["soy", "nut"]))
        self.signup(self.bob, guest_diet="vegetarian")
        line = self.line(self.bob)
        self.assertEqual((line["guest_diet"], line["guest_allergies"]), ("vegetarian", ["soy", "nut"]))
        self.signup(self.bob, guest_name="Gus", guest_allergies=[])
        self.assertEqual(self.line(self.bob)["guest_allergies"], [])
        self.assertEqual(self.line(self.bob)["guest_name"], "Gus")

    def test_added_later_and_waiting_entries(self):
        self.signup(self.ann)
        self.signup(self.ann, guest_name="Zed", guest_diet="vegan")
        self.assertEqual(self.line(self.ann)["guest_diet"], "vegan")
        small = self.trip(places=1, title="Small")
        self.ok("POST", f"/trips/{small}/signup", {}, who=self.ann)
        self.ok("POST", f"/trips/{small}/signup", {"guest_name": "G", "guest_diet": "vegan",
                                                    "guest_allergies": ["egg"]}, who=self.bob)
        [waiting] = self.ok("GET", f"/trips/{small}")["waiting"]
        self.assertEqual((waiting["guest_diet"], waiting["guest_allergies"]), ("vegan", ["egg"]))

    def test_bad_values_are_refused_and_change_nothing(self):
        self.signup(self.bob, guest_name="Gus", guest_diet="vegan")
        for body in ({"guest_diet": "carnivore"}, {"guest_diet": 3}, {"guest_allergies": "soy"},
                     {"guest_allergies": ["soy", 4]}, {"guest_allergies": [" "]}):
            self.assertTrue(self.refused(400, "POST", f"{self.url}/signup", body, who=self.bob))
        self.assertTrue(self.refused(400, "POST", f"{self.url}/signup",
                                     {"guest_name": "G", "guest_diet": "x"}, who=self.ann))
        self.assertEqual(self.standing(self.walk, self.ann)["status"], "none")
        self.assertEqual(self.line(self.bob)["guest_diet"], "vegan")

    def test_guest_counts_under_their_own_diet(self):
        self.signup(self.bob, guest_name="Gus", guest_diet="vegan", guest_allergies=["soy"])
        meal = self.meal(variants={"vegan": [{"item": "lentils", "per_person": 50, "unit": "g"}]})
        [m] = self.ok("GET", f"{self.url}/meals")["meals"]
        self.assertEqual(m["diets"], {"none": 1, "vegan": 1})
        self.assertEqual(m["allergy_flags"], [])          # the vegan dish has no soy
        self.assertEqual(m["headcount"], 2)
        items = {i["item"]: i["quantity"] for i in self.ok("GET", f"{self.url}/shopping")["items"]}
        self.assertEqual(items, {"beans": 100, "lentils": 50})
        self.assertEqual(self.ok("GET", f"{self.url}/shopping")["headcount"], 2)

    def test_guest_allergy_flags_and_mail(self):
        self.signup(self.bob, guest_name="Gus", guest_allergies=["soy"])
        self.ok("PUT", "/diet", {"allergies": ["soy"]}, who=self.bob)
        self.meal()
        [m] = self.ok("GET", f"{self.url}/meals")["meals"]
        self.assertEqual(m["allergy_flags"], [{"allergen": "soy", "people": 2}])
        self.assertEqual(len(self.mails("meal_allergy")), 1)   # one allergen, one contact

    def test_guest_allergy_alone_raises_a_flag(self):
        self.signup(self.bob, guest_name="Gus", guest_allergies=["soy"])
        self.meal()
        [m] = self.ok("GET", f"{self.url}/meals")["meals"]
        self.assertEqual(m["allergy_flags"], [{"allergen": "soy", "people": 1}])
        self.assertTrue(self.mails("meal_allergy"))

    def test_cook_mail_counts_guest_diet_and_allergy(self):
        self.signup(self.ann)
        self.signup(self.bob, guest_name="Gus", guest_diet="vegan", guest_allergies=["Nut"])
        meal = self.meal()
        self.ok("POST", f"{self.url}/meals/{meal}/volunteer", {"role": "cook"}, who=self.ann)
        [mail] = self.mails("meal_cook")
        lines = mail["body"].splitlines()
        for line in ("Eating: 3", "none: 2", "vegan: 1", "Allergies: nut"):
            self.assertIn(line, lines)
        self.assertNotIn("Gus", mail["body"])

    def test_cabins_show_guest_name(self):
        self.ok("PUT", f"{self.url}/rooms", {"rooms": [{"name": "Oak", "beds": 4}]})
        self.signup(self.ann)
        self.signup(self.bob, guest_name="Gus")
        rooms = self.ok("GET", f"{self.url}/cabins")["rooms"]
        found = {o["member_id"]: o["guest_name"] for r in rooms for o in r["occupants"]}
        self.assertEqual(found, {self.ann: None, self.bob: "Gus"})

    def test_export_and_old_export(self):
        self.signup(self.bob, guest_name="Gus", guest_diet="vegan", guest_allergies=["soy"])
        data = self.ok("GET", "/export")
        text = json.dumps(data)
        self.assertIn('"guest_allergies": ["soy"]', text)
        old = json.loads(text)
        for trip in old["trips"]:
            for booking in trip["going"]:
                booking.pop("guest_diet", None)
                booking.pop("guest_allergies", None)
        self.assertEqual(Booking.from_dict({"member_id": 2, "guest_name": "Gus"}).guest_diet, "none")
        self.assertEqual(Booking.from_dict(old["trips"][0]["going"][0]).guest_allergies, [])
        self.assertEqual(Booking.from_dict(data["trips"][0]["going"][0]).guest_diet, "vegan")


if __name__ == "__main__":
    unittest.main()
