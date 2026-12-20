"""Copying a trip to set up the next one."""

import unittest

from support import NOW, START, ClubTest

NEXT = "2027-06-05T08:00:00Z"


class CopyTripTest(ClubTest):
    def copy(self, trip, starts_at=NEXT, **extra):
        status, reply = self.call("POST", f"/trips/{trip}/copy", {"starts_at": starts_at, **extra})
        self.assertEqual(status, 201, reply)
        return reply["id"]

    def test_copy_takes_the_details_but_no_bookings(self):
        ann = self.member("Ann Lee")
        cat = self.member("Cat Day", organiser=True)
        trip = self.trip(places=1)
        self.ok("PATCH", f"/trips/{trip}", {"meeting_point": "Station", "contacts": [cat, 1]})
        self.join(trip, ann)
        self.join(trip, cat)
        new = self.copy(trip)
        self.assertNotEqual(new, trip)
        view = self.ok("GET", f"/trips/{new}")
        self.assertEqual(
            {key: view[key] for key in ("title", "places", "meeting_point", "contacts", "starts_at",
                                        "places_taken", "cancelled", "going", "waiting")},
            {"title": "Peak walk", "places": 1, "meeting_point": "Station", "contacts": [cat, 1],
             "starts_at": NEXT, "places_taken": 0, "cancelled": False, "going": [], "waiting": []})
        self.assertEqual(self.standing(trip, ann), {"status": "going"})

    def test_copy_of_a_cancelled_past_trip_is_open(self):
        trip = self.trip()
        self.ok("POST", f"/trips/{trip}/cancel")
        self.at("2027-05-02T08:00:00Z")
        new = self.copy(trip)
        self.assertFalse(self.ok("GET", f"/trips/{new}")["cancelled"])
        self.assertEqual(self.join(new, self.member("Ann Lee")), {"status": "going"})

    def test_refusals_make_no_trip(self):
        ann = self.member("Ann Lee")
        trip = self.trip()
        path = f"/trips/{trip}/copy"
        for body in [{}, {"starts_at": None}, {"starts_at": ""}, {"starts_at": "soon"},
                     {"starts_at": 5}, {"starts_at": NOW}, {"starts_at": "2027-03-01T08:00:00Z"}]:
            with self.subTest(body=body):
                self.assertTrue(self.refused(400, "POST", path, body))
        self.refused(403, "POST", path, {"starts_at": START}, who=ann)
        self.refused(404, "POST", "/trips/99/copy", {"starts_at": START})
        self.assertEqual(len(self.ok("GET", "/trips?past=1")["trips"]), 1)

    def furnished_trip(self):
        """A trip with rooms and meals, all of them in use."""
        ann, bob = self.members("Ann Lee", "Bob Ray")
        trip = self.trip()
        self.join(trip, ann)
        self.join(trip, bob)
        self.ok("PUT", f"/trips/{trip}/rooms", {"rooms": [
            {"name": "Loft", "beds": 4, "price": "12.50"}, {"name": "Den", "beds": 2, "accessible": True}]})
        self.ok("POST", f"/trips/{trip}/cabins/place", {"member_id": ann, "room": "Den"})
        self.ok("POST", f"/trips/{trip}/cabins/together", {"member_ids": [ann, bob]})
        self.ok("POST", f"/trips/{trip}/cabins/hold")
        oats = {"item": "oats", "per_person": 80, "unit": "g"}
        rice = {"item": "rice", "per_person": 90, "unit": "g"}
        first = self.ok("POST", f"/trips/{trip}/meals", {"name": "Spare", "kind": "dinner"})["id"]
        self.ok("POST", f"/trips/{trip}/meals", {
            "name": "Risotto", "kind": "dinner", "ingredients": [rice], "date": "2027-05-02"})
        porridge = self.ok("POST", f"/trips/{trip}/meals", {
            "name": "Porridge", "kind": "breakfast", "ingredients": [oats], "variants": {"vegan": [rice]},
            "date": "2027-05-01", "cook": ann, "shopper": bob})["id"]
        self.ok("DELETE", f"/trips/{trip}/meals/{first}")
        self.ok("POST", f"/trips/{trip}/meals/{porridge}/attendance", {"eating": False}, who=ann)
        self.ok("POST", f"/trips/{trip}/shopping/done", {})
        return trip

    def parts(self, trip):
        return (self.ok("GET", f"/trips/{trip}/cabins"), self.ok("GET", f"/trips/{trip}/meals")["meals"],
                self.ok("GET", f"/trips/{trip}/shopping"))

    def test_copy_without_with_has_no_rooms_or_meals(self):
        new = self.copy(self.furnished_trip())
        rooms, meals, _ = self.parts(new)
        self.assertEqual((rooms["rooms"], meals), ([], []))

    def test_copy_with_rooms_and_meals(self):
        trip = self.furnished_trip()
        before = self.parts(trip)
        new = self.copy(trip, **{"with": ["rooms", "meals"]})
        rooms, meals, shopping = self.parts(new)
        self.assertEqual(rooms, {"rooms": [
            {"name": "Loft", "beds": 4, "accessible": False, "price_pence": 1250, "occupants": []},
            {"name": "Den", "beds": 2, "accessible": True, "price_pence": None, "occupants": []}],
            "unplaced": [], "held": False})
        kept = ("name", "kind", "ingredients", "variants")
        self.assertEqual([[m[k] for k in kept] for m in meals], [[m[k] for k in kept] for m in before[1]])
        self.assertEqual([(m["id"], m["date"], m["cook"], m["shopper"]) for m in meals],
                         [(1, None, None, None), (2, None, None, None)])
        self.assertFalse(shopping["shopped"])
        hut = self.office.record.trips[new].hut
        self.assertEqual((hut.pins, hut.groups), ({}, []))
        self.assertEqual([m.skipped for m in self.office.record.meal_plans[new].meals], [[], []])
        self.assertEqual(self.parts(trip), before)
        added = self.ok("POST", f"/trips/{new}/meals", {"name": "Soup", "kind": "dinner"})["id"]
        self.assertEqual(added, 3)

    def test_copy_with_only_one_of_them(self):
        trip = self.furnished_trip()
        for wanted, counts in (("rooms", (2, 0)), ("meals", (0, 2))):
            with self.subTest(wanted=wanted):
                rooms, meals, _ = self.parts(self.copy(trip, **{"with": [wanted]}))
                self.assertEqual((len(rooms["rooms"]), len(meals)), counts)

    def test_copy_with_both_of_a_bare_trip(self):
        new = self.copy(self.trip(), **{"with": ["rooms", "meals"]})
        rooms, meals, _ = self.parts(new)
        self.assertEqual((rooms["rooms"], meals), ([], []))

    def test_bad_with_is_refused_and_makes_no_trip(self):
        trip = self.trip()
        for wanted in (None, "rooms", [], ["beds"], ["rooms", "bookings"], [1], [["rooms"]], {"rooms": True}, True):
            with self.subTest(wanted=wanted):
                self.assertTrue(self.refused(400, "POST", f"/trips/{trip}/copy", {"starts_at": NEXT, "with": wanted}))
        self.assertEqual(len(self.ok("GET", "/trips?past=1")["trips"]), 1)


if __name__ == "__main__":
    unittest.main()
