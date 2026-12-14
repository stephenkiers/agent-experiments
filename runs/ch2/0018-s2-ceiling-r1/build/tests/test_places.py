"""Places, the waiting list, offers, reminders and alerts."""

import threading

from tests.helpers import ClubTest


class PlacesTest(ClubTest):
    def full_trip_with_waiting_pair(self):
        """One place, taken by Ann; Bea and Cat each wait with a guest."""
        trip = self.trip(1)
        ann, bea, cat = (self.member(n) for n in ("Ann Ash", "Bea Birch", "Cat Cole"))
        self.signup(trip, ann)
        self.signup(trip, bea, guest_name="Gus")
        self.signup(trip, cat, guest_name="Guy")
        return trip, ann, bea, cat

    def test_twenty_people_asking_for_the_last_place_at_once(self):
        trip = self.trip(1)
        members = [self.member(f"M{i} Walker") for i in range(20)]
        replies = []
        threads = [threading.Thread(target=lambda m=m: replies.append(self.signup(trip, m)))
                   for m in members]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(sum(r["status"] == "going" for r in replies), 1)
        self.assertEqual(sorted(r["position"] for r in replies if "position" in r),
                         list(range(1, 20)))

    def test_waiting_and_moving_up(self):
        trip = self.trip(1)
        ann, bea = self.member("Ann Ash"), self.member("Bea Birch")
        self.assertEqual(self.signup(trip, ann), {"status": "going"})
        self.assertEqual(self.signup(trip, bea), {"status": "waiting", "position": 1})
        self.assertEqual(self.signup(trip, bea), {"status": "waiting", "position": 1})
        self.dropout(trip, ann)
        self.assertEqual(self.view(trip, bea[1])["me"], {"status": "going"})
        self.assertEqual(len(self.mail("moved_up", bea[2])), 1)

    def test_single_goes_ahead_of_a_pair(self):
        trip = self.trip(1)
        ann, bea, cat = (self.member(n) for n in ("Ann Ash", "Bea Birch", "Cat Cole"))
        self.signup(trip, ann)
        self.signup(trip, bea, guest_name="Gus")
        self.signup(trip, cat)
        self.dropout(trip, ann)
        self.assertEqual(self.view(trip, cat[1])["me"], {"status": "going"})
        self.assertEqual(self.view(trip, bea[1])["me"], {"status": "waiting", "position": 1})

    def test_claim_offer_passes_on_and_can_be_taken_without_guest(self):
        trip, ann, bea, cat = self.full_trip_with_waiting_pair()
        self.dropout(trip, ann)
        self.assertEqual((len(self.mail("offer", bea[2])), len(self.mail("offer", cat[2]))), (1, 0))
        self.call("POST", f"/trips/{trip}/accept", {}, cat[1], expect=409)
        self.at("2027-04-02T12:00:01Z")
        self.assertEqual(len(self.mail("offer", cat[2])), 1)
        for _ in range(2):  # a repeat accept succeeds
            self.assertEqual(self.call("POST", f"/trips/{trip}/accept", {}, cat[1]),
                             {"status": "going"})
        self.assertEqual(self.view(trip)["places_taken"], 1)
        self.assertEqual(len(self.mail("offer_gone", bea[2])), 1)
        self.assertEqual(self.mail("offer_gone", cat[2]), [])

    def test_late_window_is_first_to_accept(self):
        trip = self.trip(1)
        ann, bea, cat = (self.member(n) for n in ("Ann Ash", "Bea Birch", "Cat Cole"))
        for member in (ann, bea, cat):
            self.signup(trip, member)
        self.at("2027-04-30T08:00:00Z")  # exactly 24 hours before
        self.dropout(trip, ann)
        self.assertEqual(len(self.mail("open_offer")), 2)
        self.assertEqual(self.view(trip, bea[1])["me"], {"status": "offered"})
        self.call("POST", f"/trips/{trip}/accept", {}, cat[1])
        refusal = self.call("POST", f"/trips/{trip}/accept", {}, bea[1], expect=409)
        self.assertIn("gone", refusal["message"])
        self.assertEqual([m["to"] for m in self.mail("offer_gone")], [bea[2]])

    def test_empty_place_alert_once(self):
        trip = self.trip(1)
        ann, bea = self.member("Ann Ash"), self.member("Bea Birch")
        self.signup(trip, ann)
        self.signup(trip, bea)
        self.at("2027-04-30T12:00:00Z")
        self.dropout(trip, ann)
        self.assertEqual(self.mail("empty_place"), [])
        self.at("2027-05-01T02:00:00Z")
        self.at("2027-05-01T03:00:00Z")
        self.assertEqual([m["to"] for m in self.mail("empty_place")], ["boss@example.org"])

    def test_cutting_places_removes_nobody(self):
        trip = self.trip(3)
        people = [self.member(f"{n} Walker") for n in ("A", "B", "C", "D")]
        for member in people[:3]:
            self.signup(trip, member)
        self.call("PATCH", f"/trips/{trip}", {"places": 1}, self.boss)
        self.assertEqual(self.signup(trip, people[3]), {"status": "waiting", "position": 1})
        self.dropout(trip, people[0])
        self.assertEqual(len(self.view(trip)["going"]), 2)
        self.call("PATCH", f"/trips/{trip}", {"places": 3}, self.boss)
        self.assertEqual(len(self.view(trip)["going"]), 3)

    def test_reminder_once_at_club_time_and_at_once_for_late_joiners(self):
        trip = self.trip(2)
        ann, bea = self.member("Ann Ash"), self.member("Bea Birch")
        self.signup(trip, ann)
        self.at("2027-04-29T07:59:00Z")  # 08:59 in London
        self.assertEqual(self.mail("reminder"), [])
        self.at("2027-04-29T08:00:00Z")
        self.app.stop()
        self.boot()
        self.at("2027-04-29T10:00:00Z")
        self.assertEqual(len(self.mail("reminder", ann[2])), 1)
        self.signup(trip, bea)
        self.assertEqual(len(self.mail("reminder", bea[2])), 1)
        self.assertIn("Drop out", self.mail("reminder", bea[2])[0]["body"])

    def test_nothing_changes_after_the_start(self):
        trip = self.trip(2)
        ann = self.member("Ann Ash")
        self.signup(trip, ann)
        self.at("2027-05-01T08:00:00Z")
        self.call("POST", f"/trips/{trip}/dropout", {}, ann[1], expect=409)
        self.assertEqual(len(self.view(trip)["going"]), 1)
