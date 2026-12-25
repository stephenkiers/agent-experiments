"""Changing from one trip to another in one go."""

import unittest

from support import LATE, START, ClubTest

OTHER = "2027-06-12T08:00:00Z"


class TransferTest(ClubTest):
    def move(self, trip, to, who=1, **extra):
        return self.call("POST", f"/trips/{trip}/transfer", {"to": to, **extra}, who=who)

    def ok_move(self, trip, to, who=1, **extra):
        status, reply = self.move(trip, to, who, **extra)
        self.assertEqual(status, 200, reply)
        return reply

    def two(self, places=10, other_places=10):
        return self.trip(places=places), self.trip(places=other_places, starts_at=OTHER, title="June walk")

    def test_going_member_moves_to_a_free_place(self):
        ann, bob = self.members("Ann Lee", "Bob Ray")
        a, b = self.two()
        self.join(a, ann)
        self.join(a, bob)
        self.assertEqual(self.ok_move(a, b, who=ann), {"status": "going"})
        self.assertEqual(self.standing(a, ann), {"status": "none"})
        self.assertEqual(self.standing(a, bob), {"status": "going"})
        self.assertEqual(self.standing(b, ann), {"status": "going"})
        self.assertEqual([(m["kind"], m["to"]) for m in self.mails()], [("transferred", "ann@example.org")])

    def test_waiting_member_goes_on_the_other_waiting_list(self):
        ann, bob, cat = self.members("Ann Lee", "Bob Ray", "Cat Day")
        a, b = self.two(places=1, other_places=1)
        self.join(a, ann)
        self.join(a, bob)
        self.join(b, cat)
        self.assertEqual(self.ok_move(a, b, who=bob), {"status": "waiting", "position": 1})
        self.assertEqual(self.standing(a, bob), {"status": "none"})

    def test_the_place_left_behind_goes_to_the_first_waiting(self):
        ann, bob = self.members("Ann Lee", "Bob Ray")
        a, b = self.two(places=1)
        self.join(a, ann)
        self.join(a, bob)
        self.ok_move(a, b, who=ann)
        self.assertEqual(self.standing(a, bob), {"status": "going"})
        self.assertEqual(self.mailed("moved"), ["bob"])

    def test_guest_and_bed_go_along_but_answers_do_not(self):
        ann = self.member("Ann Lee")
        a, b = self.two()
        self.ok("POST", f"/trips/{a}/signup",
                {"guest_name": "Gus", "guest_diet": "vegan", "guest_allergies": ["nuts"], "bed": False}, who=ann)
        self.ok_move(a, b, who=ann)
        mine = self.ok("GET", "/export")
        booking = [x for x in mine["trips"] if x["id"] == b][0]["going"][0]
        self.assertEqual((booking["guest_name"], booking["guest_diet"], booking["guest_allergies"], booking["bed"]),
                         ("Gus", "vegan", ["nuts"], False))
        self.assertNotIn("answers", booking)

    def test_full_trip_refused_and_booking_kept_in_order(self):
        ann, bob, cat, dan = self.members("Ann Lee", "Bob Ray", "Cat Day", "Dan Poe")
        a, b = self.two(places=1, other_places=1)
        self.ok("PATCH", f"/trips/{b}", {"reserve_limit": 0})
        self.join(b, dan)
        self.join(a, ann)
        self.join(a, bob)
        self.join(a, cat)
        status, reply = self.move(a, b, who=bob)
        self.assertEqual(status, 409)
        self.assertTrue(reply["message"])
        self.assertEqual(self.standing(a, bob), {"status": "waiting", "position": 1})
        self.assertEqual(self.standing(a, cat), {"status": "waiting", "position": 2})

    def test_refusals(self):
        ann, bob = self.members("Ann Lee", "Bob Ray")
        a, b = self.two()
        c = self.trip(starts_at="2027-07-01T08:00:00Z")
        self.join(a, ann)
        self.join(b, ann)
        self.assertEqual(self.move(a, b, who=ann)[0], 409)      # already on the other
        self.assertEqual(self.move(a, c, who=bob)[0], 409)      # no booking here
        self.join(a, bob)
        self.ok("POST", f"/trips/{c}/cancel")
        self.assertEqual(self.move(a, c, who=bob)[0], 409)      # other cancelled
        self.assertEqual(self.standing(a, bob), {"status": "going"})
        self.ok("POST", f"/trips/{a}/cancel")
        d = self.trip(starts_at="2027-08-01T08:00:00Z")
        self.assertEqual(self.move(a, d, who=bob)[0], 409)      # this cancelled

    def test_started_trips_refuse(self):
        ann = self.member("Ann Lee")
        a, b = self.two()
        early = self.trip(starts_at="2027-04-01T13:00:00Z")
        self.join(early, ann)
        self.join(a, ann)
        self.at("2027-04-01T14:00:00Z")
        self.assertEqual(self.move(early, b, who=ann)[0], 409)
        self.assertEqual(self.move(a, early, who=ann)[0], 409)

    def test_bad_requests_and_missing_things(self):
        ann = self.member("Ann Lee")
        a, b = self.two()
        self.join(a, ann)
        path = f"/trips/{a}/transfer"
        for body in [{}, {"to": None}, {"to": "2"}, {"to": True}, {"to": 1.5}, {"to": a}]:
            with self.subTest(body=body):
                self.refused(400, "POST", path, body, who=ann)
        self.refused(404, "POST", path, {"to": 99}, who=ann)
        self.refused(404, "POST", "/trips/99/transfer", {"to": b}, who=ann)
        self.refused(404, "POST", path, {"to": b, "member_id": 99})

    def test_member_cannot_move_someone_else(self):
        ann, bob = self.members("Ann Lee", "Bob Ray")
        a, b = self.two()
        self.join(a, bob)
        self.refused(403, "POST", f"/trips/{a}/transfer", {"to": b, "member_id": bob}, who=ann)
        self.assertEqual(self.standing(a, bob), {"status": "going"})

    def test_organiser_moves_someone_and_they_get_one_mail(self):
        ann = self.member("Ann Lee")
        a, b = self.two()
        self.join(a, ann)
        self.assertEqual(self.ok_move(a, b, member_id=ann), {"status": "going"})
        self.assertEqual([m["kind"] for m in self.mails()], ["transferred"])
        mail = self.mails()[0]
        self.assertEqual(mail["to"], "ann@example.org")
        self.assertIn("Peak walk", mail["subject"] + mail["body"])
        self.assertIn("June walk", mail["subject"] + mail["body"])
        self.assertIn("going", mail["body"])

    def test_organiser_moves_waiting_member_and_mail_says_waiting(self):
        ann, bob = self.members("Ann Lee", "Bob Ray")
        a, b = self.two(places=1, other_places=1)
        self.join(a, ann)
        self.join(a, bob)
        self.join(b, ann)
        self.leave(b, ann)
        self.join(b, ann)
        self.assertEqual(self.ok_move(a, b, member_id=bob), {"status": "waiting", "position": 1})
        self.assertEqual(self.mailed("transferred"), ["bob"])
        self.assertIn("waiting", self.mails("transferred")[0]["body"])
        self.assertEqual(self.mailed("waiting") + self.mailed("booked") + self.mailed("dropped"), [])

    def test_deposit_goes_along_unless_one_is_there(self):
        ann, bob = self.members("Ann Lee", "Bob Ray")
        a, b = self.two()
        self.join(a, ann)
        self.join(a, bob)
        for who in (ann, bob):
            self.ok("POST", f"/trips/{a}/deposits", {"member_id": who, "held_by": 1, "amount": "5.00"})
        self.ok_move(a, b, who=ann)
        self.assertEqual(self.ok("GET", f"/trips/{b}/deposits", who=ann)["paid_pence"], 500)
        self.assertEqual(self.ok("GET", f"/trips/{a}/deposits")["deposits"][0]["paid_pence"], 500)  # bob's stays
        self.assertEqual([p["member_id"] for p in self.ok("GET", f"/trips/{a}/deposits")["deposits"]
                          if p["paid_pence"]], [bob])

    def test_deposit_already_there_both_stay(self):
        ann = self.member("Ann Lee")
        a, b = self.two()
        self.join(a, ann)
        self.join(b, ann)
        self.ok("POST", f"/trips/{a}/deposits", {"member_id": ann, "held_by": 1, "amount": "5.00"})
        self.ok("POST", f"/trips/{b}/deposits", {"member_id": ann, "held_by": 1, "amount": "7.00"})
        self.leave(b, ann)
        self.ok_move(a, b, who=ann)
        self.assertEqual(self.ok("GET", f"/trips/{b}/deposits", who=ann)["paid_pence"], 700)
        self.assertEqual(self.ok("GET", f"/trips/{a}/deposits")["deposits"][0]["paid_pence"], 500)

    def test_late_move_shares_costs_like_a_late_dropout(self):
        ann, bob = self.members("Ann Lee", "Bob Ray")
        a, b = self.two()
        self.join(a, ann)
        self.join(a, bob)
        self.ok("POST", f"/trips/{a}/costs", {"description": "Hut", "amount": 30}, who=ann)
        self.at(LATE)
        self.ok_move(a, b, who=bob)
        shares = self.ok("GET", f"/trips/{a}/settlement", who=bob)["shares"]
        self.assertEqual(shares[0]["owes_pence"], 1500)

    def test_early_move_shares_nothing(self):
        ann, bob = self.members("Ann Lee", "Bob Ray")
        a, b = self.two()
        self.join(a, ann)
        self.join(a, bob)
        self.ok("POST", f"/trips/{a}/costs", {"description": "Hut", "amount": 30}, who=ann)
        self.ok_move(a, b, who=bob)
        self.refused(403, "GET", f"/trips/{a}/costs", who=bob)


if __name__ == "__main__":
    unittest.main()
