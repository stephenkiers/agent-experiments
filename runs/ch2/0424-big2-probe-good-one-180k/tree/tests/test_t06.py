from support import ClubTest


class Base(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Mary O'Brien", "Bob Ray", "Cat Fox")
        self.walk = self.trip()
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.meal = self.ok("POST", f"/trips/{self.walk}/meals", {"name": "Stew", "kind": "dinner"})["id"]
        self.url = f"/trips/{self.walk}/meals/{self.meal}"

    def meal_view(self, who):
        return self.ok("GET", f"/trips/{self.walk}/meals", who=who)["meals"][0]


class Volunteer(Base):
    def test_take_and_give_up(self):
        m = self.meal_view(self.ann)
        self.assertEqual((m["cook_name"], m["shopper_name"]), (None, None))
        self.ok("POST", f"{self.url}/volunteer", {"role": "cook"}, who=self.ann)
        self.ok("POST", f"{self.url}/volunteer", {"role": "cook"}, who=self.ann)
        self.assertEqual(self.meal_view(self.bob)["cook_name"], "Mary O.")
        self.assertEqual(self.meal_view(1)["cook_name"], "Mary O'Brien")
        self.assertEqual(self.meal_view(1)["cook"], self.ann)
        self.ok("POST", f"{self.url}/volunteer", {"role": "shopper"}, who=self.bob)
        self.ok("POST", f"{self.url}/volunteer", {"role": "cook", "volunteer": False}, who=self.bob)
        self.assertEqual(self.meal_view(1)["cook"], self.ann)
        self.ok("POST", f"{self.url}/volunteer", {"role": "cook", "volunteer": False}, who=self.ann)
        self.assertIsNone(self.meal_view(1)["cook"])

    def test_refusals(self):
        self.refused(400, "POST", f"{self.url}/volunteer", {"role": "chef"}, who=self.ann)
        self.refused(400, "POST", f"{self.url}/volunteer", {}, who=self.ann)
        self.refused(409, "POST", f"{self.url}/volunteer", {"role": "cook"}, who=self.cat)
        self.ok("POST", f"{self.url}/volunteer", {"role": "cook"}, who=self.ann)
        self.refused(409, "POST", f"{self.url}/volunteer", {"role": "cook"}, who=self.bob)
        self.refused(404, "POST", f"/trips/{self.walk}/meals/99/volunteer", {"role": "cook"}, who=self.ann)
        self.refused(404, "POST", f"/trips/99/meals/{self.meal}/volunteer", {"role": "cook"}, who=self.ann)
        self.at("2027-05-01T09:00:00Z")
        self.refused(409, "POST", f"{self.url}/volunteer", {"role": "shopper"}, who=self.bob)

    def test_cancelled(self):
        self.ok("POST", f"/trips/{self.walk}/cancel", {})
        self.refused(409, "POST", f"{self.url}/volunteer", {"role": "cook"}, who=self.ann)


class CookBrief(Base):
    def setUp(self):
        super().setUp()
        self.ok("PUT", "/diet", {"diet": "vegan", "allergies": ["peanut"]}, who=self.ann)
        self.ok("PUT", "/diet", {"allergies": ["Egg", "peanut"]}, who=self.bob)
        self.cook = self.cat
        self.join(self.walk, self.cat, guest="Gus")

    def test_volunteering_sends_brief(self):
        self.ok("POST", f"{self.url}/volunteer", {"role": "cook"}, who=self.cat)
        self.ok("POST", f"{self.url}/volunteer", {"role": "cook"}, who=self.cat)
        mails = self.mails("meal_cook")
        self.assertEqual([m["to"] for m in mails], ["cat@example.org"])
        lines = mails[0]["body"].splitlines()
        for line in ("Eating: 4", "none: 3", "vegan: 1", "Allergies: egg, peanut"):
            self.assertIn(line, lines)
        self.assertIn("Stew", mails[0]["subject"])
        self.assertNotIn("ann@example.org", mails[0]["body"])

    def test_brief_endpoint(self):
        self.refused(409, "POST", f"{self.url}/brief", {})
        self.refused(403, "POST", f"{self.url}/brief", {}, who=self.ann)
        self.ok("PATCH", self.url, {"cook": self.cat})
        self.assertEqual(self.mails("meal_cook"), [])
        self.refused(403, "POST", f"{self.url}/brief", {}, who=self.ann)
        self.ok("POST", f"{self.url}/brief", {})
        self.ok("POST", f"{self.url}/brief", {}, who=self.cat)
        self.assertEqual(len(self.mails("meal_cook")), 2)
        self.refused(404, "POST", f"{self.url[:-1]}9/brief", {})
