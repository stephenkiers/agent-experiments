"""Copying a trip to set up the next one."""

import unittest

from support import NOW, START, ClubTest

NEXT = "2027-06-05T08:00:00Z"


class CopyTripTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann = self.member("Ann Lee")
        self.cat = self.member("Cat Roe", organiser=True)
        self.old = self.ok("POST", "/trips", {"title": "Peak walk", "starts_at": START, "places": 1,
                                              "meeting_point": "Station"})["id"]
        self.ok("PATCH", f"/trips/{self.old}", {"contacts": [self.cat]})

    def copy(self, trip, starts_at=NEXT):
        status, reply = self.call("POST", f"/trips/{trip}/copy", {"starts_at": starts_at})
        self.assertEqual(status, 201, reply)
        return reply["id"]

    def exported(self, trip):
        return next(t for t in self.ok("GET", "/export")["trips"] if t["id"] == trip)

    def test_copies_details_but_no_bookings(self):
        bob = self.member("Bob Day")
        self.join(self.old, self.ann)
        self.join(self.old, bob)
        before = self.exported(self.old)
        new = self.copy(self.old)
        self.assertNotEqual(new, self.old)
        copied = self.exported(new)
        for key in ("title", "places", "meeting_point", "contacts"):
            self.assertEqual(copied[key], before[key], key)
        self.assertEqual((copied["starts_at"], copied["going"], copied["waiting"], copied["cancelled"]),
                         (NEXT, [], [], False))
        self.assertEqual(self.exported(self.old), before)

    def test_copy_of_a_cancelled_or_past_trip_is_open(self):
        self.ok("POST", f"/trips/{self.old}/cancel")
        self.at("2027-05-02T08:00:00Z")
        new = self.copy(self.old)
        self.assertFalse(self.exported(new)["cancelled"])
        self.assertEqual(self.join(new, self.ann), {"status": "going"})

    def test_bad_start_times_are_refused_and_create_nothing(self):
        for body in [{}, {"starts_at": None}, {"starts_at": 5}, {"starts_at": "soon"},
                     {"starts_at": NOW}, {"starts_at": "2027-01-01T08:00:00Z"}]:
            with self.subTest(body=body):
                self.assertTrue(self.refused(400, "POST", f"/trips/{self.old}/copy", body))
        self.assertEqual(len(self.ok("GET", "/export")["trips"]), 1)

    def test_members_and_missing_trips(self):
        body = {"starts_at": NEXT}
        self.refused(403, "POST", f"/trips/{self.old}/copy", body, who=self.ann)
        self.refused(404, "POST", "/trips/99/copy", body)
        self.assertEqual(len(self.ok("GET", "/export")["trips"]), 1)

    def add_rooms_and_meals(self):
        self.join(self.old, self.ann)
        self.ok("PUT", f"/trips/{self.old}/rooms",
                {"rooms": [{"name": "Loft", "beds": 4, "accessible": True, "price": "12.50"}]})
        self.ok("POST", f"/trips/{self.old}/cabins/place", {"member_id": self.ann, "room": "Loft"})
        oats = [{"item": "Oats", "per_person": 80, "unit": "g"}]
        self.ok("POST", f"/trips/{self.old}/meals",
                {"name": "Porridge", "kind": "breakfast", "ingredients": oats,
                 "variants": {"vegan": oats}, "date": "2027-05-01", "cook": self.ann})

    def plan(self, trip):
        return self.ok("GET", "/export")["meal_plans"].get(str(trip), {}).get("meals", [])

    def copy_with(self, extras):
        status, reply = self.call("POST", f"/trips/{self.old}/copy", {"starts_at": NEXT, "with": extras})
        self.assertEqual(status, 201, reply)
        return reply["id"]

    def test_copies_only_what_is_asked_for(self):
        self.add_rooms_and_meals()
        before = self.ok("GET", "/export")
        for extras in (None, ["rooms"], ["meals"], ["rooms", "meals"]):
            with self.subTest(extras=extras):
                new = self.copy(self.old) if extras is None else self.copy_with(extras)
                hut, meals = self.exported(new)["hut"], self.plan(new)
                if "rooms" in (extras or []):
                    self.assertEqual(hut["rooms"], self.exported(self.old)["hut"]["rooms"])
                    for key in ("assigned", "told", "requests", "needs", "pins", "groups", "held"):
                        self.assertFalse(hut[key], key)
                else:
                    self.assertIsNone(hut)
                if "meals" in (extras or []):
                    [meal], [old] = meals, self.plan(self.old)
                    for key in ("name", "kind", "ingredients", "variants"):
                        self.assertEqual(meal[key], old[key], key)
                    self.assertEqual((meal["date"], meal["cook"], meal["shopper"], meal["skipped"]),
                                     (None, None, None, []))
                else:
                    self.assertEqual(meals, [])
        after = self.ok("GET", "/export")
        self.assertEqual(self.exported(self.old), before["trips"][0])
        self.assertEqual(after["meal_plans"][str(self.old)], before["meal_plans"][str(self.old)])

    def test_bad_with_is_refused_and_creates_nothing(self):
        for extras in (None, "rooms", [], ["beds"], ["rooms", 1], [["rooms"]], {"rooms": True}):
            with self.subTest(extras=extras):
                body = {"starts_at": NEXT, "with": extras}
                self.assertTrue(self.refused(400, "POST", f"/trips/{self.old}/copy", body))
        self.assertEqual(len(self.ok("GET", "/export")["trips"]), 1)


if __name__ == "__main__":
    unittest.main()
