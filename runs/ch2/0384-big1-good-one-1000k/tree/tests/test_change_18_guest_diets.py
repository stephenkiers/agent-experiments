"""Change 18: what guests eat, and where they sleep."""

import json

from support import ClubTest


def food(item, per_person, unit="g", allergens=()):
    return {"item": item, "per_person": per_person, "unit": unit, "allergens": list(allergens)}


class GuestDietTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.walk = self.trip(places=6)
        self.url = f"/trips/{self.walk}"

    def sign(self, who, **body):
        return self.ok("POST", f"{self.url}/signup", body, who=who)

    def meal(self, **extra):
        body = {"name": "Stew", "kind": "dinner", "ingredients": [food("Beef", 100), food("Nuts", 10, "g", ["nuts"])],
                "variants": {"vegan": [food("Beans", 80)]}}
        return self.ok("POST", f"{self.url}/meals", {**body, **extra})["id"]

    def view(self):
        return self.ok("GET", f"{self.url}/meals")["meals"][0]

    def test_a_guest_counts_under_their_own_diet(self):
        self.sign(self.ann, guest_name="Gus", guest_diet="Vegan", guest_allergies=["Nuts", "nuts"])
        self.sign(self.bob, guest_name="Hal")
        self.meal()
        view = self.view()
        self.assertEqual(view["headcount"], 4)
        self.assertEqual(view["diets"], {"none": 3, "vegan": 1})
        self.assertEqual(view["allergy_flags"], [])  # a vegan dish has no nuts
        shopping = self.ok("GET", f"{self.url}/shopping")
        self.assertEqual({line["item"]: line["quantity"] for line in shopping["items"]},
                         {"beans": 100, "beef": 300, "nuts": 50})

    def test_guest_allergies_raise_flags_and_mail(self):
        self.sign(self.ann, guest_name="Gus", guest_diet="none", guest_allergies=["nuts"])
        self.meal()
        flags = self.view()["allergy_flags"]
        self.assertEqual(flags, [{"allergen": "nuts", "people": 1}])
        self.assertEqual(self.mailed("meal_allergy"), ["boss"])
        self.assertNotIn("Gus", self.mails("meal_allergy")[0]["body"])

    def test_allergic_member_and_guest_count_as_two_people(self):
        self.ok("PUT", "/diet", {"allergies": ["nuts"]}, who=self.ann)
        self.sign(self.ann, guest_name="Gus", guest_allergies=["nuts"])
        self.meal()
        self.assertEqual(self.view()["allergy_flags"], [{"allergen": "nuts", "people": 2}])

    def test_cook_brief_counts_guest_diets(self):
        self.sign(self.ann, guest_name="Gus", guest_diet="vegetarian", guest_allergies=["soy"])
        meal = self.meal()
        self.ok("PATCH", f"{self.url}/meals/{meal}", {"cook": self.ann})
        self.ok("POST", f"{self.url}/meals/{meal}/brief")
        self.assertIn("Eating: 2\nnone: 1\nvegetarian: 1\nAllergies: soy", self.mails("meal_cook")[0]["body"])

    def test_signing_up_again_changes_them_and_bad_values_are_refused(self):
        self.sign(self.ann, guest_name="Gus")
        self.sign(self.ann, guest_diet="vegan", guest_allergies=["Egg"])
        line = self.ok("GET", self.url)["going"][0]
        self.assertEqual((line["guest_diet"], line["guest_allergies"]), ("vegan", ["egg"]))
        self.sign(self.ann, guest_name="Gus", guest_diet="none")
        line = self.ok("GET", self.url)["going"][0]
        self.assertEqual((line["guest_diet"], line["guest_allergies"]), ("none", ["egg"]))
        for body in [{"guest_diet": "carnivore"}, {"guest_diet": 5}, {"guest_diet": None},
                     {"guest_allergies": "nuts"}, {"guest_allergies": [1]}]:
            with self.subTest(body=body):
                self.assertTrue(self.refused(400, "POST", f"{self.url}/signup", {"guest_name": "Gus", **body},
                                             who=self.ann))
        self.refused(400, "POST", f"{self.url}/signup", {"guest_name": "Zed", "guest_diet": "carnivore"},
                     who=self.bob)
        self.assertEqual(self.standing(self.walk, self.bob), {"status": "none"})

    def test_organiser_view_shows_defaults_without_a_guest(self):
        self.sign(self.ann, guest_name="Gus", guest_diet="vegan", guest_allergies=["egg"])
        self.sign(self.bob)
        going = self.ok("GET", self.url)["going"]
        self.assertEqual([(l["guest_diet"], l["guest_allergies"]) for l in going], [("vegan", ["egg"]), ("none", [])])
        self.sign(self.bob, guest_diet="vegan")  # no guest: nothing to say
        self.assertEqual(self.ok("GET", self.url)["going"][1]["guest_diet"], "none")

    def test_waiting_entries_show_them_too(self):
        walk = self.trip(places=1)
        self.join(walk, self.ann)
        self.ok("POST", f"/trips/{walk}/signup", {"guest_name": "Gus", "guest_diet": "vegan"}, who=self.bob)
        waiting = self.ok("GET", f"/trips/{walk}")["waiting"][0]
        self.assertEqual((waiting["guest_diet"], waiting["guest_allergies"]), ("vegan", []))

    def test_a_guest_who_cannot_come_leaves_their_diet_behind(self):
        walk = self.trip(places=2)
        self.ok("POST", f"/trips/{walk}/signup", {}, who=self.ann)
        self.ok("POST", f"/trips/{walk}/signup", {}, who=self.cat)
        self.ok("POST", f"/trips/{walk}/signup", {"guest_name": "Gus", "guest_diet": "vegan"}, who=self.bob)
        self.leave(walk, self.ann)
        self.assertEqual(self.ok("POST", f"/trips/{walk}/accept", who=self.bob)["status"], "going")
        line = next(l for l in self.ok("GET", f"/trips/{walk}")["going"] if l["member_id"] == self.bob)
        self.assertEqual((line["guest_name"], line["guest_diet"]), (None, "none"))

    def test_cabin_occupants_show_guest_names(self):
        self.ok("PUT", f"{self.url}/rooms", {"rooms": [{"name": "Oak", "beds": 4}]})
        self.sign(self.ann, guest_name="Gus")
        self.sign(self.bob)
        occupants = self.ok("GET", f"{self.url}/cabins")["rooms"][0]["occupants"]
        self.assertEqual([o["guest_name"] for o in occupants], ["Gus", None])
        self.assertNotIn("guest_name", self.ok("GET", f"{self.url}/cabins", who=self.ann))

    def test_export_carries_them_and_old_exports_load(self):
        self.sign(self.ann, guest_name="Gus", guest_diet="vegan", guest_allergies=["egg"])
        data = self.ok("GET", "/export")
        booking = data["trips"][0]["going"][0]
        self.assertEqual((booking["guest_diet"], booking["guest_allergies"]), ("vegan", ["egg"]))
        del booking["guest_diet"], booking["guest_allergies"]
        source = self.data / "old.json"
        source.write_text(json.dumps(data))
        fresh = self.data / "fresh"
        fresh.mkdir()
        self.data = fresh
        self.set_time("2027-04-01T12:00:00Z")
        self.open(IMPORT_FILE=str(source))
        line = self.ok("GET", self.url)["going"][0]
        self.assertEqual((line["guest_name"], line["guest_diet"], line["guest_allergies"]), ("Gus", "none", []))
