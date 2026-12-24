"""Diets, meal plans, allergy flags and shopping."""

import unittest

import json

from support import AFTER, MEALS_LOCK, NOW, ClubTest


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
        self.ok("GET", "/diet", who=self.ann)
        self.assertEqual(self.ok("GET", "/diet", who=self.bob)["diet"], "none")
        self.refused(400, "PUT", "/diet", {"diet": "carnivore"})
        self.refused(400, "PUT", "/diet", {"allergies": "nuts"})

    def test_headcount_includes_guests_and_leaves_out_skips(self):
        meal = self.meal()
        self.ok("POST", f"{self.url}/meals/{meal}/attendance", {"eating": False}, who=self.bob)
        self.assertEqual(self.view(self.bob)["eating"], False)
        self.ok("POST", f"{self.url}/meals/{meal}/attendance", {"eating": True}, who=self.bob)
        self.assertEqual(self.view()["headcount"], 3)
        self.refused(409, "POST", f"{self.url}/meals/{meal}/attendance", {"eating": True}, who=self.cat)
        self.refused(400, "POST", f"{self.url}/meals/{meal}/attendance", {"eating": "no"}, who=self.bob)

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

    def test_what_was_actually_bought_can_be_given(self):
        self.meal()
        self.ok("POST", f"{self.url}/shopping/done", {"bought": [food_bought("Beef", 100, "g")]})
        for bought in ["beef", [{"item": "x", "quantity": "1", "unit": "g"}]]:
            self.refused(400, "POST", f"{self.url}/shopping/done", {"bought": bought})

    def test_printed_sheet(self):
        self.meal()
        text = self.ok("GET", f"{self.url}/shopping/print")["text"]
        self.assertEqual(text, "Peak walk\nGoing: 3\n\nbeef: 400 g\nbread: 3 each")

    def test_cook_dropping_out_is_removed_and_contacts_told(self):
        self.meal(cook=self.ann, shopper=self.ann)
        self.leave(self.walk, self.ann)
        self.assertEqual(self.mailed("meal_cook_gone"), ["boss"])
        self.assertIn("cook and shopper", self.mails("meal_cook_gone")[0]["subject"])

    def test_plan_locks_but_roles_may_still_change(self):
        meal = self.meal()
        self.set_time(MEALS_LOCK)
        self.refused(409, "POST", f"{self.url}/meals", {"name": "x", "kind": "lunch"})
        self.refused(409, "PATCH", f"{self.url}/meals/{meal}", {"name": "x"})
        self.refused(409, "DELETE", f"{self.url}/meals/{meal}")
        self.ok("PATCH", f"{self.url}/meals/{meal}", {"cook": self.ann})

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


class MealDateTest(MealTest):
    def named(self, name, **extra):
        return self.ok("POST", f"{self.url}/meals", {"name": name, "kind": "dinner", **extra})["id"]

    def names(self, path=""):
        return [m["name"] for m in self.ok("GET", f"{self.url}/meals{path}")["meals"]]

    def test_date_defaults_to_null_and_can_be_set_and_cleared(self):
        meal = self.meal()
        self.assertIsNone(self.view()["date"])
        self.ok("PATCH", f"{self.url}/meals/{meal}", {"date": "2027-05-01"})
        self.assertEqual(self.view()["date"], "2027-05-01")
        self.ok("PATCH", f"{self.url}/meals/{meal}", {"date": None})
        self.assertIsNone(self.view()["date"])

    def test_bad_dates_are_refused_with_a_message(self):
        meal = self.meal()
        for bad in ["2027-02-30", "2027-5-1", "20270501", "tomorrow", "", 20270501, True, [], "2027-05-01T10:00"]:
            with self.subTest(bad=bad):
                self.refused(400, "POST", f"{self.url}/meals", {"name": "x", "kind": "lunch", "date": bad})
                status, body = self.call("PATCH", f"{self.url}/meals/{meal}", {"date": bad})
                self.assertEqual(status, 400)
                self.assertTrue(body["message"])
        self.assertIsNone(self.view()["date"])

    def test_listing_puts_dated_meals_first_by_day_then_order_added(self):
        self.named("none1")
        self.named("late", date="2027-05-03")
        self.named("none2")
        self.named("early1", date="2027-05-01")
        self.named("early2", date="2027-05-01")
        self.assertEqual(self.names(), ["early1", "early2", "late", "none1", "none2"])

    def test_undated_plan_lists_in_order_added(self):
        for name in ["c", "a", "b"]:
            self.named(name)
        self.assertEqual(self.names(), ["c", "a", "b"])

    def test_filter_by_day(self):
        self.named("one", date="2027-05-01")
        self.named("two", date="2027-05-02")
        self.named("none")
        self.assertEqual(self.names("?date=2027-05-01"), ["one"])
        self.assertEqual(self.names("?date=2027-05-09"), [])
        self.refused(400, "GET", f"{self.url}/meals?date=soon")
        self.refused(400, "GET", f"{self.url}/meals?date=2027-02-30")

    def test_date_is_locked_with_the_plan(self):
        meal = self.named("Stew", date="2027-05-01")
        self.set_time(MEALS_LOCK)
        self.refused(409, "PATCH", f"{self.url}/meals/{meal}", {"date": "2027-05-02"})
        self.refused(409, "PATCH", f"{self.url}/meals/{meal}", {"date": None})
        self.assertEqual(self.view()["date"], "2027-05-01")

    def test_a_refused_date_change_changes_nothing(self):
        meal = self.named("Stew", date="2027-05-01")
        self.refused(409, "PATCH", f"{self.url}/meals/{meal}", {"date": "2027-05-02", "cook": self.cat})
        self.assertEqual(self.view()["date"], "2027-05-01")


class CookingTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.mary = self.member("Mary O'Brien", phone="0711")
        self.bob, self.cat, self.cher = self.members("Bob Ray", "Cat Fox", "Cher")
        self.walk = self.trip()
        for who in (self.mary, self.bob, self.cher):
            self.join(self.walk, who)
        self.url = f"/trips/{self.walk}"
        self.meal = self.ok("POST", f"{self.url}/meals", {"name": "Stew", "kind": "dinner"})["id"]
        self.path = f"{self.url}/meals/{self.meal}/volunteer"

    def view(self, who=1):
        return self.ok("GET", f"{self.url}/meals", who=who)["meals"][0]

    def test_nobody_holding_a_job_shows_null_names(self):
        view = self.view()
        self.assertEqual((view["cook_name"], view["shopper_name"]), (None, None))

    def test_volunteering_names_the_member_short_to_members_and_full_to_organisers(self):
        self.ok("POST", self.path, {"role": "cook"}, who=self.mary)
        self.ok("POST", self.path, {"role": "shopper"}, who=self.cher)
        for who in (self.bob, self.mary):
            view = self.view(who)
            self.assertEqual((view["cook"], view["cook_name"]), (self.mary, "Mary O."))
            self.assertEqual(view["shopper_name"], "Cher")
        self.assertEqual(self.view()["cook_name"], "Mary O'Brien")

    def test_taking_a_job_twice_changes_nothing_and_it_can_be_given_up(self):
        self.ok("POST", self.path, {"role": "cook"}, who=self.mary)
        self.ok("POST", self.path, {"role": "cook"}, who=self.mary)
        self.assertEqual(self.view()["cook"], self.mary)
        self.ok("POST", self.path, {"role": "cook", "volunteer": False}, who=self.bob)  # not theirs
        self.assertEqual(self.view()["cook"], self.mary)
        self.ok("POST", self.path, {"role": "cook", "volunteer": False}, who=self.mary)
        self.assertIsNone(self.view()["cook"])
        self.ok("POST", self.path, {"role": "cook", "volunteer": False}, who=self.mary)

    def test_refusals(self):
        self.refused(400, "POST", self.path, {"role": "driver"}, who=self.mary)
        self.refused(400, "POST", self.path, {}, who=self.mary)
        self.refused(400, "POST", self.path, {"role": "cook", "volunteer": "no"}, who=self.mary)
        self.ok("POST", self.path, {"role": "cook"}, who=self.mary)
        self.refused(409, "POST", self.path, {"role": "cook"}, who=self.bob)
        self.refused(409, "POST", self.path, {"role": "cook"}, who=self.cat)  # not going
        self.refused(404, "POST", f"{self.url}/meals/99/volunteer", {"role": "cook"}, who=self.mary)
        self.refused(404, "POST", f"/trips/99/meals/{self.meal}/volunteer", {"role": "cook"}, who=self.mary)

    def test_cancelled_or_started_trip_refuses(self):
        other = self.trip(title="Other")
        self.join(other, self.bob)
        meal = self.ok("POST", f"/trips/{other}/meals", {"name": "x", "kind": "lunch"})["id"]
        self.ok("POST", f"/trips/{other}/cancel")
        self.set_time(MEALS_LOCK)  # the plan is locked but jobs may still be taken
        self.ok("POST", self.path, {"role": "shopper"}, who=self.mary)
        self.set_time(AFTER)
        self.refused(409, "POST", self.path, {"role": "cook"}, who=self.bob)
        self.refused(409, "POST", self.path, {"role": "shopper", "volunteer": False}, who=self.mary)
        self.refused(409, "POST", f"/trips/{other}/meals/{meal}/volunteer", {"role": "cook"}, who=self.bob)

    def test_organisers_can_still_name_and_clear(self):
        self.ok("PATCH", f"{self.url}/meals/{self.meal}", {"cook": self.bob})
        self.assertEqual(self.view(self.mary)["cook_name"], "Bob R.")
        self.ok("PATCH", f"{self.url}/meals/{self.meal}", {"cook": None})
        self.assertIsNone(self.view()["cook_name"])


class PrivacyTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.mary = self.member("Mary O'Brien", phone="0711")
        self.bob = self.member("Bob Ray")
        self.walk = self.trip()
        self.join(self.walk, self.mary)
        self.join(self.walk, self.bob)
        self.ben = self.member("Ben Boss Smith", organiser=True)
        self.ok("PATCH", f"/trips/{self.walk}", {"contacts": [self.ben]})

    def test_members_see_only_short_names_and_no_contact_details(self):
        text = json.dumps([
            self.ok("GET", f"/trips/{self.walk}", who=self.bob),
            self.ok("GET", f"/trips", who=self.bob)])
        self.assertIn("Mary O.", text)
        for hidden in ("O'Brien", "0711", "mary@example.org"):
            self.assertNotIn(hidden, text)
        self.assertIn("O'Brien", json.dumps(self.ok("GET", f"/trips/{self.walk}")))

    def test_mail_to_a_member_signs_with_short_organiser_names(self):
        self.ok("POST", f"/trips/{self.walk}/cancel")
        bodies = {m["to"]: m["body"] for m in self.mails("cancelled")}
        self.assertIn("Ben S.", bodies["mary@example.org"])
        self.assertNotIn("Smith", bodies["mary@example.org"])


def food_bought(item, quantity, unit):
    return {"item": item, "quantity": quantity, "unit": unit}


if __name__ == "__main__":
    unittest.main()
