from support import ClubTest


class GuestFood(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob = self.members("Ann Lee", "Bob Ray")
        self.walk = self.trip(places=6)
        self.url = f"/trips/{self.walk}"
        self.sign(self.ann, guest_name="Gus", guest_diet="Vegan", guest_allergies=["Nuts", "nuts ", "Egg"])
        self.sign(self.bob)
        self.meal = self.ok("POST", f"{self.url}/meals", {
            "name": "Stew", "kind": "dinner",
            "ingredients": [{"item": "beef", "per_person": 100, "unit": "g", "allergens": ["egg"]}],
            "variants": {"vegan": [{"item": "beans", "per_person": 80, "unit": "g", "allergens": ["nuts"]}]}})["id"]

    def sign(self, who, **body):
        return self.ok("POST", f"{self.url}/signup", body, who=who)

    def meal_view(self):
        return self.ok("GET", f"{self.url}/meals")["meals"][0]

    def test_counts_and_flags(self):
        m = self.meal_view()
        self.assertEqual(m["diets"], {"none": 2, "vegan": 1})
        self.assertEqual(m["allergy_flags"], [{"allergen": "nuts", "people": 1}])
        self.assertEqual(m["headcount"], 3)

    def test_shopping_uses_guest_diet(self):
        items = {i["item"]: i["quantity"] for i in self.ok("GET", f"{self.url}/shopping")["items"]}
        self.assertEqual(items["beans"], 100)
        self.assertEqual(items["beef"], 200)

    def test_brief_counts_guest(self):
        self.ok("PATCH", f"{self.url}/meals/{self.meal}", {"cook": self.bob})
        self.ok("POST", f"{self.url}/meals/{self.meal}/brief", {})
        lines = self.mails("meal_cook")[-1]["body"].splitlines()
        for line in ("Eating: 3", "none: 2", "vegan: 1", "Allergies: egg, nuts"):
            self.assertIn(line, lines)

    def test_change_and_organiser_view(self):
        self.sign(self.ann, guest_diet="vegetarian", guest_allergies=[])
        going = self.ok("GET", self.url)["going"]
        self.assertEqual([(g["guest_name"], g["guest_diet"], g["guest_allergies"]) for g in going],
                         [("Gus", "vegetarian", []), (None, "none", [])])
        self.assertEqual(self.meal_view()["allergy_flags"], [])
        self.sign(self.bob, guest_diet="vegan")  # no guest: ignored
        self.assertEqual(self.ok("GET", self.url)["going"][1]["guest_diet"], "none")

    def test_guest_added_later_and_defaults(self):
        self.sign(self.bob, guest_name="Gail", guest_diet="vegan")
        going = self.ok("GET", self.url)["going"]
        self.assertEqual((going[1]["guest_diet"], going[1]["guest_allergies"]), ("vegan", []))
        t2 = self.trip(places=4)
        self.ok("POST", f"/trips/{t2}/signup", {"guest_name": "Zed"}, who=self.ann)
        g = self.ok("GET", f"/trips/{t2}")["going"][0]
        self.assertEqual((g["guest_diet"], g["guest_allergies"]), ("none", []))

    def test_bad_values(self):
        c = self.member("Cy Dee")
        self.refused(400, "POST", f"{self.url}/signup", {"guest_name": "X", "guest_diet": "carnivore"}, who=c)
        self.refused(400, "POST", f"{self.url}/signup", {"guest_name": "X", "guest_diet": 3}, who=c)
        self.refused(400, "POST", f"{self.url}/signup", {"guest_name": "X", "guest_allergies": "nuts"}, who=c)
        self.refused(400, "POST", f"{self.url}/signup", {"guest_name": "X", "guest_allergies": [1]}, who=c)
        self.assertEqual(self.standing(self.walk, c)["status"], "none")

    def test_cabins_show_guest_name(self):
        self.ok("PUT", f"{self.url}/rooms", {"rooms": [{"name": "A", "beds": 6, "accessible": False}]})
        occ = self.ok("GET", f"{self.url}/cabins")["rooms"][0]["occupants"]
        self.assertEqual({o["member_id"]: o["guest_name"] for o in occ}, {self.ann: "Gus", self.bob: None})

    def test_export_roundtrip_and_old_data(self):
        from club.records import Booking
        data = self.ok("GET", "/export")["trips"][0]["going"][0]
        self.assertEqual((data["guest_diet"], data["guest_allergies"]), ("vegan", ["nuts", "egg"]))
        old = Booking.from_dict({"member_id": 1, "guest_name": "G"})
        self.assertEqual((old.guest_diet, old.guest_allergies), ("none", []))
