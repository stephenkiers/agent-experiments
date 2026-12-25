import json

from support import ClubTest, START


class GivePlace(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat, self.dan, self.eve = self.members("Ann Lee", "Bob Ray", "Cat Fox", "Dan Poe",
                                                                       "Eve Moss")
        self.walk = self.trip(places=3)
        self.url = f"/trips/{self.walk}"
        for member in (self.ann, self.bob, self.cat):
            self.join(self.walk, member)

    def give(self, who, to, trip=None):
        return self.call("POST", f"/trips/{trip or self.walk}/give", {"to": to}, who=who)

    def take(self, who, trip=None):
        return self.call("POST", f"/trips/{trip or self.walk}/take", {}, who=who)

    def going(self):
        return [b.member_id for b in self.office.record.trips[self.walk].going]

    def offered_by(self, who):
        return self.ok("GET", self.url, who=who)["offered_by"]

    def test_give_and_take_keeps_the_order(self):
        self.assertEqual(self.give(self.ann, "dan@example.org"), (200, {}))
        self.assertEqual(self.mailed("place_given"), ["dan"])
        self.assertIn("Ann L.", self.mails("place_given")[0]["body"])
        self.assertNotIn("Ann Lee", self.mails("place_given")[0]["body"])
        self.assertEqual(self.going(), [self.ann, self.bob, self.cat])
        self.assertEqual(self.take(self.dan), (200, {"status": "going"}))
        self.assertEqual(self.going(), [self.dan, self.bob, self.cat])
        self.assertEqual(self.mailed("place_taken_over"), ["ann"])
        self.assertIn("Dan P.", self.mails("place_taken_over")[0]["body"])
        self.assertEqual(self.mailed("dropped"), [])
        self.assertEqual(self.standing(self.walk, self.ann)["status"], "none")

    def test_same_answer_for_nobody_and_for_those_who_cannot_take_it(self):
        self.assertEqual(self.give(self.ann, "nobody@example.org"), (200, {}))
        self.assertEqual(self.give(self.ann, "bob@example.org"), (200, {}))       # already going
        self.assertEqual(self.give(self.ann, "  "), (200, {}))
        self.assertEqual(self.mails("place_given"), [])
        self.assertEqual(self.take(self.dan)[0], 409)

    def test_member_who_cannot_take_it_gets_nothing(self):
        self.ok("PUT", f"/members/{self.dan}/away", {"away": [{"from": "2027-04-30", "to": "2027-05-02"}]})
        self.assertEqual(self.give(self.ann, "dan@example.org"), (200, {}))
        self.assertEqual(self.mails("place_given"), [])

    def test_offer_to_another_takes_back_from_the_first(self):
        self.give(self.ann, "dan@example.org")
        self.give(self.ann, "eve@example.org")
        self.assertEqual(self.mailed("place_given"), ["dan", "eve"])
        self.assertIsNone(self.offered_by(self.dan))
        self.assertEqual(self.take(self.dan)[0], 409)
        self.assertEqual(self.offered_by(self.eve), "Ann L.")
        self.assertEqual(self.take(self.eve)[0], 200)

    def test_same_person_again_and_null(self):
        self.give(self.ann, "dan@example.org")
        before = len(self.ok("GET", "/log")["log"])
        self.give(self.ann, "DAN@example.org")
        self.assertEqual(self.mailed("place_given"), ["dan"])
        self.assertEqual(len(self.ok("GET", "/log")["log"]), before)
        self.assertEqual(self.give(self.ann, None), (200, {}))
        self.assertEqual(self.mailed("place_given"), ["dan"])
        self.assertEqual(self.take(self.dan)[0], 409)
        self.assertEqual(self.give(self.ann, None), (200, {}))
        self.assertEqual(len(self.ok("GET", "/log")["log"]), before + 2)     # the refused take is logged too

    def test_second_address_is_found(self):
        self.ok("PATCH", f"/members/{self.dan}", {"second_email": "dan.home@example.org"})
        self.give(self.ann, "dan.home@example.org")
        self.assertEqual(self.take(self.dan)[0], 200)

    def test_refusals(self):
        self.refused(400, "POST", f"{self.url}/give", {}, who=self.ann)
        for bad in (5, True, ["a@b.c"], {}):
            self.refused(400, "POST", f"{self.url}/give", {"to": bad}, who=self.ann)
        self.refused(400, "POST", f"{self.url}/give", {"to": "ANN@example.org"}, who=self.ann)
        self.refused(409, "POST", f"{self.url}/give", {"to": "eve@example.org"}, who=self.dan)
        self.refused(400, "POST", f"{self.url}/give", {}, who=self.dan)    # 400 before 409
        self.refused(404, "POST", "/trips/99/give", {"to": "dan@example.org"}, who=self.ann)
        self.refused(404, "POST", "/trips/99/take", {}, who=self.ann)

    def test_cancelled_and_started(self):
        self.give(self.ann, "dan@example.org")
        self.ok("POST", f"{self.url}/cancel")
        self.refused(409, "POST", f"{self.url}/give", {"to": "eve@example.org"}, who=self.ann)
        self.refused(409, "POST", f"{self.url}/take", {}, who=self.dan)
        self.assertEqual(self.office.record.trips[self.walk].gives, [])
        self.ok("POST", f"{self.url}/restore")
        self.assertEqual(self.take(self.dan)[0], 409)         # the offer ended with the cancelling

    def test_started(self):
        self.give(self.ann, "dan@example.org")
        self.at("2027-05-01T09:00:00Z")
        self.refused(409, "POST", f"{self.url}/take", {}, who=self.dan)
        self.refused(409, "POST", f"{self.url}/give", {"to": "eve@example.org"}, who=self.bob)

    def test_guest_goes_with_the_giver_and_place_passes_on(self):
        walk = self.trip(places=4)
        self.join(walk, self.ann, guest="Gus")
        self.join(walk, self.bob)
        self.join(walk, self.cat)          # waiting (4 places: ann+gus, bob, then cat is the 4th... )
        trip = self.office.record.trips[walk]
        self.assertTrue(trip.is_going(self.cat))
        self.join(walk, self.eve)          # waiting
        self.assertEqual(self.standing(walk, self.eve)["status"], "waiting")
        self.give(self.ann, "dan@example.org", walk)
        self.take(self.dan, walk)
        self.assertEqual([b.member_id for b in trip.going], [self.dan, self.bob, self.cat, self.eve])
        self.assertIsNone(trip.booking_of(self.dan).guest_name)
        self.assertEqual(self.mailed("moved"), ["eve"])

    def test_waiting_member_comes_without_guest_and_leaves_the_list(self):
        walk = self.trip(places=2)
        self.join(walk, self.ann)
        self.join(walk, self.bob)
        self.join(walk, self.dan, guest="Dee")
        self.assertEqual(self.standing(walk, self.dan)["status"], "waiting")
        self.give(self.ann, "dan@example.org", walk)
        self.assertEqual(self.take(self.dan, walk), (200, {"status": "going"}))
        trip = self.office.record.trips[walk]
        self.assertEqual(trip.waiting, [])
        self.assertIsNone(trip.booking_of(self.dan).guest_name)
        self.assertEqual([b.member_id for b in trip.going], [self.dan, self.bob])

    def test_oldest_offer_is_taken(self):
        self.give(self.bob, "dan@example.org")
        self.give(self.ann, "dan@example.org")
        self.assertEqual(self.offered_by(self.dan), "Bob R.")
        self.take(self.dan)
        self.assertEqual(self.going(), [self.ann, self.dan, self.cat])
        self.assertEqual(self.mailed("place_taken_over"), ["bob"])
        self.assertIsNone(self.offered_by(self.dan))

    def test_organiser_sees_full_name(self):
        self.give(self.ann, "dan@example.org")
        self.assertEqual(self.offered_by(self.dan), "Ann L.")
        self.give(self.ann, self.office.record.members[1].email)
        self.assertEqual(self.mails("place_given")[-1]["body"].count("Ann Lee"), 1)
        self.assertEqual(self.offered_by(1), "Ann Lee")

    def test_trips_list_has_offered_by(self):
        self.give(self.ann, "dan@example.org")
        listed = self.ok("GET", "/trips", who=self.dan)["trips"]
        self.assertEqual([t["offered_by"] for t in listed], ["Ann L."])
        self.assertEqual([t["offered_by"] for t in self.ok("GET", "/trips", who=self.eve)["trips"]], [None])

    def test_full_and_closed_do_not_matter_but_other_refusals_do(self):
        self.ok("POST", f"{self.url}/signups/close", {"reason": "full house"})
        self.give(self.ann, "dan@example.org")
        self.ok("PUT", f"/members/{self.dan}/away", {"away": [{"from": "2027-04-30", "to": "2027-05-02"}]})
        message = self.refused(409, "POST", f"{self.url}/take", {}, who=self.dan)
        self.assertIn("away", message)
        self.ok("PUT", f"/members/{self.dan}/away", {"away": []})
        self.assertEqual(self.take(self.dan)[0], 200)

    def test_offer_ends_when_giver_leaves_or_taker_gets_a_place(self):
        self.give(self.ann, "dan@example.org")
        self.leave(self.walk, self.ann)
        self.assertEqual(self.take(self.dan)[0], 409)
        self.give(self.bob, "dan@example.org")
        self.join(self.walk, self.dan)       # a free place: dan goes straight on
        self.assertEqual(self.standing(self.walk, self.dan)["status"], "going")
        self.assertEqual(self.take(self.dan)[0], 409)
        self.assertEqual(self.office.record.trips[self.walk].gives, [])

    def test_giver_things_are_freed_and_not_a_late_dropout(self):
        self.ok("PATCH", self.url, {"kit": [{"name": "Helmet", "count": 2}]})
        self.ok("POST", f"{self.url}/kit/take", {"name": "Helmet", "count": 1}, who=self.ann)
        self.at("2027-05-01T02:00:00Z")      # inside the late window
        self.give(self.ann, "dan@example.org")
        self.take(self.dan)
        self.assertEqual(self.ok("GET", f"{self.url}/kit")["kit"][0]["free"], 2)
        self.assertEqual(self.mailed("dropped"), [])
        trip = self.office.record.trips[self.walk]
        ledger = self.office.record.ledgers.get(self.walk) if hasattr(self.office.record, "ledgers") else None
        if ledger is not None:
            self.assertEqual(ledger.late_drops, [])

    def test_log(self):
        self.give(self.ann, "dan@example.org")
        self.take(self.dan)
        self.give(self.bob, "nobody@example.org")
        entries = self.ok("GET", "/log")["log"]
        actions = [e["action"] for e in entries][-2:]
        self.assertEqual(actions, ["offered their place to somebody", "took a place that was given"])
        self.assertTrue(entries[-1]["own"] and entries[-2]["own"])

    def test_export_and_old_export(self):
        self.give(self.ann, "dan@example.org")
        export = self.ok("GET", "/export")
        self.assertEqual(export["trips"][0]["gives"], [{"from": self.ann, "to": self.dan}])
        source = self.data / "new.json"
        source.write_text(json.dumps(export))
        fresh = self.data / "fresh"
        fresh.mkdir()
        self.data = fresh
        self.set_time("2027-04-01T12:00:00Z")
        self.open(IMPORT_FILE=str(source))
        self.assertEqual(self.offered_by(self.dan), "Ann L.")
        self.assertEqual(self.take(self.dan)[0], 200)
        old = json.loads(source.read_text())
        for trip in old["trips"]:
            trip.pop("gives")
        source.write_text(json.dumps(old))
        fresh = self.data / "again"
        fresh.mkdir()
        self.data = fresh
        self.set_time("2027-04-01T12:00:00Z")
        self.open(IMPORT_FILE=str(source))
        self.assertIsNone(self.offered_by(self.dan))


class GiveAndClash(ClubTest):
    config = {"one_trip_at_a_time": True}

    def test_clash_refuses_and_offer_stands(self):
        ann, dan = self.members("Ann Lee", "Dan Poe")
        walk, other = self.trip(places=3), self.trip(places=3, title="Other")
        self.join(walk, ann)
        self.join(other, dan)
        self.call("POST", f"/trips/{walk}/give", {"to": "dan@example.org"}, who=ann)
        self.assertEqual(self.mailed("place_given"), [])          # could not take it: nothing happens
        self.refused(409, "POST", f"/trips/{walk}/take", {}, who=dan)
