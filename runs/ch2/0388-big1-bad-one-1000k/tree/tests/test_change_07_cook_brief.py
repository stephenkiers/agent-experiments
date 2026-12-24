"""Change 7: tell the cook what to cook for."""

from support import ClubTest


class CookBriefTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.walk = self.trip()
        self.url = f"/trips/{self.walk}"
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob, guest="Gus")
        self.ok("PUT", "/diet", {"diet": "vegan", "allergies": ["Peanut"], "notes": "private"}, who=self.ann)
        self.meal = self.ok("POST", f"{self.url}/meals", {"name": "Stew", "kind": "dinner"})["id"]
        self.job = f"{self.url}/meals/{self.meal}"

    def brief_lines(self, mail):
        return mail["body"].split("\n")

    def test_taking_the_job_sends_the_brief(self):
        self.ok("POST", f"{self.job}/volunteer", {"role": "cook"}, who=self.bob)
        [mail] = self.mails("meal_cook")
        self.assertEqual(mail["to"], "bob@example.org")
        self.assertIn("Stew", mail["subject"])
        self.assertIn("Peak walk", mail["subject"])
        lines = self.brief_lines(mail)
        for line in ("Eating: 3", "none: 2", "vegan: 1", "Allergies: peanut"):
            self.assertIn(line, lines)

    def test_taking_it_again_or_being_shopper_sends_nothing(self):
        self.ok("POST", f"{self.job}/volunteer", {"role": "cook"}, who=self.bob)
        self.ok("POST", f"{self.job}/volunteer", {"role": "cook"}, who=self.bob)
        self.ok("POST", f"{self.job}/volunteer", {"role": "shopper"}, who=self.ann)
        self.assertEqual(len(self.mails("meal_cook")), 1)

    def test_naming_a_cook_sends_nothing(self):
        self.ok("PATCH", self.job, {"cook": self.bob})
        self.assertEqual(self.mails("meal_cook"), [])

    def test_brief_on_request_by_an_organiser_or_the_cook(self):
        self.ok("PATCH", self.job, {"cook": self.bob})
        self.ok("POST", f"{self.job}/brief")
        self.ok("POST", f"{self.job}/brief", who=self.bob)
        self.assertEqual(self.mailed("meal_cook"), ["bob", "bob"])

    def test_brief_refusals(self):
        self.refused(409, "POST", f"{self.job}/brief")
        self.ok("PATCH", self.job, {"cook": self.bob})
        self.refused(403, "POST", f"{self.job}/brief", who=self.ann)
        self.refused(404, "POST", f"{self.job}/meals/99/brief".replace(self.job, self.url))
        self.refused(404, "POST", f"/trips/99/meals/{self.meal}/brief")

    def test_no_allergies_and_skips(self):
        self.ok("PUT", "/diet", {"allergies": []}, who=self.ann)
        self.ok("POST", f"{self.job}/attendance", {"eating": False}, who=self.ann)
        self.ok("PATCH", self.job, {"cook": self.bob})
        self.ok("POST", f"{self.job}/brief")
        lines = self.brief_lines(self.mails("meal_cook")[0])
        self.assertIn("Eating: 2", lines)
        self.assertIn("none: 2", lines)
        self.assertIn("Allergies: none", lines)
        self.assertFalse([line for line in lines if line.startswith("vegan")])

    def test_several_allergies_in_alphabetical_order_and_no_names(self):
        self.ok("PUT", "/diet", {"allergies": ["soy", "nuts"]}, who=self.bob)
        self.join(self.walk, self.cat)
        self.ok("PATCH", self.job, {"cook": self.cat})
        self.ok("POST", f"{self.job}/brief")
        body = self.mails("meal_cook")[0]["body"]
        self.assertIn("Allergies: nuts, peanut, soy", body)
        for private in ("Ann", "Bob", "ann@", "bob@", "0700", "private"):
            self.assertNotIn(private, body.replace("Hello Cat Fox", ""))

    def test_the_other_diet_mails_never_say_who(self):
        self.ok("PATCH", self.job, {"cook": self.bob, "ingredients": [
            {"item": "nuts", "per_person": 5, "unit": "g", "allergens": ["peanut"]}]})
        mails = self.mails("meal_allergy")
        self.assertTrue(mails)
        for mail in mails:
            self.assertNotIn("Ann", mail["body"].replace("Hello ", ""))
