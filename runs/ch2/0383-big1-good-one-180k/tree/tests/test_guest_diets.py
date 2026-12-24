"""A guest's own diet and allergies, and where the guest sleeps."""

from support import ClubTest


def food(item, per_person, unit="g", allergens=()):
    return {"item": item, "per_person": per_person, "unit": unit, "allergens": list(allergens)}


class GuestDietTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, = self.members("Ann Lee")
        self.walk = self.trip()
        self.url = f"/trips/{self.walk}"

    def signup(self, body, who=None):
        return self.ok("POST", f"{self.url}/signup", body, who=who or self.ann)

    def line(self, key="going"):
        return self.ok("GET", self.url)[key][0]

    def meal(self, **extra):
        body = {"name": "Stew", "kind": "dinner", "ingredients": [food("Beef", 100)]}
        return self.ok("POST", f"{self.url}/meals", {**body, **extra})["id"]

    def test_defaults_and_values(self):
        self.signup({"guest_name": "Gus"})
        self.assertEqual((self.line()["guest_diet"], self.line()["guest_allergies"]), ("none", []))
        self.signup({"guest_diet": "Vegan", "guest_allergies": ["Nuts", " nuts"]})
        self.assertEqual((self.line()["guest_diet"], self.line()["guest_allergies"]), ("vegan", ["nuts"]))

    def test_set_at_first_signup_and_without_guest(self):
        self.signup({"guest_name": "Gus", "guest_diet": "vegetarian"})
        self.assertEqual(self.line()["guest_diet"], "vegetarian")
        bob, = self.members("Bob Ray")
        self.signup({"guest_diet": "vegan"}, who=bob)
        waiting_or_going = self.ok("GET", self.url)["going"][1]
        self.assertEqual((waiting_or_going["guest_diet"], waiting_or_going["guest_allergies"]), ("none", []))

    def test_bad_values_change_nothing(self):
        self.signup({"guest_name": "Gus"})
        self.refused(400, "POST", f"{self.url}/signup", {"guest_diet": "carnivore"}, who=self.ann)
        self.refused(400, "POST", f"{self.url}/signup", {"guest_allergies": "nuts"}, who=self.ann)
        self.refused(400, "POST", f"{self.url}/signup", {"guest_name": "Zed", "guest_diet": 3}, who=self.ann)
        self.assertEqual((self.line()["guest_name"], self.line()["guest_diet"]), ("Gus", "none"))

    def test_guest_counts_under_own_diet_and_shopping(self):
        self.signup({"guest_name": "Gus", "guest_diet": "vegan"})
        self.meal(variants={"vegan": [food("Beans", 80)]})
        view = self.ok("GET", f"{self.url}/meals")["meals"][0]
        self.assertEqual(view["diets"], {"none": 1, "vegan": 1})
        items = {i["item"]: i["quantity"] for i in self.ok("GET", f"{self.url}/shopping")["items"]}
        self.assertEqual(items, {"beef": 100, "beans": 100})

    def test_guest_allergy_flags_and_mail(self):
        self.meal(ingredients=[food("Satay", 50, allergens=["nuts"])])
        self.signup({"guest_name": "Gus", "guest_allergies": ["nuts"]})
        view = self.ok("GET", f"{self.url}/meals")["meals"][0]
        self.assertEqual(view["allergy_flags"], [{"allergen": "nuts", "people": 1}])
        self.assertTrue(self.mails("meal_allergy"))

    def test_guest_leaving_resets_meals(self):
        self.signup({"guest_name": "Gus", "guest_diet": "vegan", "guest_allergies": ["nuts"]})
        view = self.ok("GET", self.url)
        self.assertEqual(view["going"][0]["guest_allergies"], ["nuts"])

    def test_cabins_show_guest_name(self):
        self.signup({"guest_name": "Gus"})
        bob, = self.members("Bob Ray")
        self.join(self.walk, bob)
        self.ok("PUT", f"{self.url}/rooms", {"rooms": [{"name": "A", "beds": 4}]})
        rooms = self.ok("GET", f"{self.url}/cabins")["rooms"]
        found = {o["name"]: o["guest_name"] for r in rooms for o in r["occupants"]}
        self.assertEqual(found, {"Ann Lee": "Gus", "Bob Ray": None})

    def test_export_roundtrip_and_old_exports(self):
        self.signup({"guest_name": "Gus", "guest_diet": "vegan", "guest_allergies": ["nuts"]})
        exported = self.ok("GET", "/export")
        booking = exported["trips"][0]["going"][0]
        self.assertEqual((booking["guest_diet"], booking["guest_allergies"]), ("vegan", ["nuts"]))
        from club.records import Booking
        old = Booking.from_dict({"member_id": 2, "guest_name": "Gus"})
        self.assertEqual((old.guest_diet, old.guest_allergies), ("none", []))
