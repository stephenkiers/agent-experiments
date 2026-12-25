"""Taking a guest off a booking."""

import unittest

from support import AFTER, LATE, NOW, START, ClubTest


class GuestOffTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat, self.dan = self.members("Ann Lee", "Bob Ray", "Cat Fox", "Dan Poe")
        self.walk = self.trip(places=3)
        self.url = f"/trips/{self.walk}"

    def off(self, who, **body):
        return self.call("POST", self.url + "/guest/remove", body, who=who)

    def guest_of(self, member):
        view = self.ok("GET", self.url)
        row = next((r for r in view["going"] + view["waiting"] if r["member_id"] == member), None)
        return row and row.get("guest_name")

    def test_going_keeps_place_and_passes_it_on(self):
        self.join(self.walk, self.ann, guest="Gus")
        self.join(self.walk, self.bob)           # 3 places: all used
        self.join(self.walk, self.cat)           # waiting
        self.assertEqual(self.off(self.ann), (200, {"status": "going"}))
        self.assertIsNone(self.guest_of(self.ann))
        self.assertEqual(self.standing(self.walk, self.cat)["status"], "going")
        self.assertEqual(self.mailed("moved"), ["cat"])
        self.assertEqual(self.mailed("guest_off"), ["ann"])
        view = self.ok("GET", self.url)
        self.assertEqual([r["member_id"] for r in view["going"]], [self.ann, self.bob, self.cat])

    def test_waiting_keeps_position(self):
        self.join(self.walk, self.ann, guest="Gus")
        self.join(self.walk, self.bob)
        self.join(self.walk, self.cat)
        self.join(self.walk, self.dan, guest="Dee")
        self.assertEqual(self.standing(self.walk, self.dan)["position"], 2)
        self.assertEqual(self.off(self.dan), (200, {"status": "waiting", "position": 2}))
        self.assertIsNone(self.guest_of(self.dan))

    def test_waiting_goes_at_once_when_it_fits(self):
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.join(self.walk, self.cat, guest="Cy")   # needs two: one free, so waits
        self.assertNotEqual(self.standing(self.walk, self.cat)["status"], "going")
        self.assertEqual(self.off(self.cat), (200, {"status": "going"}))
        self.assertEqual(self.mailed("moved"), ["cat"])

    def test_refusals(self):
        self.refused(409, "POST", self.url + "/guest/remove", {}, who=self.ann)      # no booking
        self.join(self.walk, self.ann)
        self.refused(409, "POST", self.url + "/guest/remove", {}, who=self.ann)      # no guest
        self.refused(403, "POST", self.url + "/guest/remove", {"member_id": self.ann}, who=self.bob)
        self.refused(404, "POST", "/trips/99/guest/remove", {}, who=self.ann)
        self.refused(404, "POST", self.url + "/guest/remove", {"member_id": 99})
        self.refused(400, "POST", self.url + "/guest/remove", {"member_id": "x"})

    def test_cancelled_and_started(self):
        self.join(self.walk, self.ann, guest="Gus")
        self.ok("POST", self.url + "/cancel", {})
        self.refused(409, "POST", self.url + "/guest/remove", {}, who=self.ann)
        self.ok("POST", self.url + "/restore", {})
        self.assertEqual(self.guest_of(self.ann), "Gus")
        self.set_time(AFTER)
        self.refused(409, "POST", self.url + "/guest/remove", {}, who=self.ann)

    def test_after_closing(self):
        (self.data / "config.json").write_text('{"signup_closes_hours": 48}')
        self.open()
        self.join(self.walk, self.ann, guest="Gus")
        self.set_time(LATE)
        self.assertEqual(self.off(self.ann)[0], 200)

    def test_last_hours_place_is_passed_on(self):
        self.join(self.walk, self.ann, guest="Gus")
        self.join(self.walk, self.bob)
        self.join(self.walk, self.cat)
        self.set_time(LATE)
        self.off(self.ann)
        self.assertEqual(self.standing(self.walk, self.cat)["status"], "offered")
        self.assertEqual(self.mailed("offer"), ["cat"])

    def test_organiser_for_another_is_mailed_and_logged(self):
        self.join(self.walk, self.ann, guest="Gus")
        self.assertEqual(self.off(1, member_id=self.ann), (200, {"status": "going"}))
        self.assertEqual(self.mailed("guest_off"), ["ann"])
        mail = self.mails("guest_off")[0]
        self.assertIn("Gus", mail["body"])
        self.assertIn("Peak walk", mail["body"])
        self.assertEqual(len(self.mails("guest_off")), 1)
        entry = self.ok("GET", "/log")["log"][-1]
        self.assertEqual((entry["action"], entry["member"], entry["trip_id"]),
                         ("took a guest off a member's booking", "ann@example.org", self.walk))

    def test_nothing_logged_or_mailed_when_refused_or_own(self):
        self.join(self.walk, self.ann)
        before = len(self.ok("GET", "/log")["log"])
        self.refused(409, "POST", self.url + "/guest/remove", {"member_id": self.ann})
        self.assertEqual([e["refused"] is None for e in self.ok("GET", "/log")["log"][before:]], [False])
        self.assertEqual(self.mails("guest_off"), [])
        self.assertEqual(self.mails("dropout_alert"), [])

    def test_costs_shared_without_the_guest(self):
        self.join(self.walk, self.ann, guest="Gus")
        self.join(self.walk, self.bob)
        self.ok("POST", self.url + "/costs", {"description": "Hut", "amount": "30"})
        self.assertEqual(self.ok("GET", "/accounts")["trips"][0]["people"], 3)
        self.off(self.ann)
        self.assertEqual(self.ok("GET", "/accounts")["trips"][0]["people"], 2)
        self.assertEqual(self.ok("GET", "/accounts")["trips"][0]["per_person_pence"], 1500)

    def test_bring_another_later(self):
        self.join(self.walk, self.ann, guest="Gus")
        self.off(self.ann)
        self.ok("POST", self.url + "/signup", {"guest_name": "Hal"}, who=self.ann)
        self.assertEqual(self.guest_of(self.ann), "Hal")
        self.assertEqual(self.off(self.ann), (200, {"status": "going"}))
        self.refused(409, "POST", self.url + "/guest/remove", {}, who=self.ann)


if __name__ == "__main__":
    unittest.main()
