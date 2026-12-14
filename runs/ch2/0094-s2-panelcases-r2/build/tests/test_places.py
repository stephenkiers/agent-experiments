"""The client's worked examples (CASES.md) about who gets a place and who is told."""
from tests.support import ServerCase


class HeldPlaces(ServerCase):
    def pair_offered(self):
        """One free place, Priya and Sam waiting and offered it."""
        self.join("Priya", "Jo", "Tom", "Ann")
        trip = self.trip(places=1)
        self.assertEqual(self.act("Priya", trip, guest_name="Sam")["status"], "waiting")
        self.assertEqual(self.kinds("Priya")[-2:], ["offer", "signup_waiting"])
        return trip

    def test_single_cannot_take_held_place_then_gets_it_on_lapse(self):
        trip = self.pair_offered()
        self.assertEqual(self.act("Jo", trip), {
            "status": "waiting", "position": 2,
            "message": "The free place is being held for someone ahead of you."})
        self.clock("2027-06-02T08:00:01Z")
        self.settle()
        self.assertEqual(self.kinds("Jo")[-1], "promoted")
        self.assertEqual(self.see(trip, "Priya")["you"]["position"], 1)

    def test_accepting_an_offer_leaves_the_guest_behind(self):
        trip = self.pair_offered()
        self.assertEqual(self.act("Priya", trip, "accept"), {"status": "going"})
        self.assertEqual(self.see(trip)["places_taken"], 1)
        self.assertIn("Sam has been taken off", self.mail("priya@example.org")[-1]["body"])

    def test_lapsed_place_is_open_to_the_next_single(self):
        trip = self.pair_offered()
        self.act("Tom", trip, guest_name="Kim")
        self.clock("2027-06-02T08:00:01Z")
        self.settle()
        self.assertEqual(self.kinds("Tom")[-1], "offer")
        self.clock("2027-06-03T08:00:02Z")
        self.settle()
        before = len(self.mail())
        self.settle()
        self.assertEqual(len(self.mail()), before)
        self.act("Priya", trip, "accept", expect=409)
        self.assertEqual(self.act("Jo", trip), {"status": "going"})

    def test_second_place_takes_both_without_accepting(self):
        self.join("Ann", "Priya")
        trip = self.trip(places=1)
        self.act("Ann", trip)
        self.act("Priya", trip, guest_name="Sam")
        self.call("PATCH", f"/trips/{trip}", {"places": 2}, self.boss)
        self.assertEqual(self.see(trip, "Priya")["you"]["status"], "waiting")
        since = len(self.mail())
        self.call("PATCH", f"/trips/{trip}", {"places": 3}, self.boss)
        self.assertEqual(self.kinds("Priya", since), ["promoted"])

    def test_removing_guest_takes_the_held_place(self):
        trip = self.pair_offered()
        self.assertEqual(self.act("Priya", trip, "dropout", guest_only=True), {"status": "going"})

    def test_hold_ends_when_the_late_window_starts(self):
        self.join("Priya")
        self.clock("2027-06-10T14:00:00Z")
        trip = self.trip(places=1)
        self.act("Priya", trip, guest_name="Sam")
        self.assertIn("Friday 11 June 2027, 10:00", self.mail(kind="offer")[0]["body"])
        self.clock("2027-06-11T09:00:00Z")
        self.settle()
        self.assertEqual(self.kinds("Priya")[-1], "free_place")
        self.act("Priya", trip, "accept", expect=409)
        self.assertEqual(self.act("Priya", trip, "accept", without_guest=True),
                         {"status": "going"})
        self.assertTrue(self.mail("boss@example.org", "late_accept"))


class LateWindow(ServerCase):
    def test_late_drop_out_tells_everyone_waiting_and_the_contacts(self):
        self.join("Ann", "Ben", "Cat", "Tom")
        trip = self.trip(places=2)
        self.act("Ann", trip, guest_name="Gil")
        self.act("Ben", trip)
        self.act("Cat", trip)
        self.clock("2027-06-11T23:00:00Z")
        self.settle()
        since = len(self.mail())
        self.act("Ann", trip, "dropout")
        self.assertEqual(self.kinds("Ann", since), ["dropout"])
        self.assertEqual(self.kinds("Ben", since), ["free_place"])
        self.assertEqual(self.kinds("Cat", since), ["free_place"])
        self.assertEqual(len(self.mail("boss@example.org", "late_dropout")), 1)
        self.assertEqual(self.act("Tom", trip)["position"], 3)
        self.assertEqual(self.act("Cat", trip, "accept"), {"status": "going"})

    def test_cut_places_hand_nothing_out_until_below_the_new_limit(self):
        self.join("Ann", "Ben", "Cat", "Dee")
        trip = self.trip(places=3)
        for name in ("Ann", "Ben", "Cat", "Dee"):
            self.act(name, trip)
        self.call("PATCH", f"/trips/{trip}", {"places": 2}, self.boss)
        self.act("Ann", trip, "dropout")
        self.assertEqual(self.status("Dee", trip), "waiting")
        self.act("Ben", trip, "dropout")
        self.assertEqual(self.status("Dee", trip), "going")

    def test_guest_refused_on_a_full_walk(self):
        self.join("Mo")
        trip = self.trip(places=1)
        self.act("Mo", trip)
        since = len(self.mail())
        refusal = self.act("Mo", trip, expect=409, guest_name="Al")
        self.assertEqual(refusal["error"],
                         "There isn't room for your guest; your own place is unchanged.")
        self.assertEqual(len(self.mail()), since)
        self.assertEqual(self.act("Mo", trip), {"status": "going"})
