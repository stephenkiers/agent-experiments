from .support import ClubTest

LATE = "2027-04-30T12:00:00Z"  # 20 hours before the default trip


class Queue(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat, self.dan = map(self.member, ["ann", "bob", "cat", "dan"])

    def test_waiting_member_is_moved_up_and_emailed(self):
        trip = self.trip(places=1)
        self.assertEqual(self.ann.join(trip), {"status": "going"})
        self.assertEqual(self.bob.join(trip), {"status": "waiting", "position": 1})
        self.mail()
        self.ann.post(trip, "dropout")
        self.assertEqual(self.to("place"), ["bob"])
        self.assertEqual(self.ann.join(trip), {"status": "waiting", "position": 1})

    def test_repeats_change_nothing(self):
        trip = self.trip()
        self.ann.join(trip)
        self.mail()
        self.assertEqual(self.ann.join(trip), {"status": "going"})
        self.assertEqual(self.bob.post(trip, "dropout"), {"status": "not_going"})
        self.assertEqual(self.mail(), [])

    def test_pair_waits_while_a_single_passes(self):
        trip = self.trip(places=2)
        self.ann.join(trip)
        self.bob.join(trip)
        self.assertEqual(self.cat.join(trip, "Sam Jones")["position"], 1)
        self.dan.join(trip)
        self.ann.post(trip, "dropout")
        shown = self.show(trip)
        self.assertEqual([p["member_id"] for p in shown["going"]], [self.bob.id, self.dan.id])
        self.assertEqual(shown["waiting"][0]["guest_name"], "Sam Jones")

    def test_guest_rules(self):
        trip = self.trip(places=2)
        self.ann.join(trip)
        self.bob.join(trip)
        self.ann.join(trip, "Sam Jones", expect=409)
        self.assertEqual(self.show(trip)["places_taken"], 2)
        self.bob.post(trip, "dropout")
        self.ann.join(trip, "Sam Jones")
        self.assertEqual(self.show(trip)["places_taken"], 2)
        self.ann.post(trip, "signup", {"guest_names": ["A", "B"]}, expect=400)
        self.bob.join(trip)
        self.ann.join(trip, "")  # guest removed, so Bob moves up
        self.assertEqual(self.bob.join(trip), {"status": "going"})

    def test_last_day_offers_to_everyone_and_first_to_accept_wins(self):
        trip = self.trip(places=1)
        self.ann.join(trip)
        self.bob.join(trip)
        self.cat.join(trip, "Sam")
        self.bob.post(trip, "accept", expect=409)  # not yet the last day
        self.tick(LATE)
        self.mail()
        self.ann.post(trip, "dropout")
        mail = self.mail()
        offered = sorted(m["to"] for m in mail if m["kind"] == "offer")
        self.assertEqual(offered, ["bob@example.org", "cat@example.org"])
        self.assertEqual([m["to"] for m in mail if m["kind"] == "late-dropout"],
                         ["boss@example.org"])
        self.assertEqual(self.show(trip)["places_taken"], 0)
        # A newcomer cannot jump the queue.
        self.assertEqual(self.dan.join(trip)["status"], "waiting")
        self.cat.post(trip, "accept", expect=409)  # needs two places
        self.assertEqual(self.dan.post(trip, "accept"), {"status": "going"})
        self.bob.post(trip, "accept", expect=409)

    def test_newcomer_takes_a_place_nobody_waiting_can_use(self):
        trip = self.trip(places=1)
        self.cat.join(trip, "Sam")
        self.tick(LATE)
        self.assertEqual(self.dan.join(trip), {"status": "going"})

    def test_changing_places(self):
        trip = self.trip(places=2)
        for person in (self.ann, self.bob, self.cat):
            person.join(trip)
        self.call("PATCH", "/trips/%d" % trip, {"places": 1}, self.boss)
        self.assertEqual(self.show(trip)["places_taken"], 2)
        self.ann.post(trip, "dropout")
        self.assertEqual(self.cat.join(trip)["status"], "waiting")
        self.mail()
        self.call("PATCH", "/trips/%d" % trip, {"places": 2}, self.boss)
        self.assertEqual(self.to("place"), ["cat"])

    def test_nothing_after_the_start(self):
        trip = self.trip()
        self.ann.join(trip)
        self.tick("2027-05-01T08:00:00Z")
        for action in ("signup", "dropout", "accept"):
            self.ann.post(trip, action, expect=409)
        self.call("POST", "/trips/%d/cancel" % trip, who=self.boss, expect=409)
        self.assertEqual(self.call("GET", "/trips", who=self.boss)["trips"], [])
        self.assertEqual(len(self.call("GET", "/trips?past=true", who=self.boss)["trips"]), 1)
