"""Changing to another trip."""

import unittest

from support import LATE, START, ClubTest

OTHER = "2027-05-12T08:00:00Z"


class TransferTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.a = self.trip(places=2)
        self.b = self.trip(places=2, title="Later walk")
        self.url = f"/trips/{self.a}/transfer"

    def go(self, body=None, who=None, **kw):
        return self.ok("POST", self.url, body or {"to": self.b}, **({"who": who} if who else {}))

    def test_going_moves_with_guest_and_bed(self):
        self.ok("POST", f"/trips/{self.a}/signup",
                {"guest_name": "Gus", "guest_diet": "vegan", "bed": False}, who=self.ann)
        self.assertEqual(self.go(who=self.ann), {"status": "going"})
        self.assertEqual(self.standing(self.a, self.ann)["status"], "none")
        self.assertEqual(self.standing(self.b, self.ann)["status"], "going")
        data = self.ok("GET", "/export")
        book = next(t for t in data["trips"] if t["id"] == self.b)["going"][0]
        self.assertEqual((book["guest_name"], book["guest_diet"], book["bed"]), ("Gus", "vegan", False))
        self.assertEqual(self.mailed("transferred"), ["ann"])
        self.assertEqual(self.mails(), [m for m in self.mails() if m["kind"] not in ("booked", "dropped")])

    def test_waiting_moves_and_may_wait(self):
        self.join(self.a, self.ann)
        self.join(self.a, self.bob)
        self.join(self.a, self.cat)
        self.ok("PATCH", f"/trips/{self.b}", {"places": 1})
        self.join(self.b, self.bob)
        self.assertEqual(self.go(who=self.cat), {"status": "waiting", "position": 1})
        self.assertEqual(self.standing(self.a, self.cat)["status"], "none")

    def test_refused_leaves_everything(self):
        self.join(self.a, self.ann)
        self.join(self.a, self.bob)
        self.join(self.a, self.cat)  # waiting
        self.ok("POST", f"/trips/{self.b}/cancel")
        self.refused(409, "POST", self.url, {"to": self.b}, who=self.bob)
        self.assertEqual(self.standing(self.a, self.bob)["status"], "going")
        self.assertEqual(self.standing(self.a, self.cat), {"status": "waiting", "position": 1})

    def test_other_refusals(self):
        self.refused(409, "POST", self.url, {"to": self.b}, who=self.ann)  # no booking
        self.join(self.a, self.ann)
        self.join(self.b, self.ann)
        self.refused(409, "POST", self.url, {"to": self.b}, who=self.ann)  # already booked there
        for bad in [None, "2", True, 1.5, self.a]:
            self.refused(400, "POST", self.url, {"to": bad}, who=self.ann)
        self.refused(400, "POST", self.url, {}, who=self.ann)
        self.refused(404, "POST", self.url, {"to": 999}, who=self.ann)
        self.refused(404, "POST", "/trips/999/transfer", {"to": self.b}, who=self.ann)
        self.refused(403, "POST", self.url, {"to": self.b, "member_id": self.ann}, who=self.bob)
        self.refused(404, "POST", self.url, {"to": self.b, "member_id": 999})

    def test_started_trip(self):
        self.join(self.a, self.ann)
        self.set_time("2027-05-01T09:00:00Z")
        self.refused(409, "POST", self.url, {"to": self.b}, who=self.ann)

    def test_dropping_passes_on_place(self):
        self.join(self.a, self.ann)
        self.join(self.a, self.bob)
        self.join(self.a, self.cat)
        self.go(who=self.ann)
        self.assertEqual(self.standing(self.a, self.cat)["status"], "going")
        self.assertIn("cat", self.mailed("moved"))

    def test_late_leaving_is_a_late_drop(self):
        self.join(self.a, self.ann)
        self.join(self.a, self.bob)
        self.set_time(LATE)
        self.go(who=self.bob)
        sheet = self.ok("GET", "/export")["ledgers"][str(self.a)]
        self.assertEqual([d["member_id"] for d in sheet["late_drops"]], [self.bob])

    def test_deposit_goes_along(self):
        self.join(self.a, self.ann)
        self.ok("PATCH", f"/trips/{self.a}", {"deposit": "10"})
        self.ok("POST", f"/trips/{self.a}/deposits", {"member_id": self.ann, "held_by": 1, "amount": "10"})
        self.go(who=self.ann)
        data = self.ok("GET", "/export")
        trips = {t["id"]: t for t in data["trips"]}
        self.assertEqual(trips[self.a]["deposits"], {})
        self.assertEqual(trips[self.b]["deposits"][str(self.ann)]["amount_pence"], 1000)

    def test_deposit_stays_when_one_is_there(self):
        self.join(self.a, self.ann)
        self.join(self.b, self.bob)
        for t in (self.a, self.b):
            self.ok("PATCH", f"/trips/{t}", {"deposit": "10"})
        self.ok("POST", f"/trips/{self.a}/deposits", {"member_id": self.ann, "held_by": 1, "amount": "10"})
        self.go(who=self.ann)
        trips = {t["id"]: t for t in self.ok("GET", "/export")["trips"]}
        self.assertIn(str(self.ann), trips[self.b]["deposits"])

    def test_answers_do_not_go(self):
        self.ok("PATCH", f"/trips/{self.a}", {"questions": [{"text": "Car?", "required": False}]})
        self.join(self.a, self.ann)
        self.go(who=self.ann)
        trips = {t["id"]: t for t in self.ok("GET", "/export")["trips"]}
        self.assertEqual(trips[self.a]["answers"], {})
        self.assertEqual(trips[self.b]["answers"], {})

    def test_organiser_moving_someone_mails_once(self):
        self.join(self.a, self.ann)
        self.join(self.a, self.bob)
        self.join(self.a, self.cat)
        self.ok("POST", self.url, {"to": self.b, "member_id": self.ann})
        self.assertEqual(self.mailed("transferred"), ["ann"])
        self.assertEqual(self.mailed("booked") + self.mailed("dropped") + self.mailed("waiting"), [])
        mail = self.mails("transferred")[0]
        self.assertIn("Later walk", mail["body"] if "body" in mail else str(mail))
        self.assertIn("going", str(mail))
        self.assertEqual(self.mailed("moved"), ["cat"])
        self.assertEqual(self.ok("GET", "/export")["log"][-1]["action"], "moved a member to another trip")

    def test_own_move_is_mailed_to_them(self):
        self.join(self.a, self.ann)
        self.go(who=self.ann)
        self.assertEqual(self.mailed("transferred"), ["ann"])


if __name__ == "__main__":
    unittest.main()
