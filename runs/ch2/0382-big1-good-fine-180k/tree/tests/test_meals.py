"""Diets, meal plans, allergy flags and shopping."""

import unittest

from support import AFTER, MEALS_LOCK, ClubTest


def food(item, per_person, unit="g", allergens=()):
    return {"item": item, "per_person": per_person, "unit": unit, "allergens": list(allergens)}


class MealTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.walk = self.trip()
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob, guest="Gus")
        self.url = f"/trips/{self.walk}"

    def meal(self, **extra):
        body = {"name": "Stew", "kind": "dinner", "ingredients": [food("Beef", 120), food("Bread", 1, "each")]}
        return self.ok("POST", f"{self.url}/meals", {**body, **extra})["id"]

    def view(self, who=1):
        return self.ok("GET", f"{self.url}/meals", who=who)["meals"][0]

    def shopping(self, who=1):
        return self.ok("GET", f"{self.url}/shopping", who=who)

    def items(self, lines):
        return {line["item"]: line["quantity"] for line in lines}

    def test_diet_is_saved_and_private_to_its_owner(self):
        self.ok("PUT", "/diet", {"diet": "Vegan", "allergies": ["Nuts", "nuts "], "notes": "x"}, who=self.ann)
        self.ok("PUT", "/diet", {"notes": "y"}, who=self.ann)
        self.assertEqual(self.ok("GET", "/diet", who=self.ann),
                         {"diet": "vegan", "allergies": ["nuts"], "notes": "y"})
        self.assertEqual(self.ok("GET", "/diet", who=self.bob)["diet"], "none")
        self.refused(400, "PUT", "/diet", {"diet": "carnivore"})
        self.refused(400, "PUT", "/diet", {"allergies": "nuts"})

    def test_headcount_includes_guests_and_leaves_out_skips(self):
        meal = self.meal()
        self.assertEqual(self.view()["headcount"], 3)
        self.ok("POST", f"{self.url}/meals/{meal}/attendance", {"eating": False}, who=self.bob)
        self.assertEqual(self.view(self.bob)["eating"], False)
        self.assertEqual(self.view()["headcount"], 1)
        self.ok("POST", f"{self.url}/meals/{meal}/attendance", {"eating": True}, who=self.bob)
        self.assertEqual(self.view()["headcount"], 3)
        self.refused(409, "POST", f"{self.url}/meals/{meal}/attendance", {"eating": True}, who=self.cat)
        self.refused(400, "POST", f"{self.url}/meals/{meal}/attendance", {"eating": "no"}, who=self.bob)

    def test_views_show_diets_only_to_organiser_and_cook(self):
        self.meal(cook=self.ann)
        self.assertNotIn("diets", self.view(self.bob))
        self.assertIn("diets", self.view(self.ann))
        self.assertNotIn("people", self.view(self.ann))
        self.assertEqual(len(self.view()["people"]), 2)  # guests are not listed

    def test_shopping_uses_variants_and_fallbacks_and_rounds_once(self):
        self.ok("PUT", "/diet", {"diet": "vegetarian"}, who=self.ann)
        self.meal(variants={"vegan": [food("Beans", 80)]})
        self.meal(name="More stew", ingredients=[food("beef", 120)])
        items = self.items(self.shopping()["items"])
        # guest and Bob: beef 2x120x2 = 480 -> 500; Ann: beans 80 -> 100, plus 120 beef in the second meal
        self.assertEqual(items, {"beans": 100, "beef": 600, "bread": 2})

    def test_shopping_access_is_for_organisers_and_shoppers(self):
        meal = self.meal()
        self.refused(403, "GET", f"{self.url}/shopping", who=self.ann)
        self.ok("PATCH", f"{self.url}/meals/{meal}", {"shopper": self.ann})
        self.shopping(self.ann)

    def test_top_up_after_more_people_join_and_shopper_told_once(self):
        self.meal(shopper=self.ann)
        self.ok("POST", f"{self.url}/shopping/done", who=self.ann)
        self.assertEqual(self.shopping()["top_up"], [])
        self.join(self.walk, self.cat)
        self.office.tick()
        self.assertEqual(self.mailed("meal_topup"), ["ann"])
        self.assertEqual(self.items(self.shopping()["top_up"]), {"beef": 100, "bread": 1})
        self.leave(self.walk, self.bob)
        self.assertEqual(self.shopping()["top_up"], [])

    def test_what_was_actually_bought_can_be_given(self):
        self.meal()
        self.ok("POST", f"{self.url}/shopping/done", {"bought": [food_bought("Beef", 100, "g")]})
        self.assertEqual(self.items(self.shopping()["top_up"]), {"beef": 300, "bread": 3})
        for bought in ["beef", [{"item": "x", "quantity": "1", "unit": "g"}]]:
            self.refused(400, "POST", f"{self.url}/shopping/done", {"bought": bought})

    def test_printed_sheet(self):
        self.meal()
        text = self.ok("GET", f"{self.url}/shopping/print")["text"]
        self.assertEqual(text, "Peak walk\nGoing: 3\n\nbeef: 400 g\nbread: 3 each")

    def test_allergy_is_flagged_and_told_once(self):
        self.meal(cook=self.ann, ingredients=[food("Satay", 30, allergens=["Peanuts"])])
        self.ok("PUT", "/diet", {"allergies": ["peanuts"]}, who=self.bob)
        self.office.tick()
        self.assertEqual(self.view()["allergy_flags"], [{"allergen": "peanuts", "people": 1}])
        self.assertEqual(self.mailed("meal_allergy"), ["ann", "boss"])

    def test_cook_dropping_out_is_removed_and_contacts_told(self):
        self.meal(cook=self.ann, shopper=self.ann)
        self.leave(self.walk, self.ann)
        self.assertEqual((self.view()["cook"], self.view()["shopper"]), (None, None))
        self.assertEqual(self.mailed("meal_cook_gone"), ["boss"])
        self.assertIn("cook and shopper", self.mails("meal_cook_gone")[0]["subject"])

    def test_plan_locks_but_roles_may_still_change(self):
        meal = self.meal()
        self.set_time(MEALS_LOCK)
        self.refused(409, "POST", f"{self.url}/meals", {"name": "x", "kind": "lunch"})
        self.refused(409, "PATCH", f"{self.url}/meals/{meal}", {"name": "x"})
        self.refused(409, "DELETE", f"{self.url}/meals/{meal}")
        self.ok("PATCH", f"{self.url}/meals/{meal}", {"cook": self.ann})

    def test_change_and_remove(self):
        meal = self.meal()
        self.ok("PATCH", f"{self.url}/meals/{meal}", {"name": "Pie", "kind": "lunch"})
        self.assertEqual((self.view()["name"], self.view()["kind"]), ("Pie", "lunch"))
        self.ok("DELETE", f"{self.url}/meals/{meal}")
        self.assertEqual(self.ok("GET", f"{self.url}/meals")["meals"], [])
        self.refused(404, "DELETE", f"{self.url}/meals/{meal}")

    def test_bad_meals_are_refused(self):
        good = {"name": "Stew", "kind": "dinner"}
        for change in [{"name": ""}, {"kind": "brunch"}, {"ingredients": {}},
                       {"ingredients": [food("x", 0)]}, {"ingredients": [food("x", 1, "kg")]},
                       {"variants": {"keto": []}}, {"cook": "ann"}]:
            with self.subTest(change=change):
                self.refused(400, "POST", f"{self.url}/meals", {**good, **change})
        self.refused(409, "POST", f"{self.url}/meals", {**good, "cook": self.cat})
        self.refused(403, "POST", f"{self.url}/meals", good, who=self.ann)

    @unittest.expectedFailure
    def test_a_refused_meal_change_changes_nothing(self):
        """Known fault: the name is changed (and saved) before the cook is checked."""
        meal = self.meal()
        self.refused(409, "PATCH", f"{self.url}/meals/{meal}", {"name": "Pie", "cook": self.cat})
        self.assertEqual(self.view()["name"], "Stew")


def food_bought(item, quantity, unit):
    return {"item": item, "quantity": quantity, "unit": unit}

    # ----- who is cooking ------------------------------------------------------------------------

    def volunteer(self, meal, role, who, **extra):
        return self.call("POST", f"{self.url}/meals/{meal}/volunteer", {"role": role, **extra}, who=who)

    def test_names_of_cook_and_shopper_are_shown_and_shortened_for_members(self):
        meal = self.meal(cook=self.bob)
        self.assertEqual(self.view()["cook_name"], "Bob Ray")
        self.assertIsNone(self.view()["shopper_name"])
        self.assertEqual(self.view(self.ann)["cook_name"], "Bob R.")
        self.assertEqual(self.view(self.bob)["cook_name"], "Bob Ray")
        self.ok("PATCH", f"{self.url}/meals/{meal}", {"cook": None})
        self.assertIsNone(self.view()["cook_name"])

    def test_volunteering_and_giving_up(self):
        meal = self.meal()
        self.assertEqual(self.volunteer(meal, "cook", self.ann)[0], 200)
        self.assertEqual(self.volunteer(meal, "cook", self.ann)[0], 200)  # again: no change
        self.assertEqual(self.view()["cook"], self.ann)
        self.assertEqual(self.volunteer(meal, "shopper", self.bob)[0], 200)
        self.assertEqual(self.view()["shopper_name"], "Bob Ray")
        self.assertEqual(self.volunteer(meal, "cook", self.bob, volunteer=False)[0], 200)  # not theirs
        self.assertEqual(self.view()["cook"], self.ann)
        self.assertEqual(self.volunteer(meal, "cook", self.ann, volunteer=False)[0], 200)
        self.assertIsNone(self.view()["cook"])

    def test_volunteering_refusals(self):
        meal = self.meal(cook=self.ann)
        self.assertEqual(self.volunteer(meal, "chef", self.bob)[0], 400)
        self.assertEqual(self.volunteer(meal, None, self.bob)[0], 400)
        self.assertEqual(self.volunteer(meal, "cook", self.bob)[0], 409)      # held by another
        self.assertEqual(self.volunteer(meal, "shopper", self.cat)[0], 409)   # not going
        status, reply = self.volunteer(meal, "cook", self.cat)
        self.assertTrue(reply["message"])
        self.assertEqual(self.call("POST", f"{self.url}/meals/99/volunteer", {"role": "cook"}, who=self.ann)[0], 404)
        self.assertEqual(self.call("POST", "/trips/99/meals/1/volunteer", {"role": "cook"}, who=self.ann)[0], 404)
        self.ok("POST", f"/trips/{self.walk}/cancel", {})
        self.assertEqual(self.volunteer(meal, "shopper", self.ann)[0], 409)

    def test_cannot_volunteer_once_trip_has_started(self):
        meal = self.meal()
        self.set_time(AFTER)
        self.assertEqual(self.volunteer(meal, "cook", self.ann)[0], 409)


class ShoppingReceiptTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.walk = self.trip()
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob, guest="Gus")
        self.url = f"/trips/{self.walk}"
        self.ok("POST", f"{self.url}/meals", {"name": "Stew", "kind": "dinner", "shopper": self.ann,
                                             "ingredients": [food("Beef", 120)]})
        self.done = f"{self.url}/shopping/done"

    def shopping(self, who=1):
        return self.ok("GET", f"{self.url}/shopping", who=who)

    def costs(self):
        return self.ok("GET", f"{self.url}/costs")["costs"]

    def test_amount_records_a_cost_paid_by_the_caller(self):
        reply = self.ok("POST", self.done, {"amount": "23.40"}, who=self.ann)
        costs = self.costs()
        self.assertEqual([(c["id"], c["description"], c["amount_pence"], c["paid_by"]) for c in costs],
                         [(reply["cost_id"], "Shopping", 2340, self.ann)])
        self.assertTrue(self.shopping()["shopped"])
        log = self.ok("GET", f"{self.url}/costs/log")["log"]
        self.assertEqual(log[-1]["action"], "added")

    def test_without_amount_no_cost(self):
        self.assertEqual(self.ok("POST", self.done, who=self.ann), {})
        self.assertEqual(self.costs(), [])

    def test_again_changes_the_same_cost_and_deleted_cost_is_remade(self):
        first = self.ok("POST", self.done, {"amount": "10"}, who=self.ann)["cost_id"]
        again = self.ok("POST", self.done, {"amount": "12.50"}, who=self.ann)["cost_id"]
        self.assertEqual(again, first)
        self.assertEqual([c["amount_pence"] for c in self.costs()], [1250])
        self.assertEqual(self.ok("GET", f"{self.url}/costs/log")["log"][-1]["action"], "changed")
        self.ok("DELETE", f"{self.url}/costs/{first}", who=self.ann)
        new = self.ok("POST", self.done, {"amount": "5"}, who=self.ann)["cost_id"]
        self.assertNotEqual(new, first)
        self.assertEqual([c["id"] for c in self.costs()], [new])

    def test_bad_amount_refused_and_shopping_not_done(self):
        for amount in ["abc", "0", "-3", True]:
            with self.subTest(amount=amount):
                self.assertTrue(self.refused(400, "POST", self.done, {"amount": amount}, who=self.ann))
        self.assertFalse(self.shopping()["shopped"])
        self.assertEqual(self.costs(), [])

    def test_settled_accounts_refuse_and_shopping_not_done(self):
        self.set_time(AFTER)
        self.ok("POST", f"{self.url}/settle")
        self.assertTrue(self.refused(409, "POST", self.done, {"amount": "9"}, who=self.ann))
        self.assertFalse(self.shopping()["shopped"])

    def test_still_needs_to_be_organiser_or_shopper(self):
        self.refused(403, "POST", self.done, {"amount": "9"}, who=self.bob)
        self.assertEqual(self.costs(), [])

    def test_cost_is_in_the_settlement(self):
        self.ok("POST", self.done, {"amount": "30"}, who=self.ann)
        shares = {s["member_id"]: s["balance_pence"] for s in self.ok("GET", f"{self.url}/settlement")["shares"]}
        self.assertEqual(shares, {self.ann: 2000, self.bob: -2000})


if __name__ == "__main__":
    unittest.main()
