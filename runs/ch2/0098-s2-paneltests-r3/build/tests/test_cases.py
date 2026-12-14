"""One test for each worked example in CASES.md, as confirmed or corrected."""
import json
import os
import unittest

from support import JO, ClubTest

OFFERED_AT = "2027-05-10T14:00:00Z"
EXPIRES_AT = "2027-05-11T14:00:00Z"


class Examples(ClubTest):
    def full_trip_with_pairs(self, places=3, pairs=("Priya", "Tom"), starts="2027-05-20T10:00:00Z"):
        """A full trip, with the named members waiting, each with a guest."""
        trip = self.trip(places, starts)
        going = self.fill(trip, places)
        waiting = []
        for name in pairs:
            person = self.add(name)
            self.assertEqual(self.signup(person, trip, name + "'s guest")["status"], "waiting")
            waiting.append(person)
        return [trip, going] + waiting

    def offered(self, **kwargs):
        """As above, with one place freed and offered to Priya on 10 May at 14:00."""
        made = self.full_trip_with_pairs(**kwargs)
        self.now(OFFERED_AT)
        self.dropout(made[1].pop(), made[0])
        self.wait_mail(made[2], "offer")
        return made

    def entry(self, trip, which, person):
        return [e for e in self.view(trip)[which] if e["member_id"] == person.id][0]

    def test_example_01_accepting_an_offer_drops_the_guest(self):
        trip, _, priya = self.offered(pairs=("Priya",))
        self.assertIn("15:00", self.mails(priya, "offer")[0]["body"])  # 14:00 UTC in London
        self.accept(priya, trip)
        self.assertIsNone(self.entry(trip, "going", priya)["guest_name"])
        self.assertEqual(self.view(trip)["waiting"], [])
        self.wait_mail(priya, "accepted")

    def test_example_02_lapsed_offer_passes_to_the_next_pair(self):
        trip, _, priya, tom = self.offered()
        before = self.seen(priya)
        self.now(EXPIRES_AT)
        self.wait_mail(tom, "offer")
        self.assertEqual(self.ids(trip, "waiting"), [priya.id, tom.id])
        self.assertEqual(self.seen(priya), before)
        self.refused("POST", "/trips/%s/accept" % trip, {}, priya)

    def test_example_03_single_takes_a_place_every_pair_let_lapse(self):
        trip, _, priya, tom = self.offered()
        alice = self.add("Alice")
        self.now(EXPIRES_AT)
        self.wait_mail(tom, "offer")
        self.now("2027-05-12T14:00:00Z")
        self.settle()
        self.assertEqual(self.signup(alice, trip), {"status": "going"})
        self.wait_mail(alice, "confirmed")
        self.assertEqual(self.ids(trip, "waiting"), [priya.id, tom.id])

    def test_example_04_single_waits_while_an_offer_is_held(self):
        trip, _, priya, tom = self.offered()
        alice = self.add("Alice")
        self.now("2027-05-10T18:00:00Z")
        self.assertEqual(self.signup(alice, trip), {"status": "waiting", "position": 3})
        self.now(EXPIRES_AT)
        self.wait_mail(alice, "promoted")
        self.assertIn(alice.id, self.ids(trip, "going"))
        self.assertEqual(self.mails(tom, "offer"), [])

    def test_example_05_single_behind_a_pair_gets_a_single_place(self):
        trip, going, priya = self.full_trip_with_pairs(pairs=("Priya",))
        alice = self.add("Alice")
        self.signup(alice, trip)
        self.now("2027-05-13T10:00:00Z")
        self.dropout(going[0], trip)
        self.wait_mail(alice, "promoted")
        self.assertEqual(self.mails(priya, "offer"), [])
        self.assertEqual(self.ids(trip, "waiting"), [priya.id])

    def test_example_06_second_place_moves_the_offered_pair_up(self):
        trip, going, priya = self.offered(pairs=("Priya",))
        self.dropout(going[0], trip)
        self.wait_mail(priya, "promoted")
        self.assertEqual(self.entry(trip, "going", priya)["guest_name"], "Priya's guest")
        self.assertEqual(self.view(trip)["places_taken"], 3)
        before = self.seen(priya)
        self.now("2027-05-11T15:00:00Z")
        self.settle()
        self.assertEqual(self.seen(priya), before)

    def test_example_07_hold_ends_when_the_last_day_begins(self):
        trip, going, priya, tom = self.full_trip_with_pairs()
        self.now("2027-05-18T20:00:00Z")
        self.dropout(going[0], trip)
        self.wait_mail(priya, "offer")
        self.now("2027-05-19T10:00:00Z")
        self.wait_mail(priya, "place_open")
        self.wait_mail(tom, "place_open")
        self.accept(tom, trip)
        self.assertIn(tom.id, self.ids(trip, "going"))
        self.refused("POST", "/trips/%s/accept" % trip, {}, priya)

    def test_example_08_late_accept_goes_without_the_guest(self):
        trip, going, priya, tom = self.full_trip_with_pairs()
        self.now("2027-05-20T04:00:00Z")
        self.dropout(going[0], trip)
        self.assertIn("without", self.wait_mail(priya, "place_open")["body"])
        self.wait_mail(tom, "place_open")
        self.accept(priya, trip)
        self.assertIsNone(self.entry(trip, "going", priya)["guest_name"])
        self.assertEqual(self.ids(trip, "waiting"), [tom.id])

    def test_example_09_pair_signing_up_for_one_place_is_offered_it(self):
        trip = self.trip(10)
        self.fill(trip, 9)
        carol, erin = self.add("Carol"), self.add("Erin")
        self.now("2027-05-13T10:00:00Z")
        self.assertEqual(self.signup(carol, trip, "Dan"), {"status": "waiting", "position": 1})
        self.wait_mail(carol, "offer")
        self.assertEqual(self.signup(erin, trip)["status"], "waiting")
        self.assertEqual(self.view(trip)["places_taken"], 9)

    def test_example_10_a_new_place_is_offered_to_the_first_pair_again(self):
        trip, _, priya = self.offered(pairs=("Priya",))
        alice = self.add("Alice")
        self.now(EXPIRES_AT)
        self.settle()
        self.assertEqual(self.signup(alice, trip)["status"], "going")
        self.now("2027-05-14T14:00:00Z")
        self.dropout(alice, trip)
        offer = self.wait_mail(priya, "offer", 2)
        self.assertIn("15 May", offer["body"])

    def test_example_11_removing_the_guest_takes_the_offered_place(self):
        trip, _, priya = self.offered(pairs=("Priya",))
        before = self.seen(priya)
        self.ok("POST", "/trips/%s/dropout" % trip, {"guest_only": True}, priya)
        self.assertIn(priya.id, self.ids(trip, "going"))
        self.assertEqual(self.kinds(priya, before), ["guest_removed"])
        body = self.mails(priya)[-1]["body"]
        self.assertIn("guest", body)
        self.assertIn("you have a place", body)

    def test_example_12_dropping_out_passes_the_offer_on(self):
        trip, _, priya, tom = self.offered()
        self.now("2027-05-10T20:00:00Z")
        self.dropout(priya, trip)
        self.wait_mail(priya, "dropped_out")
        self.assertIn("11 May 2027 at 21:00", self.wait_mail(tom, "offer")["body"])
        self.assertEqual(self.signup(priya, trip, "Sam"), {"status": "waiting", "position": 2})

    def test_example_13_reducing_places_withdraws_the_offer(self):
        trip, _, priya = self.offered(pairs=("Priya",))
        self.patch(trip, places=2)
        self.assertIn("no longer available", self.wait_mail(priya, "offer_withdrawn")["body"])
        self.assertEqual(self.ids(trip, "waiting"), [priya.id])
        self.assertTrue(self.refused("POST", "/trips/%s/accept" % trip, {}, priya))

    def test_example_14_no_guest_while_the_free_place_is_held(self):
        trip, going, priya = self.offered(places=10, pairs=("Priya",))
        ben = going[0]
        error = self.refused("POST", "/trips/%s/signup" % trip, {"guest_name": "Kim"}, ben)
        self.assertIn("No place is free for a guest", error)
        self.assertIsNone(self.entry(trip, "going", ben)["guest_name"])

    def test_example_15_offer_email_is_retried_with_the_same_deadline(self):
        trip, going, priya = self.full_trip_with_pairs(pairs=("Priya",))
        self.now(OFFERED_AT)
        self.break_mail()
        self.dropout(going[0], trip)
        self.assertEqual(self.ok("GET", "/mail/failures", who=self.jo)["failures"], [])
        self.now("2027-05-10T20:00:00Z")
        self.settle()
        self.mend_mail()
        self.now("2027-05-10T21:00:00Z")
        self.assertIn("11 May 2027 at 15:00", self.wait_mail(priya, "offer")["body"])
        self.assertEqual(self.ok("GET", "/mail/failures", who=self.jo)["failures"], [])

    def test_example_16_offer_expiring_while_off_is_closed_on_restart(self):
        trip, _, priya, tom = self.offered()
        self.stop()
        self.now("2027-05-12T09:00:00Z")
        self.start()
        self.assertIn("13 May 2027 at 10:00", self.wait_mail(tom, "offer")["body"])
        self.assertEqual(self.ids(trip, "waiting"), [priya.id, tom.id])
        self.refused("POST", "/trips/%s/accept" % trip, {}, priya)

    def test_example_17_adding_200_members_sends_200_welcomes(self):
        for number in range(200):
            self.add("Member %d" % number, login=False)
        welcomes = self.mails(kind="welcome")
        self.assertEqual(len(welcomes), 200)
        self.assertEqual(len({m["to"] for m in welcomes}), 200)
        self.assertIn("log in", welcomes[0]["body"].lower())
        self.assertNotIn("token=", welcomes[0]["body"])

    def test_example_18_first_organiser(self):
        self.assertEqual(self.kinds(JO), ["login"])  # only the one asked for in setUp
        members = self.ok("GET", "/members", who=self.jo)["members"]
        self.assertEqual(
            [(m["name"], m["phone"], m["organiser"]) for m in members], [("Organiser", "", True)])
        self.ok("PATCH", "/members/%s" % self.jo.id, {"name": "Jo Bloggs"}, self.jo)
        self.assertEqual(self.ok("GET", "/members", who=self.jo)["members"][0]["name"], "Jo Bloggs")

    def test_example_19_late_bookings_get_confirmation_and_reminder(self):
        people = [self.add("Walker %d" % i, login=False) for i in range(12)]
        trip = self.trip(20, "2027-05-02T10:00:00Z")
        for person in people:
            self.ok("POST", "/trips/%s/signup" % trip, {"member_id": person.id}, self.jo)
        for person in people:
            self.assertEqual(self.kinds(person), ["welcome", "confirmed", "reminder"])
        reminder = self.mails(people[0], "reminder")[0]["body"]
        self.assertIn("11:00", reminder)
        self.assertIn("drop out", reminder)

    def test_example_20_moving_a_trip_later_promotes_automatically(self):
        trip, going, priya = self.full_trip_with_pairs(pairs=())  + [None]
        alice, bea = self.add("Alice"), self.add("Bea")
        self.signup(alice, trip)
        self.signup(bea, trip)
        self.now("2027-05-19T12:00:00Z")
        self.dropout(going[0], trip)
        self.assertIn(alice.id, self.ids(trip, "waiting"))
        self.now("2027-05-19T15:00:00Z")
        self.patch(trip, starts_at="2027-05-27T10:00:00Z")
        for person in [going[1], alice, bea]:
            body = self.wait_mail(person, "time_changed")["body"]
            self.assertIn("20 May 2027 at 11:00", body)
            self.assertIn("27 May 2027 at 11:00", body)
        self.wait_mail(alice, "promoted")
        self.assertEqual(self.ids(trip, "waiting"), [bea.id])

    def test_example_21_bringing_a_trip_forward(self):
        trip, going, priya = self.full_trip_with_pairs(
            pairs=("Priya",), starts="2027-05-30T10:00:00Z")
        self.now("2027-05-10T12:00:00Z")
        self.patch(trip, starts_at="2027-05-11T10:00:00Z")
        for person in going + [priya]:
            self.wait_mail(person, "time_changed")
        for person in going:
            self.wait_mail(person, "reminder")
        self.assertEqual(self.mails(priya, "reminder"), [])
        self.dropout(going[0], trip)
        self.wait_mail(priya, "place_open")
        self.assertEqual(self.ids(trip, "waiting"), [priya.id])

    def test_example_22_an_offer_survives_a_later_start(self):
        trip, _, priya = self.offered(pairs=("Priya",))
        self.patch(trip, starts_at="2027-05-27T10:00:00Z")
        self.assertIn("11 May 2027 at 15:00", self.wait_mail(priya, "time_changed")["body"])
        self.now("2027-05-11T13:59:00Z")
        self.assertEqual(self.accept(priya, trip)["status"], "going")

    def test_example_23_correcting_an_email_address(self):
        ann = self.add("Ann", "ann@old.example")
        self.ok("POST", "/login/request", {"email": ann.email})
        link = self.mails(ann, "login")[-1]["body"].split("token=")[1].split()[0]
        before = len(self.mails())
        self.ok("PATCH", "/members/%s" % ann.id, {"email": "ann@new.example"}, self.jo)
        self.assertEqual(len(self.mails()), before)
        self.assertEqual(self.call("POST", "/login", {"token": link})[0], 401)
        self.assertEqual(self.call("GET", "/trips", who=ann)[0], 401)
        self.assertEqual(self.login("ann@new.example").id, ann.id)

    def test_example_24_stale_promotion_email_is_never_sent(self):
        trip = self.trip(1)
        going = self.fill(trip, 1)
        tom = self.add("Tom")
        self.signup(tom, trip)
        before = self.seen(tom)
        self.break_mail()
        self.dropout(going[0], trip)
        self.dropout(tom, trip)
        self.mend_mail()
        self.now("2027-05-01T12:00:00Z")
        self.wait_mail(tom, "dropped_out")
        self.assertEqual(self.kinds(tom, before), ["dropped_out"])

    def test_example_25_changed_reminder_days_applies_on_restart(self):
        walk = self.trip(5, "2027-05-20T10:00:00Z")
        other = self.trip(5, "2027-05-18T10:00:00Z", "Hill Walk")
        ann, bob = self.add("Ann"), self.add("Bob")
        self.signup(ann, walk)
        self.signup(bob, walk)
        self.signup(ann, other)
        self.now("2027-05-16T09:00:00Z")
        self.wait_mail(ann, "reminder")
        self.stop()
        path = os.path.join(self.data, "config.json")
        with open(path) as handle:
            config = json.load(handle)
        config["reminder_days"] = 3
        with open(path, "w") as handle:
            json.dump(config, handle)
        self.now("2027-05-17T12:00:00Z")
        self.start()
        self.wait_mail(bob, "reminder")
        self.wait_mail(ann, "reminder", 2)
        self.settle()
        subjects = sorted(m["subject"] for m in self.mails(ann, "reminder"))
        self.assertEqual(len(set(subjects)), 2)

    def test_example_26_trip_that_passed_while_off(self):
        trip, going, priya = self.full_trip_with_pairs(pairs=("Priya",))
        self.stop()
        self.now("2027-05-21T09:00:00Z")
        self.start()
        self.settle()
        for kind in ("reminder", "offer", "place_open"):
            self.assertEqual(self.mails(kind=kind), [])
        self.assertEqual(self.ok("GET", "/trips", who=priya)["trips"], [])
        past = self.ok("GET", "/trips?past=true", who=priya)["trips"]
        self.assertEqual([t["id"] for t in past], [trip])

    def test_example_27_erasing_a_removed_member(self):
        trip = self.trip(5)
        dan = self.add("Dan Smith", "dan@example.org")
        self.signup(dan, trip, "Danny Guest")
        self.now("2027-05-21T09:00:00Z")
        self.break_mail()
        self.ok("POST", "/login/request", {"email": dan.email})
        self.now("2027-05-23T09:00:00Z")
        self.settle()
        self.mend_mail()
        self.assertEqual(len(self.ok("GET", "/mail/failures", who=self.jo)["failures"]), 1)
        sent = len(self.mails(dan))
        self.ok("DELETE", "/members/%s" % dan.id, who=self.jo)
        self.ok("POST", "/members/%s/erase" % dan.id, {}, self.jo)
        going = self.view(trip)["going"]
        self.assertEqual([(e["name"], e["phone"]) for e in going], [("Former member", "")])
        everything = json.dumps([
            self.view(trip), self.ok("GET", "/log", who=self.jo),
            self.ok("GET", "/mail/failures", who=self.jo)])
        for secret in ("Dan Smith", "dan@example.org", "Danny Guest", "07700"):
            self.assertNotIn(secret, everything)
        self.assertIn("Former member", json.dumps(self.ok("GET", "/mail/failures", who=self.jo)))
        self.assertEqual(len(self.mails(dan)), sent)

    def test_example_28_removing_a_member_on_the_day(self):
        trip = self.trip(2)
        ann, priya, tom = self.add("Ann"), self.add("Priya"), self.add("Tom")
        self.signup(ann, trip, "Guest")
        self.signup(priya, trip)
        self.signup(tom, trip)
        self.now("2027-05-20T05:00:00Z")
        self.wait_mail(ann, "reminder")
        before = self.seen(ann)
        self.ok("DELETE", "/members/%s" % ann.id, who=self.jo)
        self.assertEqual(self.view(trip)["places_taken"], 0)
        self.assertIn("2 places", self.wait_mail(JO, "contacts_alert")["body"])
        self.wait_mail(priya, "place_open")
        self.wait_mail(tom, "place_open")
        self.assertEqual(self.seen(ann), before)

    def test_example_29_raising_places_by_one_or_two(self):
        trip, _, priya, tom = self.full_trip_with_pairs(places=10)
        self.now("2027-05-13T10:00:00Z")
        self.patch(trip, places=11)
        self.wait_mail(priya, "offer")
        self.assertEqual(self.view(trip)["places_taken"], 10)
        self.patch(trip, places=12)
        self.wait_mail(priya, "promoted")
        self.assertEqual(self.view(trip)["places_taken"], 12)

    def test_example_30_hidden_member(self):
        trip = self.trip(10)
        mary, ben = self.add("Mary O'Neill"), self.add("Ben Hall")
        self.signup(mary, trip)
        self.signup(ben, trip)
        self.fill(trip, 6)
        self.ok("PATCH", "/members/%s" % mary.id, {"hidden": True}, self.jo)
        for viewer in (ben, mary):
            seen = self.view(trip, viewer)
            self.assertEqual(seen["places_taken"], 8)
            self.assertEqual(len(seen["going"]), 7)
            self.assertNotIn("Mary", json.dumps(seen["going"]))
        self.assertIn(mary.id, self.ids(trip, "going"))

    def test_example_31_a_trip_entered_with_the_wrong_date(self):
        trip = self.trip(5)
        ann = self.add("Ann")
        self.signup(ann, trip)
        self.now("2027-05-21T09:00:00Z")
        self.settle()
        self.refused("PATCH", "/trips/%s" % trip, {"starts_at": "2027-05-27T10:00:00Z"}, self.jo)
        self.refused("POST", "/trips/%s/cancel" % trip, {}, self.jo)
        before = len(self.mails())
        new = self.trip(5, "2027-05-27T10:00:00Z")
        self.assertEqual(self.view(new)["places_taken"], 0)
        self.assertEqual(len(self.mails()), before)


if __name__ == "__main__":
    unittest.main()
