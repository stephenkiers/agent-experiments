"""Ticket 18: what guests eat, and where they sleep."""

import json
import unittest
from tempfile import TemporaryDirectory

from club.startup import open_club
from support import HOME, ClubTest


def food(item, per_person, unit="g", allergens=()):
    return {"item": item, "per_person": per_person, "unit": unit, "allergens": list(allergens)}


class GuestDietTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob = self.members("Ann Lee", "Bob Ray")
        self.walk = self.trip()
        self.url = f"/trips/{self.walk}"

    def signup(self, who=None, **extra):
        return self.call("POST", f"{self.url}/signup", extra, who=who or self.ann)

    def meal(self, **extra):
        body = {"name": "Stew", "kind": "dinner", "ingredients": [food("Beef", 100), food("Egg", 1, "each", ["egg"])]}
        return self.ok("POST", f"{self.url}/meals", {**body, **extra})["id"]

    def guest_line(self, who=1):
        view = self.ok("GET", self.url, who=who)
        return [e for e in view["going"] + view["waiting"] if e["member_id"] == self.ann][0]

    def test_defaults_are_none_and_empty(self):
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob, guest="Gus")
        view = self.ok("GET", self.url)
        self.assertEqual([(e["guest_diet"], e["guest_allergies"]) for e in view["going"]],
                         [("none", []), ("none", [])])

    def test_signup_with_diet_and_allergies_and_change_by_signing_up_again(self):
        self.assertEqual(self.signup(guest_name="Gus", guest_diet="Vegan", guest_allergies=["Nuts", "nuts ", "Egg"])[0], 200)
        line = self.guest_line()
        self.assertEqual((line["guest_diet"], line["guest_allergies"]), ("vegan", ["nuts", "egg"]))
        self.signup(guest_diet="vegetarian")
        line = self.guest_line()
        self.assertEqual((line["guest_diet"], line["guest_allergies"]), ("vegetarian", ["nuts", "egg"]))
        self.signup(guest_allergies=[])
        line = self.guest_line()
        self.assertEqual((line["guest_diet"], line["guest_allergies"]), ("vegetarian", []))

    def test_a_guest_added_later_can_come_with_a_diet(self):
        self.join(self.walk, self.ann)
        self.signup(guest_name="Gus", guest_diet="vegan")
        self.assertEqual(self.guest_line()["guest_diet"], "vegan")

    def test_waiting_entries_show_it_and_members_do_not(self):
        self.ok("PATCH", self.url, {"places": 1})
        self.join(self.walk, self.bob)
        self.signup(guest_name="Gus", guest_diet="vegan", guest_allergies=["soy"])
        self.assertEqual(self.guest_line()["guest_diet"], "vegan")
        self.assertEqual(self.ok("GET", self.url, who=self.bob).get("waiting"), None)

    def test_bad_values_are_refused_and_change_nothing(self):
        self.signup(guest_name="Gus", guest_diet="vegan")
        for extra in ({"guest_diet": "carnivore"}, {"guest_diet": 3}, {"guest_diet": ["vegan"]},
                      {"guest_allergies": "nuts"}, {"guest_allergies": [1]}, {"guest_allergies": {"a": 1}}):
            with self.subTest(extra=extra):
                status, reply = self.signup(**extra)
                self.assertEqual(status, 400)
                self.assertTrue(reply["message"])
        self.assertEqual(self.guest_line()["guest_diet"], "vegan")
        status, _ = self.signup(who=self.bob, guest_name="Gus", guest_diet="carnivore")
        self.assertEqual(status, 400)
        self.assertEqual(self.standing(self.walk, self.bob)["status"], "none")

    def test_diet_without_a_guest_is_refused(self):
        self.assertEqual(self.signup(guest_diet="vegan")[0], 400)
        self.assertEqual(self.standing(self.walk, self.ann)["status"], "none")

    def test_meal_diets_flags_and_people_count_the_guest_as_themselves(self):
        self.signup(guest_name="Gus", guest_diet="vegan", guest_allergies=["egg"])
        self.meal(variants={"vegan": [food("Beans", 80)]})
        meal = self.ok("GET", f"{self.url}/meals")["meals"][0]
        self.assertEqual(meal["diets"], {"none": 1, "vegan": 1})
        self.assertEqual(meal["headcount"], 2)
        self.assertEqual(meal["allergy_flags"], [])      # the vegan dish has no egg
        self.assertEqual(len(meal["people"]), 1)

    def test_guest_allergy_flags_and_mail_and_count_apart_from_the_member(self):
        self.ok("PUT", "/diet", {"allergies": ["egg"]}, who=self.ann)
        self.signup(guest_name="Gus", guest_allergies=["egg"])
        self.meal()
        meal = self.ok("GET", f"{self.url}/meals")["meals"][0]
        self.assertEqual(meal["allergy_flags"], [{"allergen": "egg", "people": 2}])
        self.assertEqual(len(self.mails("meal_allergy")), 1)

    def test_a_guest_alone_raises_the_allergy_mail(self):
        self.signup(guest_name="Gus", guest_allergies=["egg"])
        self.meal()
        self.assertEqual(self.ok("GET", f"{self.url}/meals")["meals"][0]["allergy_flags"],
                         [{"allergen": "egg", "people": 1}])
        self.assertEqual(len(self.mails("meal_allergy")), 1)

    def test_shopping_gives_the_guest_their_diet_dishes(self):
        self.signup(guest_name="Gus", guest_diet="vegan")
        self.meal(variants={"vegan": [food("Beans", 80)]})
        items = {line["item"]: line["quantity"] for line in self.ok("GET", f"{self.url}/shopping")["items"]}
        self.assertEqual(items, {"beans": 100, "beef": 100, "egg": 1})

    def test_cook_brief_counts_guest_diet_and_allergies(self):
        self.signup(guest_name="Gus", guest_diet="vegan", guest_allergies=["soy"])
        meal = self.meal()
        self.ok("POST", f"{self.url}/meals/{meal}/volunteer", {"role": "cook"}, who=self.ann)
        body = self.mails("meal_cook")[0]["body"]
        self.assertIn("Eating: 2\nnone: 1\nvegan: 1\nAllergies: soy\n", body)

    def test_guest_removed_resets_the_diet(self):
        self.signup(guest_name="Gus", guest_diet="vegan")
        self.leave(self.walk, self.ann)
        self.signup()
        line = self.guest_line()
        self.assertEqual((line["guest_name"], line["guest_diet"], line["guest_allergies"]), (None, "none", []))

    def test_cabins_show_guest_name_to_organisers(self):
        self.ok("PUT", f"{self.url}/rooms", {"rooms": [{"name": "A", "beds": 4}]})
        self.signup(guest_name="Gus")
        self.join(self.walk, self.bob)
        rooms = self.ok("GET", f"{self.url}/cabins")["rooms"]
        found = {o["member_id"]: o["guest_name"] for r in rooms for o in r["occupants"]}
        self.assertEqual(found, {self.ann: "Gus", self.bob: None})

    def test_export_carries_it_and_an_old_export_loads(self):
        self.signup(guest_name="Gus", guest_diet="vegan", guest_allergies=["soy"])
        export = self.ok("GET", "/export")
        trips = export["trips"]
        trips = list(trips.values()) if isinstance(trips, dict) else trips
        self.assertEqual(trips[0]["going"][0]["guest_diet"], "vegan")
        for item in trips[0]["going"]:
            del item["guest_diet"], item["guest_allergies"]
        path = self.data / "old.json"
        path.write_text(json.dumps(export))
        with TemporaryDirectory() as folder:
            office, _ = open_club({"DATA_DIR": folder, "ORGANISER_EMAIL": "boss@example.org",
                                   "IMPORT_FILE": str(path), "AUTH": "header"}, HOME)
            booking = next(iter(office.record.trips.values())).going[0]
            self.assertEqual((booking.guest_name, booking.guest_diet, booking.guest_allergies), ("Gus", "none", []))


if __name__ == "__main__":
    unittest.main()
