from .support import ADMIN, ClubTest

GUEST = {"guest_name": "Pat"}


class Places(ClubTest):
    def setUp(self):
        super().setUp()
        _, self.ann, self.ann_at = self.member("Ann Archer")
        _, self.bob, self.bob_at = self.member("Bob Brown")
        _, self.cat, self.cat_at = self.member("Cat Cole")
        self.dee_id, self.dee, self.dee_at = self.member("Dee Dunn")

    def status(self, trip, who):
        return self.view(trip, who)["me"]["status"]

    def test_waiting_list_and_promotion(self):
        trip = self.trip(places=1)
        self.assertEqual(self.post(trip, "signup", self.ann), {"status": "going"})
        self.assertEqual(self.post(trip, "signup", self.ann), {"status": "going"})
        self.assertEqual(self.post(trip, "signup", self.bob), {"status": "waiting", "position": 1})
        self.clear_mail()
        self.post(trip, "dropout", self.ann)
        self.post(trip, "dropout", self.ann)
        self.assertEqual(self.status(trip, self.bob), "going")
        self.assertEqual([m["kind"] for m in self.mail()], ["place"])

    def test_single_goes_ahead_of_pair(self):
        trip = self.trip(places=1)
        self.post(trip, "signup", self.ann)
        self.post(trip, "signup", self.bob, GUEST)
        self.post(trip, "signup", self.cat)
        self.post(trip, "dropout", self.ann)
        self.assertEqual(self.status(trip, self.cat), "going")
        self.assertEqual(self.view(trip, self.bob)["me"], {"status": "waiting", "position": 1})

    def test_held_offer_passes_on_and_loser_is_told(self):
        trip = self.trip(places=1)
        self.post(trip, "signup", self.ann)
        self.post(trip, "signup", self.bob, GUEST)
        self.post(trip, "signup", self.cat, GUEST)
        self.clear_mail()
        self.post(trip, "dropout", self.ann)
        self.assertEqual([m["to"] for m in self.mail()], [self.bob_at])
        self.post(trip, "accept", self.cat, expect=409)
        self.assertEqual(self.post(trip, "signup", self.dee)["status"], "waiting")
        # Dee is a single, but the place is held for Bob.
        self.assertEqual(self.status(trip, self.dee), "waiting")
        self.post(trip, "dropout", self.dee)
        self.clock("2027-05-02T08:00:01Z")
        self.app.tick()
        self.assertEqual(self.status(trip, self.cat), "offered")
        self.clear_mail()
        self.assertEqual(self.post(trip, "accept", self.cat), {"status": "going"})
        self.post(trip, "accept", self.cat)
        self.assertEqual([(m["to"], m["kind"]) for m in self.mail()], [(self.bob_at, "gone")])
        self.assertEqual(self.view(trip, self.cat)["places_taken"], 1)

    def test_second_free_place_gives_holder_both(self):
        trip = self.trip(places=2)
        self.post(trip, "signup", self.ann)
        self.post(trip, "signup", self.dee)
        self.post(trip, "signup", self.bob, GUEST)
        self.post(trip, "dropout", self.ann)
        self.post(trip, "dropout", self.dee)
        self.assertEqual(self.status(trip, self.bob), "going")
        self.assertEqual(self.view(trip, self.bob)["places_taken"], 2)

    def test_late_window_is_first_to_accept(self):
        trip = self.trip(places=1)
        for who in (self.ann, self.bob, self.cat):
            self.post(trip, "signup", who)
        self.clock("2027-05-19T08:00:00Z")  # exactly 24 hours before
        self.app.tick()  # sends Ann's reminder, which is due
        self.clear_mail()
        self.post(trip, "dropout", self.ann)
        self.assertEqual(sorted(m["to"] for m in self.mail()), [self.bob_at, self.cat_at])
        self.clear_mail()
        self.post(trip, "accept", self.cat)
        refusal = self.post(trip, "accept", self.bob, expect=409)
        self.assertIn("gone", refusal["message"])
        self.assertEqual([m["to"] for m in self.mail(kind="gone")], [self.bob_at])
        self.assertEqual([m["to"] for m in self.mail(kind="reminder")], [self.cat_at])

    def test_cut_and_raise(self):
        trip = self.trip(places=3)
        for who in (self.ann, self.bob, self.cat):
            self.post(trip, "signup", who)
        self.call("PATCH", f"/trips/{trip}", {"places": 1}, self.admin)
        self.assertEqual(self.view(trip, self.admin)["places_taken"], 3)
        self.assertEqual(self.post(trip, "signup", self.dee)["position"], 1)
        self.post(trip, "dropout", self.ann)
        self.assertEqual(self.status(trip, self.dee), "waiting")
        self.call("PATCH", f"/trips/{trip}", {"places": 3}, self.admin)
        self.assertEqual(self.status(trip, self.dee), "going")

    def test_guest_rules(self):
        trip = self.trip(places=2)
        self.post(trip, "signup", self.ann)
        self.post(trip, "signup", self.ann, GUEST)
        self.post(trip, "signup", self.ann, GUEST)
        self.post(trip, "signup", self.ann, {"guest_name": "Sam"}, expect=409)
        self.post(trip, "signup", self.bob)
        self.post(trip, "signup", self.bob, GUEST, expect=409)
        self.assertEqual(self.view(trip, self.admin)["places_taken"], 2)

    def test_removed_member_and_started_trip(self):
        trip = self.trip(places=1)
        self.post(trip, "signup", self.dee)
        self.post(trip, "signup", self.bob)
        self.clear_mail()
        self.call("DELETE", f"/members/{self.dee_id}", who=self.admin)
        self.assertEqual(self.status(trip, self.bob), "going")
        self.assertEqual(self.mail(to=self.dee_at), [])
        self.call("GET", "/trips", who=self.dee, expect=401)
        self.clock("2027-05-20T09:00:00Z")
        self.post(trip, "dropout", self.bob, expect=409)
        self.assertEqual(self.status(trip, self.bob), "going")
        self.assertEqual(self.call("GET", "/trips", who=self.bob)["trips"], [])
        self.assertEqual(len(self.call("GET", "/trips?past=true", who=self.bob)["trips"]), 1)

    def test_reminder_once_and_at_once_for_late_places(self):
        trip = self.trip(places=1)
        self.post(trip, "signup", self.ann)
        self.post(trip, "signup", self.bob)
        self.clock("2027-05-18T07:59:00Z")  # 08:59 in London
        self.app.tick()
        self.assertEqual(self.mail(kind="reminder"), [])
        self.clock("2027-05-18T08:00:00Z")
        self.app.tick()
        self.start()  # restart
        self.app.tick()
        self.assertEqual([m["to"] for m in self.mail(kind="reminder")], [self.ann_at])
        self.assertIn("drop out", self.mail(kind="reminder")[0]["body"])
        self.post(trip, "dropout", self.ann)
        self.assertEqual([m["to"] for m in self.mail(kind="reminder")],
                         [self.ann_at, self.bob_at])

    def test_empty_place_alert_goes_to_contacts(self):
        trip = self.trip(places=2)
        self.post(trip, "signup", self.ann)
        self.clock("2027-05-20T02:00:00Z")
        self.app.tick()
        self.app.tick()
        self.assertEqual([m["to"] for m in self.mail(kind="alert")], [ADMIN])
