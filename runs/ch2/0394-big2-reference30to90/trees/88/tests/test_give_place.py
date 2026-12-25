"""Giving a place to a friend: `POST /trips/{id}/give` and `POST /trips/{id}/take`."""

import json
import unittest

from support import AFTER, LATE, START, ClubTest


class GivePlaceTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cy, self.di = self.members("Ann Lee", "Bob Ray", "Cy Poe", "Di Fox")
        self.walk = self.trip(places=3)

    def give(self, who, to, trip=None):
        return self.ok("POST", f"/trips/{trip or self.walk}/give", {"to": to}, who=who)

    def take(self, who, trip=None):
        return self.ok("POST", f"/trips/{trip or self.walk}/take", {}, who=who)

    def offered_by(self, who, trip=None):
        return self.ok("GET", f"/trips/{trip or self.walk}", who=who)["offered_by"]

    # ----- giving -------------------------------------------------------------------------------

    def test_give_mails_the_member_and_changes_nothing_else(self):
        self.join(self.walk, self.ann)
        self.assertEqual(self.give(self.ann, "bob@example.org"), {})
        self.assertEqual(self.mailed("place_given"), ["bob"])
        body = self.mails("place_given")[0]["body"]
        self.assertIn("Ann Lee", body)
        self.assertIn("Peak walk", body)
        self.assertEqual(self.standing(self.walk, self.ann), {"status": "going"})
        self.assertEqual(self.standing(self.walk, self.bob), {"status": "none"})
        self.assertEqual(self.offered_by(self.bob), "Ann Lee")
        self.assertIsNone(self.offered_by(self.ann))
        listed = self.ok("GET", "/trips", who=self.bob)["trips"]
        self.assertEqual(listed[0]["offered_by"], "Ann Lee")

    def test_address_is_matched_loosely_and_unknown_or_going_is_the_same_answer(self):
        self.join(self.walk, self.ann)
        self.join(self.walk, self.cy)
        self.assertEqual(self.give(self.ann, "  BOB@Example.org "), {})
        self.assertEqual(self.mailed("place_given"), ["bob"])
        self.assertEqual(self.give(self.ann, "nobody@example.org"), {})
        self.assertEqual(self.give(self.ann, "cy@example.org"), {})
        self.assertEqual(self.mailed("place_given"), ["bob"])
        self.assertIsNone(self.offered_by(self.cy))

    def test_a_waiting_member_may_be_offered_the_place(self):
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.join(self.walk, self.cy)
        self.join(self.walk, self.di)
        self.assertEqual(self.standing(self.walk, self.di)["status"], "waiting")
        self.give(self.ann, "di@example.org")
        self.assertEqual(self.mailed("place_given"), ["di"])

    def test_offering_again_changes_nothing_and_another_takes_it_back_quietly(self):
        self.join(self.walk, self.ann)
        self.give(self.ann, "bob@example.org")
        self.give(self.ann, "bob@example.org")
        self.assertEqual(self.mailed("place_given"), ["bob"])
        self.give(self.ann, "cy@example.org")
        self.assertEqual(self.mailed("place_given"), ["bob", "cy"])
        self.assertIsNone(self.offered_by(self.bob))
        self.assertEqual(self.offered_by(self.cy), "Ann Lee")
        self.refused(409, "POST", f"/trips/{self.walk}/take", {}, who=self.bob)
        self.give(self.ann, None)
        self.assertIsNone(self.offered_by(self.cy))
        self.assertEqual(len(self.mails()), 2)

    def test_refusals(self):
        self.join(self.walk, self.ann)
        url = f"/trips/{self.walk}/give"
        self.assertTrue(self.refused(409, "POST", url, {"to": "ann@example.org"}, who=self.bob))
        self.assertTrue(self.refused(409, "POST", url, {"to": None}, who=self.bob))
        self.assertTrue(self.refused(400, "POST", url, {"to": "ann@example.org"}, who=self.ann))
        for bad in ({}, {"to": 5}, {"to": True}, {"to": ["bob@example.org"]}):
            self.assertTrue(self.refused(400, "POST", url, bad, who=self.ann))
        self.refused(404, "POST", "/trips/99/give", {"to": "bob@example.org"}, who=self.ann)
        self.refused(404, "POST", "/trips/99/take", {}, who=self.ann)
        self.assertEqual(self.mails("place_given"), [])

    def test_cancelled_and_started_trips_refuse(self):
        self.join(self.walk, self.ann)
        self.give(self.ann, "bob@example.org")
        self.ok("POST", f"/trips/{self.walk}/cancel")
        self.assertIsNone(self.offered_by(self.bob))
        self.refused(409, "POST", f"/trips/{self.walk}/give", {"to": "cy@example.org"}, who=self.ann)
        self.refused(409, "POST", f"/trips/{self.walk}/take", {}, who=self.bob)
        other = self.trip()
        self.join(other, self.ann)
        self.give(self.ann, "bob@example.org", other)
        self.at(AFTER)
        self.refused(409, "POST", f"/trips/{other}/give", {"to": "cy@example.org"}, who=self.ann)
        self.refused(409, "POST", f"/trips/{other}/take", {}, who=self.bob)

    # ----- taking -------------------------------------------------------------------------------

    def test_take_goes_in_the_givers_stead_at_their_place_in_the_order(self):
        for who in (self.ann, self.bob, self.cy):
            self.join(self.walk, who)
        self.give(self.bob, "di@example.org")
        self.assertEqual(self.take(self.di), {"status": "going"})
        going = self.ok("GET", f"/trips/{self.walk}")["going"]
        self.assertEqual([line["name"] for line in going], ["Ann Lee", "Di Fox", "Cy Poe"])
        self.assertEqual(self.standing(self.walk, self.bob), {"status": "none"})
        self.assertEqual(self.mailed("place_taken_over"), ["bob"])
        self.assertIn("Di Fox", self.mails("place_taken_over")[0]["body"])
        self.assertEqual(self.mailed("dropped"), [])
        self.assertIsNone(self.offered_by(self.di))
        self.refused(409, "POST", f"/trips/{self.walk}/take", {}, who=self.di)

    def test_take_leaves_the_waiting_list_without_the_guest_and_the_givers_guest_goes(self):
        self.join(self.walk, self.ann, guest="Zed")
        self.join(self.walk, self.bob)
        self.join(self.walk, self.cy, guest="Kim")  # full: waiting with a guest
        self.assertEqual(self.standing(self.walk, self.cy)["status"], "waiting")
        self.give(self.ann, "cy@example.org")
        self.take(self.cy)
        lines = self.ok("GET", f"/trips/{self.walk}")["going"]
        by_member = {line["member_id"]: line for line in lines}
        self.assertIsNone(by_member[self.cy]["guest_name"])
        self.assertNotIn(self.ann, by_member)
        self.assertEqual([line["member_id"] for line in lines], [self.cy, self.bob])
        self.assertEqual(self.ok("GET", f"/trips/{self.walk}/waiting")["waiting"], [])
        view = self.ok("GET", f"/trips/{self.walk}")
        self.assertEqual(view["places_taken"], 2)

    def test_the_givers_guest_place_is_passed_on(self):
        self.join(self.walk, self.ann, guest="Zed")
        self.join(self.walk, self.bob)
        self.join(self.walk, self.cy)
        self.assertEqual(self.standing(self.walk, self.cy)["status"], "waiting")
        self.give(self.ann, "di@example.org")
        self.take(self.di)
        self.assertEqual(self.standing(self.walk, self.cy), {"status": "going"})
        self.assertEqual(self.mailed("moved"), ["cy"])

    def test_the_oldest_offer_is_taken(self):
        for who in (self.ann, self.bob, self.cy):
            self.join(self.walk, who)
        self.give(self.cy, "di@example.org")
        self.give(self.ann, "di@example.org")
        self.assertEqual(self.offered_by(self.di), "Cy Poe")
        self.take(self.di)
        self.assertEqual(self.standing(self.walk, self.cy), {"status": "none"})
        self.assertEqual(self.standing(self.walk, self.ann), {"status": "going"})
        self.assertIsNone(self.offered_by(self.di))  # going now: the other offer has ended
        self.assertEqual(self.mailed("place_taken_over"), ["cy"])

    def test_take_without_an_offer_is_refused(self):
        self.join(self.walk, self.ann)
        self.assertTrue(self.refused(409, "POST", f"/trips/{self.walk}/take", {}, who=self.bob))

    def test_an_offer_ends_when_the_giver_stops_going_or_the_member_gets_in_another_way(self):
        self.join(self.walk, self.ann)
        self.give(self.ann, "bob@example.org")
        self.leave(self.walk, self.ann)
        self.assertIsNone(self.offered_by(self.bob))
        self.refused(409, "POST", f"/trips/{self.walk}/take", {}, who=self.bob)
        self.join(self.walk, self.ann)
        self.give(self.ann, "bob@example.org")
        self.join(self.walk, self.bob)
        self.leave(self.walk, self.bob)
        self.assertIsNone(self.offered_by(self.bob))
        self.refused(409, "POST", f"/trips/{self.walk}/take", {}, who=self.bob)

    def test_what_would_refuse_a_sign_up_refuses_the_take_but_the_offer_stands(self):
        self.join(self.walk, self.ann)
        self.ok("PATCH", f"/trips/{self.walk}", {"needs_trips": 3})
        self.give(self.ann, "bob@example.org")
        self.refused(409, "POST", f"/trips/{self.walk}/take", {}, who=self.bob)
        self.assertEqual(self.offered_by(self.bob), "Ann Lee")
        self.ok("PATCH", f"/trips/{self.walk}", {"needs_trips": 0})
        self.take(self.bob)
        self.assertEqual(self.standing(self.walk, self.bob), {"status": "going"})

    def test_a_full_trip_and_closed_sign_ups_do_not_refuse_the_take(self):
        self.join(self.walk, self.ann)
        self.join(self.walk, self.cy)
        self.join(self.walk, self.di)
        self.give(self.ann, "bob@example.org")
        self.ok("PATCH", f"/trips/{self.walk}", {"reserve_limit": 0})
        self.ok("POST", f"/trips/{self.walk}/signups/close", {})
        self.take(self.bob)
        self.assertEqual(self.standing(self.walk, self.bob), {"status": "going"})
        late = self.trip(places=1, title="Late")
        self.join(late, self.ann)
        self.give(self.ann, "bob@example.org", late)
        self.set_time(LATE)  # sign-ups have closed in the last hours, if the club says so
        self.ok("POST", f"/trips/{late}/take", {}, who=self.bob)
        self.assertEqual(self.standing(late, self.bob), {"status": "going"})

    def test_leaders_cars_and_kit_of_the_giver_go_with_them(self):
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.ok("PUT", f"/trips/{self.walk}/leader", {"member_id": self.ann})
        self.give(self.ann, "cy@example.org")
        self.take(self.cy)
        self.assertIsNone(self.ok("GET", f"/trips/{self.walk}")["leader_id"])

    # ----- money --------------------------------------------------------------------------------

    def test_the_giver_is_never_a_late_dropout_and_the_taker_pays(self):
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob)
        self.ok("POST", f"/trips/{self.walk}/costs",
                {"description": "Hut", "amount": "30.00", "paid_by": self.bob}, who=self.bob)
        self.at(LATE)
        self.give(self.ann, "cy@example.org")
        self.take(self.cy)
        settlement = self.ok("GET", f"/trips/{self.walk}/settlement", who=self.bob)
        self.assertEqual([(p["from"], p["to"], p["amount_pence"]) for p in settlement["payments"]],
                         [(self.cy, self.bob, 1500)])
        self.assertFalse(any(s["late_dropout"] for s in settlement["shares"]))

    def test_a_deposit_stays_with_the_giver(self):
        self.join(self.walk, self.ann)
        self.ok("POST", f"/trips/{self.walk}/deposits", {"member_id": self.ann, "held_by": self.ann, "amount": "5.00"})
        self.give(self.ann, "bob@example.org")
        self.take(self.bob)
        ledger = json.loads(json.dumps(self.ok("GET", "/export")))["ledgers"][str(self.walk)]
        self.assertEqual(list(ledger["deposits"]), [str(self.ann)])

    # ----- the export ---------------------------------------------------------------------------

    def test_the_export_carries_open_offers_and_an_old_export_loads(self):
        self.join(self.walk, self.ann)
        self.give(self.ann, "bob@example.org")
        exported = self.ok("GET", "/export")
        trip = next(t for t in exported["trips"] if t["id"] == self.walk)
        self.assertEqual(trip["gives"], [{"giver": self.ann, "to": self.bob}])
        source = self.data / "export.json"
        source.write_text(json.dumps(exported))
        self.assertEqual(self.reopened(source), [{"giver": self.ann, "to": self.bob}])
        for item in exported["trips"]:
            item.pop("gives", None)
        source.write_text(json.dumps(exported))
        self.assertEqual(self.reopened(source), None)

    def reopened(self, source):
        fresh = self.data / f"fresh{len(list(self.data.glob('fresh*')))}"
        fresh.mkdir()
        self.data = fresh
        self.set_time("2027-04-01T12:00:00Z")
        self.open(IMPORT_FILE=str(source))
        trip = next(t for t in self.ok("GET", "/export")["trips"] if t["id"] == self.walk)
        return trip.get("gives")


if __name__ == "__main__":
    unittest.main()
