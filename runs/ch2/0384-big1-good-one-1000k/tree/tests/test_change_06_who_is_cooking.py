"""Change 6: who is cooking, volunteering, and short names for members."""

from support import AFTER, ClubTest


class CookingTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann O'Brien Lee", "Bob", "Cat Fox")
        self.walk = self.trip()
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.url = f"/trips/{self.walk}"
        self.meal = self.ok("POST", f"{self.url}/meals", {"name": "Stew", "kind": "dinner"})["id"]

    def view(self, who=1):
        return self.ok("GET", f"{self.url}/meals", who=who)["meals"][0]

    def volunteer(self, who, role="cook", **extra):
        return self.call("POST", f"{self.url}/meals/{self.meal}/volunteer", {"role": role, **extra}, who=who)

    def test_nobody_has_the_job_at_first(self):
        view = self.view()
        self.assertEqual((view["cook_name"], view["shopper_name"]), (None, None))

    def test_names_are_full_for_organisers_and_short_for_members(self):
        self.assertEqual(self.volunteer(self.ann)[0], 200)
        self.assertEqual(self.volunteer(self.bob, "shopper")[0], 200)
        self.assertEqual(self.view(1)["cook_name"], "Ann O'Brien Lee")
        self.assertEqual(self.view(self.bob)["cook_name"], "Ann L.")
        self.assertEqual(self.view(self.bob)["shopper_name"], "Bob")
        self.assertEqual(self.view(self.ann)["cook_name"], "Ann O'Brien Lee")
        self.assertEqual((self.view()["cook"], self.view()["shopper"]), (self.ann, self.bob))

    def test_taking_twice_changes_nothing_and_giving_up(self):
        self.volunteer(self.ann)
        self.assertEqual(self.volunteer(self.ann)[0], 200)
        self.assertEqual(self.view()["cook"], self.ann)
        self.assertEqual(self.volunteer(self.bob, volunteer=False)[0], 200)  # not theirs: nothing happens
        self.assertEqual(self.view()["cook"], self.ann)
        self.assertEqual(self.volunteer(self.ann, volunteer=False)[0], 200)
        self.assertIsNone(self.view()["cook"])
        self.assertEqual(self.volunteer(self.ann, volunteer=False)[0], 200)

    def test_refusals(self):
        self.assertEqual(self.volunteer(self.ann, "chef")[0], 400)
        self.assertEqual(self.volunteer(self.ann, None)[0], 400)
        status, reply = self.volunteer(self.cat)  # not going
        self.assertEqual(status, 409)
        self.assertTrue(reply["message"])
        self.volunteer(self.ann)
        status, reply = self.volunteer(self.bob)
        self.assertEqual(status, 409)
        self.assertTrue(reply["message"])
        self.assertEqual(self.view()["cook"], self.ann)
        self.refused(404, "POST", f"{self.url}/meals/99/volunteer", {"role": "cook"}, who=self.ann)
        self.refused(404, "POST", f"/trips/99/meals/1/volunteer", {"role": "cook"}, who=self.ann)

    def test_cancelled_or_started_trip_refuses(self):
        self.ok("POST", f"{self.url}/cancel")
        self.assertEqual(self.volunteer(self.ann)[0], 409)

    def test_started_trip_refuses(self):
        self.set_time(AFTER)
        self.assertEqual(self.volunteer(self.ann)[0], 409)

    def test_organiser_still_names_a_cook(self):
        self.ok("PATCH", f"{self.url}/meals/{self.meal}", {"cook": self.bob})
        self.assertEqual(self.view()["cook_name"], "Bob")

    def test_mails_show_organiser_names_short_to_members(self):
        boss = self.ok("POST", "/members", {"email": "olive@example.org", "name": "Olive O'Brien",
                                            "organiser": True})["id"]
        self._emails[boss] = "olive@example.org"
        self.ok("PATCH", f"{self.url}", {"contacts": [boss]})
        self.ok("POST", f"{self.url}/cancel")
        to_ann = self.mails("cancelled")[0]
        self.assertIn("Olive O.", to_ann["body"])
        self.assertNotIn("Olive O'Brien", to_ann["body"])

    def test_owe_mail_names_the_payee_in_full(self):
        self.ok("POST", f"{self.url}/costs", {"description": "Hut", "amount": "20"}, who=self.ann)
        self.set_time(AFTER)
        self.ok("POST", f"{self.url}/settle")
        mail = self.mails("owe")[0]
        self.assertIn("Ann O'Brien Lee", mail["body"])
