"""Copying a trip."""

import unittest

from support import START, ClubTest

LATER = "2027-06-01T08:00:00Z"


class CopyTripTest(ClubTest):
    def test_copy_keeps_details_and_nobody_is_booked(self):
        (ann,) = self.members("Ann Lee")
        boss2 = self.member("Cy Organiser", organiser=True)
        trip = self.ok("POST", "/trips", {"title": "Ridge", "starts_at": START, "places": 7,
                                          "meeting_point": "Church"})["id"]
        self.ok("PATCH", f"/trips/{trip}", {"contacts": [1, boss2]})
        self.join(trip, ann)
        self.ok("POST", f"/trips/{trip}/cancel")
        new = self.ok("POST", f"/trips/{trip}/copy", {"starts_at": LATER})["id"]
        self.assertNotEqual(new, trip)
        copy = self.ok("GET", f"/trips/{new}")
        self.assertEqual((copy["title"], copy["places"], copy["meeting_point"], copy["starts_at"]),
                         ("Ridge", 7, "Church", LATER))
        self.assertFalse(copy["cancelled"])
        exported = {t["id"]: t for t in self.ok("GET", "/export")["trips"]}
        self.assertEqual(exported[new]["contacts"], [1, boss2])
        self.assertEqual(exported[new]["going"] + exported[new]["waiting"], [])
        self.assertTrue(exported[trip]["cancelled"])
        self.assertEqual(len(exported[trip]["going"]), 1)

    def furnished_trip(self):
        """A trip with rooms and a meal, and everything about who was there filled in."""
        ann, bob = self.members("Ann Lee", "Bob Ray")
        trip = self.trip()
        self.join(trip, ann)
        self.join(trip, bob)
        self.ok("PUT", f"/trips/{trip}/rooms", {"rooms": [
            {"name": "Loft", "beds": 4, "price": "12.50"}, {"name": "Den", "beds": 2, "accessible": True}]})
        self.ok("POST", f"/trips/{trip}/cabins/place", {"member_id": ann, "room": "Den"})
        self.ok("POST", f"/trips/{trip}/cabins/together", {"member_ids": [ann, bob]})
        self.ok("POST", f"/trips/{trip}/bunkmates", {"with": ["bob@example.org"], "accessible": True}, who=ann)
        self.ok("POST", f"/trips/{trip}/cabins/hold")
        item = {"item": "Oats", "per_person": 80, "unit": "g", "allergens": ["gluten"]}
        first = self.ok("POST", f"/trips/{trip}/meals", {"name": "Spare", "kind": "breakfast"})["id"]
        meal = self.ok("POST", f"/trips/{trip}/meals", {
            "name": "Porridge", "kind": "breakfast", "ingredients": [item], "variants": {"vegan": [item]},
            "date": "2027-05-01", "cook": ann, "shopper": bob})["id"]
        self.ok("DELETE", f"/trips/{trip}/meals/{first}")
        self.ok("POST", f"/trips/{trip}/meals/{meal}/attendance", {"eating": False}, who=bob)
        self.ok("POST", f"/trips/{trip}/shopping/done", {}, who=bob)
        return trip

    def copy(self, trip, **extra):
        return self.ok("POST", f"/trips/{trip}/copy", {"starts_at": LATER, **extra})["id"]

    def saved(self, trip):
        data = self.ok("GET", "/export")
        record = next(t for t in data["trips"] if t["id"] == trip)
        return record["hut"], data["meal_plans"].get(str(trip))

    def test_rooms_and_meals_are_copied_empty_and_the_original_is_unchanged(self):
        trip = self.furnished_trip()
        before = self.saved(trip)
        new = self.copy(trip, **{"with": ["rooms", "meals"]})
        self.assertEqual(self.saved(trip), before)
        hut, plan = self.saved(new)
        self.assertEqual(hut["rooms"], before[0]["rooms"])
        for key in ("assigned", "told", "requests", "needs", "pins", "groups", "held"):
            self.assertFalse(hut[key], key)
        (meal,), (old,) = plan["meals"], before[1]["meals"]
        for key in ("name", "kind", "ingredients", "variants"):
            self.assertEqual(meal[key], old[key])
        self.assertEqual((meal["date"], meal["cook"], meal["shopper"], meal["skipped"]), (None, None, None, []))
        self.assertIsNone(plan["shopped"])
        self.assertIsNone(plan["shopping_cost_id"])
        added = self.ok("POST", f"/trips/{new}/meals", {"name": "Soup", "kind": "dinner"})["id"]
        self.assertNotEqual(added, meal["id"])

    def test_only_what_is_asked_for_is_copied(self):
        trip = self.furnished_trip()
        hut, plan = self.saved(self.copy(trip))
        self.assertEqual((hut, plan), (None, None))
        hut, plan = self.saved(self.copy(trip, **{"with": ["rooms"]}))
        self.assertEqual((len(hut["rooms"]), plan), (2, None))
        hut, plan = self.saved(self.copy(trip, **{"with": ["meals"]}))
        self.assertEqual((hut, len(plan["meals"])), (None, 1))

    def test_nothing_to_copy(self):
        hut, plan = self.saved(self.copy(self.trip(), **{"with": ["rooms", "meals"]}))
        self.assertEqual((hut, plan), (None, None))

    def test_bad_with(self):
        trip = self.trip()
        for given in (None, "rooms", [], ["beds"], ["rooms", "costs"], [1], [["rooms"]], {"rooms": True}):
            self.assertTrue(self.refused(400, "POST", f"/trips/{trip}/copy", {"starts_at": LATER, "with": given}))
        self.assertEqual(len(self.ok("GET", "/trips")["trips"]), 1)

    def test_members_refused(self):
        (ann,) = self.members("Ann Lee")
        trip = self.trip()
        self.refused(403, "POST", f"/trips/{trip}/copy", {"starts_at": LATER}, who=ann)
        self.assertEqual(len(self.ok("GET", "/trips")["trips"]), 1)

    def test_bad_start_times(self):
        trip = self.trip()
        for body in ({}, {"starts_at": None}, {"starts_at": "soon"}, {"starts_at": 5},
                     {"starts_at": "2020-01-01T08:00:00Z"}):
            self.assertTrue(self.refused(400, "POST", f"/trips/{trip}/copy", body))
        self.refused(400, "POST", f"/trips/{trip}/copy", {"starts_at": "2027-04-01T12:00:00Z"})
        self.assertEqual(len(self.ok("GET", "/trips")["trips"]), 1)

    def test_missing_trip(self):
        self.refused(404, "POST", "/trips/99/copy", {"starts_at": LATER})


if __name__ == "__main__":
    unittest.main()
