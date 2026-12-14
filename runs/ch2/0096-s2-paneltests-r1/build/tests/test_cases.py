"""One test per worked example in CASES.md. Where the client corrected one, the correction is tested."""

import json
import os
import shutil
import subprocess
import sys
import time

from tests.helpers import (EARLY, FRIDAY_0900, FRIDAY_1500, NEXT_SATURDAY, ORGANISER, ROOT,
                           SATURDAY, THURSDAY, TUESDAY, Club, ClubTest, later)


class GuestsAndLatePlaces(ClubTest):
    def test_example_01_guest_but_only_one_late_place(self):
        club = Club(self)
        carol, priya, dev = club.members("Carol Jones", "Priya Shah", "Dev Patel")
        trip = club.trip(places=1)
        carol.signup(trip)
        priya.signup(trip, guest_name="Ravi")
        dev.signup(trip)
        club.set_now(FRIDAY_1500)
        club.forget_mail()
        carol.dropout(trip)
        self.assertEqual(self.one_mail(priya)["kind"], "place_free")
        self.assertEqual(priya.accept(trip)["status"], "going")
        view = club.view(trip)
        self.assertEqual(view["places_taken"], 1)
        self.assertEqual(view["going"][0]["member_id"], priya.id)
        self.assertIsNone(view["going"][0]["guest_name"])

    def test_example_02_only_a_pair_waiting_is_offered_the_place(self):
        club = Club(self)
        carol, tom, uma = club.members("Carol Jones", "Tom Reed", "Uma Rao")
        trip = club.trip(places=2)
        walker = club.member("Will Hunt")
        carol.signup(trip)
        walker.signup(trip)
        tom.signup(trip, guest_name="Gail")
        uma.signup(trip, guest_name="Vic")
        club.set_now(TUESDAY)
        club.forget_mail()
        carol.dropout(trip)
        self.assertEqual(self.one_mail(tom)["kind"], "place_offered")
        self.assertEqual(uma.mails(), [])
        self.assertEqual(club.view(trip)["places_taken"], 1)
        club.set_now(later(TUESDAY, hours=23))
        uma.accept(trip, expect=409)
        club.forget_mail()
        club.set_now(later(TUESDAY, hours=25))
        self.assertEqual(self.one_mail(uma)["kind"], "place_offered")
        tom.accept(trip, expect=409)
        self.assertEqual(uma.accept(trip)["status"], "going")
        self.assertEqual(club.view(trip)["places_taken"], 2)
        self.assertEqual(club.waiting(trip), [tom.id])

    def test_example_03_solo_signup_while_a_pair_waits(self):
        club = Club(self)
        carol, tom, asha = club.members("Carol Jones", "Tom Reed", "Asha Nair")
        trip = club.trip(places=1)
        carol.signup(trip)
        tom.signup(trip, guest_name="Gail")
        club.forget_mail()
        carol.dropout(trip)
        self.assertEqual(self.one_mail(tom)["kind"], "place_offered")
        self.assertEqual(asha.signup(trip), {"status": "waiting", "position": 2})
        self.assertEqual(club.view(trip)["places_taken"], 0)
        self.assertEqual(tom.accept(trip)["status"], "going")

    def test_example_04_removing_a_guest_while_waiting(self):
        club = Club(self)
        carol, tom = club.members("Carol Jones", "Tom Reed")
        trip = club.trip(places=2)
        carol.signup(trip)
        tom.signup(trip, guest_name="Gail")
        club.forget_mail()
        self.assertEqual(tom.signup(trip, guest_name=None), {"status": "going"})
        body = self.one_mail(tom)["body"]
        self.assertIn("Gail is no longer booked", body)
        self.assertIn("you are going", body.lower())

    def test_example_05_organiser_accepts_a_late_place_for_a_member(self):
        club = Club(self)
        carol, joan = club.members("Carol Jones", "Joan Bell")
        trip = club.trip(places=1)
        carol.signup(trip)
        joan.signup(trip)
        club.set_now(FRIDAY_1500)
        carol.dropout(trip)
        club.set_now(later(FRIDAY_1500, hours=2))
        club.forget_mail()
        self.assertEqual(club.sam.accept(trip, member_id=joan.id)["status"], "going")
        self.assertEqual(sorted(self.kinds(joan)), ["promoted", "reminder"])
        entry = [e for e in club.history() if e["action"] == "accept"][-1]
        self.assertEqual((entry["actor_id"], entry["member_id"]), (club.sam.id, joan.id))
        self.assertEqual(entry["at"], later(FRIDAY_1500, hours=2))

    def test_example_06_organiser_signs_up_someone_already_waiting(self):
        club = Club(self)
        carol, ann, al, ben = club.members("Carol Jones", "Ann Ash", "Al Oak", "Ben Elm")
        trip = club.trip(places=1)
        for person in (carol, ann, al, ben):
            person.signup(trip)
        club.set_now(FRIDAY_1500)
        carol.dropout(trip)
        club.forget_mail()
        self.assertEqual(ben.signup(trip), {"status": "waiting", "position": 3})
        self.assertEqual(club.mails(), [])
        self.assertEqual(club.sam.signup(trip, member_id=ben.id), {"status": "going"})
        self.assertIn("promoted", self.kinds(ben))
        self.assertEqual(club.waiting(trip), [ann.id, al.id])

    def test_example_07_late_place_and_who_organisers_hear_about(self):
        club = Club(self)
        carol = club.member("Carol Jones")
        dev = club.member("Dev Patel", phone="07000 111")
        ed = club.member("Ed Moss", phone="07000 222")
        trip = club.trip(places=1)
        for person in (carol, dev, ed):
            person.signup(trip)
        club.set_now("2027-02-05T18:00:00Z")
        club.forget_mail()
        carol.dropout(trip)
        self.assertEqual(self.kinds(dev), ["place_free"])
        self.assertEqual(self.kinds(ed), ["place_free"])
        self.assertEqual(self.kinds(carol), ["dropped_out"])
        body = self.one_mail(club.sam)["body"]
        self.assertIn("Carol Jones", body)
        for text in ("Dev Patel", "07000 111", "Ed Moss", "07000 222"):
            self.assertIn(text, body)
        self.assertLess(body.index("Dev Patel"), body.index("Ed Moss"))

    def test_example_08_others_are_told_at_once_that_the_place_has_gone(self):
        club = Club(self)
        carol, dev, ed = club.members("Carol Jones", "Dev Patel", "Ed Moss")
        trip = club.trip(places=1)
        for person in (carol, dev, ed):
            person.signup(trip)
        club.set_now(FRIDAY_1500)
        carol.dropout(trip)
        club.forget_mail()
        ed.accept(trip)
        self.assertEqual(self.one_mail(dev)["kind"], "place_gone")
        refusal = dev.accept(trip, expect=409)
        self.assertEqual(refusal["error"],
                         "That place has been taken. You are still 1st on the waiting list.")
        self.assertEqual(len(dev.mails()), 1)

    def test_example_09_joining_while_a_late_place_is_still_open(self):
        club = Club(self)
        carol, dev, fay = club.members("Carol Jones", "Dev Patel", "Fay Long")
        trip = club.trip(places=1)
        carol.signup(trip)
        dev.signup(trip)
        club.set_now(FRIDAY_1500)
        carol.dropout(trip)
        club.set_now("2027-02-05T20:00:00Z")
        club.forget_mail()
        self.assertEqual(fay.signup(trip), {"status": "waiting", "position": 2})
        self.assertIn("first to accept", self.one_mail(fay)["body"])
        self.assertEqual(dev.mails(), [])
        self.assertEqual(fay.accept(trip)["status"], "going")


class TripChanges(ClubTest):
    def patch(self, club, trip, **changes):
        return club.sam.call("PATCH", f"/trips/{trip}", changes, 200)

    def test_example_10_trip_moved_further_away(self):
        club = Club(self)
        carol, dev, ed = club.members("Carol Jones", "Dev Patel", "Ed Moss")
        trip = club.trip(places=1)
        for person in (carol, dev, ed):
            person.signup(trip)
        club.set_now(FRIDAY_1500)
        carol.dropout(trip)
        club.forget_mail()
        self.patch(club, trip, starts_at=NEXT_SATURDAY)
        self.assertEqual(club.going(trip), [dev.id])
        body = self.one_mail(dev)["body"]
        self.assertIn("13 February", body)
        self.assertIn("you are going", body.lower())
        body = self.one_mail(ed)["body"]
        self.assertIn("6 February", body)
        self.assertIn("13 February", body)

    def test_example_11_trip_brought_close(self):
        club = Club(self)
        carol, walker, tom = club.members("Carol Jones", "Will Hunt", "Tom Reed")
        trip = club.trip(starts_at=NEXT_SATURDAY, places=2)
        carol.signup(trip)
        walker.signup(trip)
        tom.signup(trip, guest_name="Gail")
        carol.dropout(trip)
        club.set_now(THURSDAY)
        club.forget_mail()
        self.patch(club, trip, starts_at="2027-02-05T09:00:00Z")
        changed = [m for m in walker.mails() if m["kind"] == "trip_changed"]
        self.assertEqual(len(changed), 1)
        self.assertIn("13 February", changed[0]["body"])
        self.assertIn("09:00", changed[0]["body"])
        body = self.one_mail(tom)["body"]
        self.assertIn("first to accept", body)
        self.assertIn("without your guest", body)

    def test_example_12_small_change_of_time_after_the_reminder(self):
        club = Club(self)
        grace = club.member("Grace Hill")
        trip = club.trip(places=5)
        grace.signup(trip)
        club.set_now(THURSDAY)
        self.assertEqual(len(grace.mails("reminder")), 1)
        club.set_now(FRIDAY_0900)
        club.forget_mail()
        self.patch(club, trip, starts_at="2027-02-06T10:30:00Z")
        self.assertEqual(self.kinds(grace), ["trip_changed", "reminder"])
        changed, reminder = grace.mails()
        self.assertIn("10:00", changed["body"])
        self.assertIn("10:30", changed["body"])
        self.assertIn("10:30", reminder["body"])
        time.sleep(0.6)
        self.assertEqual(len(grace.mails()), 2)

    def test_example_13_signing_up_after_reminders_have_gone(self):
        club = Club(self)
        hal = club.member("Hal Gray")
        trip = club.trip(places=5)
        club.set_now(FRIDAY_0900)
        club.forget_mail()
        hal.signup(trip, guest_name="Ivy")
        self.assertEqual(self.kinds(hal), ["signed_up", "reminder"])
        body = hal.mails("reminder")[0]["body"]
        for text in ("6 February", "10:00", "drop out", "Ivy"):
            self.assertIn(text, body)
        self.assertEqual(len(club.mails()), 2)

    def test_example_14_an_over_full_trip(self):
        club = Club(self)
        walkers = [club.member(f"Walker{n} Test") for n in range(12)]
        ivy = club.member("Ivy Stone")
        trip = club.trip(places=12)
        for walker in walkers:
            walker.signup(trip)
        club.forget_mail()
        self.patch(club, trip, places=10)
        self.assertEqual(club.mails(), [])
        self.assertEqual(club.view(trip)["places_taken"], 12)
        self.assertEqual(ivy.signup(trip)["status"], "waiting")
        for walker, taken in zip(walkers, (11, 10)):
            walker.dropout(trip)
            self.assertEqual(club.view(trip)["places_taken"], taken)
            self.assertEqual(club.waiting(trip), [ivy.id])
        walkers[2].dropout(trip)
        self.assertEqual(club.waiting(trip), [])
        self.assertEqual(club.view(trip)["places_taken"], 10)

    def test_example_15_removing_a_member_who_has_bookings(self):
        club = Club(self)
        carol, dev, ed = club.members("Carol Jones", "Dev Patel", "Ed Moss")
        past = club.trip("Old walk", "2027-01-23T10:00:00Z", 5)
        carol.signup(past)
        trip = club.trip(places=2)
        carol.signup(trip, guest_name="Gus")
        dev.signup(trip)
        ed.signup(trip)
        club.set_now(FRIDAY_1500)
        club.forget_mail()
        club.sam.call("DELETE", f"/members/{carol.id}", expect=200)
        self.assertEqual(club.view(trip)["places_taken"], 0)
        self.assertEqual(self.kinds(dev), ["place_free"])
        self.assertEqual(self.kinds(ed), ["place_free"])
        self.assertEqual(carol.mails(), [])
        self.assertIn("2 places", self.one_mail(club.sam)["body"])
        self.assertEqual(club.going(past), [carol.id])


class FirstDayAndSettings(ClubTest):
    def test_example_16_first_day_the_first_organiser(self):
        club = Club(self)
        trip = club.trip(places=5)
        club.sam.signup(trip)
        person = club.view(trip)["going"][0]
        self.assertEqual((person["name"], person["phone"]), (ORGANISER, ""))
        self.assertEqual(club.history()[-1]["actor"], ORGANISER)
        walker = club.member("Will Hunt")
        walker.signup(trip)
        self.assertEqual(club.view(trip, walker)["going"], [ORGANISER])

    def test_example_17_first_day_no_club_contact_yet(self):
        club = Club(self)
        mail = club.mails(ORGANISER, "login")[0]
        self.assertEqual(mail["reply_to"], [])
        self.assertIn("club_contact", club.log())

    def test_example_18_a_mistake_in_the_settings(self):
        for setting, value in (("timezone", "Europe/Londn"), ("reminder_days", "two")):
            with self.subTest(setting=setting):
                club = Club(self, config={setting: value}, start=False)
                result = subprocess.run(
                    [sys.executable, "server.py"], cwd=ROOT, capture_output=True, text=True,
                    timeout=10, env={**os.environ, **club.env, "PORT": "0"})
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(setting, result.stderr)
                self.assertNotIn("Traceback", result.stderr)

    def test_example_19_mail_down_until_after_it_matters(self):
        club = Club(self)
        carol, dev, ed = club.members("Carol Jones", "Dev Patel", "Ed Moss")
        trip = club.trip(places=1)
        for person in (carol, dev, ed):
            person.signup(trip)
        club.set_now(FRIDAY_1500)
        box = os.path.join(club.data, "outbox")
        shutil.move(box, box + ".kept")
        with open(box, "w"):
            pass  # a file where the folder should be: every send fails
        carol.dropout(trip)
        ed.accept(trip)
        failures = club.sam.call("GET", "/mail/failures", expect=200)["failures"]
        self.assertIn(dev.email, [f["to"] for f in failures])
        os.remove(box)
        shutil.move(box + ".kept", box)
        club.forget_mail()
        club.set_now(later(FRIDAY_1500, minutes=5))
        self.assertEqual(self.kinds(dev), ["place_free", "place_gone"])
        dev.accept(trip, expect=409)
        self.assertEqual(club.sam.call("GET", "/mail/failures", expect=200)["failures"], [])

    def test_example_20_organiser_corrects_an_email_address(self):
        club = Club(self)
        joan = club.member("Joan Bell", "jaon@club.example")
        unused = club.token_for(joan.email)
        trip = club.trip(places=5)
        joan.signup(trip)
        club.set_now(THURSDAY)
        club.forget_mail()
        club.sam.call("PATCH", f"/members/{joan.id}", {"email": "joan@club.example"}, 200)
        club.call("POST", "/login", {"token": unused}, expect=401)
        joan.call("GET", "/trips", expect=401)
        time.sleep(0.6)
        self.assertEqual(club.mails(), [])
        self.assertEqual(club.going(trip), [joan.id])
        club.sam.call("POST", f"/trips/{trip}/cancel", expect=200)
        self.assertEqual([m["to"] for m in club.mails()], ["joan@club.example"])

    def test_example_21_cancelling_a_trip(self):
        club = Club(self)
        people = [club.member(f"Walker{n} Test") for n in range(12)]
        trip = club.trip(places=10)
        people[0].signup(trip, guest_name="Gus")
        for person in people[1:]:
            person.signup(trip)
        self.assertEqual(club.view(trip)["places_taken"], 10)
        club.forget_mail()
        club.sam.call("POST", f"/trips/{trip}/cancel", expect=200)
        self.assertEqual(sorted(m["to"] for m in club.mails()), sorted(p.email for p in people))
        self.assertEqual({m["kind"] for m in club.mails()}, {"trip_cancelled"})
        club.forget_mail()
        club.sam.call("POST", f"/trips/{trip}/cancel", expect=200)
        club.set_now(THURSDAY)
        self.assertEqual(club.mails(), [])
        listed = club.sam.call("GET", "/trips")["trips"]
        self.assertTrue(listed[0]["cancelled"])
        self.assertEqual(len(club.view(trip)["going"]), 9)


class ClicksAndQueues(ClubTest):
    def test_example_22_clicking_sign_up_twice(self):
        club = Club(self)
        kim = club.member("Kim Vale")
        trip = club.trip(places=5)
        club.forget_mail()
        self.assertEqual(kim.signup(trip), {"status": "going"})
        self.assertEqual(kim.signup(trip), {"status": "going"})
        self.assertEqual(club.view(trip)["places_taken"], 1)
        self.assertEqual(self.kinds(kim), ["signed_up"])

    def test_example_23_dropping_out_twice(self):
        club = Club(self)
        kim = club.member("Kim Vale")
        trip = club.trip(places=5)
        kim.signup(trip)
        kim.dropout(trip)
        club.forget_mail()
        entries = len(club.history())
        self.assertEqual(kim.dropout(trip), {"status": "not_signed_up"})
        self.assertEqual(club.mails(), [])
        self.assertEqual(len(club.history()), entries)

    def test_example_24_position_in_the_queue_with_a_pair_ahead(self):
        club = Club(self)
        carol, tom, lena = club.members("Carol Jones", "Tom Reed", "Lena Fox")
        trip = club.trip(places=1)
        carol.signup(trip)
        tom.signup(trip, guest_name="Gail")
        self.assertEqual(lena.signup(trip), {"status": "waiting", "position": 2})
        self.assertEqual(club.view(trip)["places_taken"], 1)

    def test_example_25_two_changes_saved_together(self):
        club = Club(self)
        carol, dev = club.members("Carol Jones", "Dev Patel")
        trip = club.trip("Ridge walk", places=1)
        carol.signup(trip)
        dev.signup(trip)
        club.forget_mail()
        club.sam.call("PATCH", f"/trips/{trip}",
                      {"title": "River walk", "starts_at": NEXT_SATURDAY}, 200)
        for person in (carol, dev):
            body = self.one_mail(person)["body"]
            for text in ("Ridge walk", "River walk", "6 February", "13 February"):
                self.assertIn(text, body)

    def test_example_26_moving_a_trip_into_the_past(self):
        club = Club(self)
        carol = club.member("Carol Jones")
        trip = club.trip(places=1)
        carol.signup(trip)
        club.forget_mail()
        reply = club.sam.call("PATCH", f"/trips/{trip}",
                              {"starts_at": "2026-02-06T10:00:00Z", "title": "Other"}, 400)
        self.assertIn("future", reply["error"])
        view = club.view(trip)
        self.assertEqual((view["starts_at"], view["title"]), (SATURDAY, "Ridge walk"))
        self.assertEqual(club.mails(), [])

    def test_example_27_clocks_changing(self):
        club = Club(self, now="2027-03-20T12:00:00Z")
        carol = club.member("Carol Jones")
        trip = club.trip(starts_at="2027-03-28T08:00:00Z", places=5)
        carol.signup(trip)
        self.assertIn("09:00", carol.mails("signed_up")[0]["body"])
        club.set_now("2027-03-26T08:59:00Z")
        self.assertEqual(carol.mails("reminder"), [])
        club.set_now("2027-03-26T09:00:00Z")
        self.assertIn("09:00", carol.mails("reminder")[0]["body"])

    def test_example_28_contacts_and_who_can_be_one(self):
        club = Club(self)
        kim = club.member("Kim Vale")
        ola = club.member("Ola Berg", organiser=True)
        trip = club.trip(places=5)
        club.sam.call("PATCH", f"/trips/{trip}", {"contacts": [kim.id]}, 400)
        club.forget_mail()
        club.sam.call("PATCH", f"/trips/{trip}", {"contacts": [ola.id]}, 200)
        self.assertEqual(club.mails(), [])
        self.assertEqual(club.view(trip)["contacts"], [ola.id])
        self.assertIn("contacts", json.dumps(club.history()[-1]))
        kim.signup(trip)
        self.assertEqual(self.one_mail(kim)["reply_to"], [ola.email])

    def test_example_29_no_contacts_left_for_a_late_drop_out(self):
        club = Club(self, config={"club_contact": "hello@club.example"})
        ola = club.member("Ola Berg", organiser=True)
        carol = club.member("Carol Jones")
        trip = ola.call("POST", "/trips", {"title": "Ridge walk", "starts_at": SATURDAY,
                                           "places": 1}, 201)["id"]
        carol.signup(trip)
        club.sam.call("PATCH", f"/members/{ola.id}", {"organiser": False}, 200)
        club.set_now(FRIDAY_1500)
        club.forget_mail()
        carol.dropout(trip)
        mails = club.mails("hello@club.example")
        self.assertEqual([m["kind"] for m in mails], ["place_opened"])
