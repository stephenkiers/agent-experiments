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

    def listed(self, query=""):
        return [m["name"] for m in self.ok("GET", f"{self.url}/meals{query}")["meals"]]

    def test_meals_list_by_date_then_in_the_order_added(self):
        self.meal(name="A")
        self.meal(name="B", date="2027-05-02")
        self.meal(name="C", date=None)
        self.meal(name="D", date="2027-05-01")
        self.meal(name="E", date="2027-05-02")
        self.assertEqual(self.listed(), ["D", "B", "E", "A", "C"])
        self.assertEqual(self.listed("?date=2027-05-02"), ["B", "E"])
        self.assertEqual(self.listed("?date=2027-05-03"), [])

    def test_date_can_be_set_and_cleared(self):
        meal = self.meal()
        self.assertIsNone(self.view()["date"])
        self.ok("PATCH", f"{self.url}/meals/{meal}", {"date": "2027-05-01"})
        self.ok("PATCH", f"{self.url}/meals/{meal}", {"name": "Soup"})
        self.assertEqual(self.view()["date"], "2027-05-01")
        self.ok("PATCH", f"{self.url}/meals/{meal}", {"date": None})
        self.assertIsNone(self.view()["date"])

    def test_dates_that_are_not_real_are_refused(self):
        meal = self.meal()
        for bad in ["2027-02-29", "20270501", "2027-5-1", "2027-05-01T08:00:00Z", "", 20270501, False]:
            with self.subTest(bad=bad):
                self.refused(400, "PATCH", f"{self.url}/meals/{meal}", {"name": "Soup", "date": bad})
                self.refused(400, "POST", f"{self.url}/meals", {"name": "Pie", "kind": "dinner", "date": bad})
        self.assertEqual(self.listed(), ["Stew"])
        for query in ["?date=tomorrow", "?date=", "?date"]:
            with self.subTest(query=query):
                self.refused(400, "GET", f"{self.url}/meals{query}")

    def test_date_is_locked_with_the_plan(self):
        meal = self.meal()
        self.set_time(MEALS_LOCK)
        for value in ["2027-05-01", None]:
            self.refused(409, "PATCH", f"{self.url}/meals/{meal}", {"date": value})
            self.refused(409, "PATCH", f"{self.url}/meals/{meal}", {"date": value, "cook": self.ann})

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

    def done(self, amount, who=1):
        return self.ok("POST", f"{self.url}/shopping/done", {"amount": amount}, who=who)

    def costs(self):
        return self.ok("GET", f"{self.url}/costs")["costs"]

    def test_receipt_becomes_one_cost_and_is_changed_when_done_again(self):
        self.meal(shopper=self.ann)
        cost = self.done("£30", who=self.ann)["cost_id"]
        self.assertEqual([(c["id"], c["description"], c["amount_pence"], c["paid_by"]) for c in self.costs()],
                         [(cost, "Shopping", 3000, self.ann)])
        self.assertEqual(self.done("12,50"), {"cost_id": cost})
        self.assertEqual(self.ok("POST", f"{self.url}/shopping/done", who=self.ann), {})
        self.open()  # the link to the cost survives a restart
        self.assertEqual(self.done("15", who=self.ann), {"cost_id": cost})
        self.assertEqual([(c["amount_pence"], c["paid_by"]) for c in self.costs()], [(1500, self.ann)])
        log = self.ok("GET", f"{self.url}/costs/log")["log"]
        self.assertEqual([entry["action"] for entry in log], ["added", "changed", "changed"])
        self.assertEqual(self.ok("GET", f"{self.url}/settlement")["total_pence"], 1500)

    def test_deleted_shopping_cost_is_made_again(self):
        first = self.done("10")["cost_id"]  # a trip with no meals
        self.ok("DELETE", f"{self.url}/costs/{first}")
        second = self.done("11")["cost_id"]
        self.assertNotEqual(first, second)
        self.assertEqual(self.done("12"), {"cost_id": second})
        self.assertEqual([c["amount_pence"] for c in self.costs()], [1200])

    def test_refused_receipt_leaves_the_shopping_not_done(self):
        self.meal()
        for amount in ["abc", "0", "1.005", "", True]:
            self.refused(400, "POST", f"{self.url}/shopping/done", {"amount": amount})
        self.assertFalse(self.shopping()["shopped"])
        self.assertEqual(self.costs(), [])
        self.set_time(AFTER)
        self.ok("POST", f"{self.url}/settle")
        self.refused(409, "POST", f"{self.url}/shopping/done", {"amount": "5"})
        self.assertFalse(self.shopping()["shopped"])
        self.assertEqual(self.costs(), [])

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


if __name__ == "__main__":
    unittest.main()
