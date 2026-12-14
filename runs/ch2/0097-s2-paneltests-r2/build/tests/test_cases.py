"""One test for each worked example in CASES.md."""
from tests.support import ORGANISER, ClubTest, Person, london


class Cases(ClubTest):
    # A full Malham walk (Sat 12 June 09:00) with two pairs waiting and one place just freed.
    def two_pairs_and_a_free_place(self, when=None):
        trip = self.trip(places=3)
        fillers = self.fill(trip, 3)
        ann, raj = self.add("Ann Ames"), self.add("Raj Rao")
        self.join(ann, trip, "Gus")
        self.join(raj, trip, "Gita")
        self.set_time(when or london(6, 1, 10))
        self.mark()
        self.leave(fillers[0], trip)
        return trip, fillers, ann, raj

    def test_example_01_one_place_offered_to_pairs_in_turn(self):
        trip, fillers, ann, raj = self.two_pairs_and_a_free_place()
        body = self.one(ann, "offer")["body"]
        self.assertIn("for you without your guest", body)
        self.assertIn("until Wed 2 June 10:00", body)
        self.assertEqual([], self.mail(raj))
        self.set_time(london(6, 2, 10))
        self.assertIn("until Thu 3 June 10:00", self.one(raj, "offer")["body"])
        self.assertEqual([ann.id, raj.id], self.waiting(trip))
        self.leave(fillers[1], trip)
        self.assertIn(ann.id, self.going(trip))
        self.assertEqual("Gus", self.guest_of(trip, ann))

    def test_example_02_offered_place_is_held_then_goes_to_a_single(self):
        trip, _, ann, raj = self.two_pairs_and_a_free_place()
        tom = self.add("Tom Tell")
        self.assertEqual({"status": "waiting", "position": 3}, self.join(tom, trip))
        self.mark()
        self.set_time(london(6, 2, 10))
        self.assertIn(tom.id, self.going(trip))
        self.one(tom, "promoted")
        self.assertEqual([], self.mail(raj))
        self.assertEqual([ann.id, raj.id], self.waiting(trip))

    def test_example_03_unwanted_place_stays_free_for_a_single(self):
        trip, _, ann, raj = self.two_pairs_and_a_free_place()
        self.set_time(london(6, 2, 10))
        self.set_time(london(6, 3, 10))
        self.set_time(london(6, 6, 10))
        self.assertEqual(1, len(self.mail(ann, "offer")))
        self.assertEqual(1, len(self.mail(raj, "offer")))
        self.assertEqual([ann.id, raj.id], self.waiting(trip))
        self.assertEqual(2, self.view(trip)["places_taken"])
        mia = self.add("Mia Moss")
        self.assertEqual({"status": "going"}, self.join(mia, trip))

    def test_example_04_accepting_removes_the_guest(self):
        trip, fillers, ann, raj = self.two_pairs_and_a_free_place()
        self.mark()
        self.accept(ann, trip)
        self.assertIn(ann.id, self.going(trip))
        self.assertIsNone(self.guest_of(trip, ann))
        self.assertEqual([raj.id], self.waiting(trip))
        self.assertIn("without your guest", self.one(ann, "promoted")["body"])
        self.leave(fillers[1], trip)  # the free place is offered to Raj
        self.refused(ann, "POST", f"/trips/{trip}/signup", {"guest_name": "Gus"})
        self.set_time(london(6, 2, 11))  # Raj's offer runs out
        self.join(ann, trip, "Gus")
        self.assertEqual("Gus", self.guest_of(trip, ann))

    def test_example_05_second_free_place_ends_the_offer(self):
        trip, fillers, ann, raj = self.two_pairs_and_a_free_place()
        self.mark()
        self.leave(fillers[1], trip)
        self.assertIn(ann.id, self.going(trip))
        self.assertEqual("Gus", self.guest_of(trip, ann))
        body = self.one(ann, "promoted")["body"]
        self.assertIn("Gus", body)
        self.assertIn("both going", body)
        self.assertEqual([raj.id], self.waiting(trip))

    def test_example_06_offer_is_cut_short_by_the_late_window(self):
        trip, _, ann, raj = self.two_pairs_and_a_free_place(london(6, 10, 15))
        self.assertIn("until Fri 11 June 09:00", self.one(ann, "offer")["body"])
        self.mark()
        self.set_time(london(6, 11, 9))
        self.one(ann, "free_place")
        self.one(raj, "free_place")
        self.accept(raj, trip)
        self.assertIn(raj.id, self.going(trip))
        self.assertIsNone(self.guest_of(trip, raj))

    def test_example_07_late_free_place_taken_without_guest(self):
        trip = self.trip(places=2)
        fillers = self.fill(trip, 2)
        ann, raj = self.add("Ann Ames"), self.add("Raj Rao")
        self.join(ann, trip, "Gus")
        self.join(raj, trip)
        self.set_time(london(6, 11, 18))
        self.mark()
        self.leave(fillers[0], trip)
        self.assertIn("without your guest", self.one(ann, "free_place")["body"])
        self.assertNotIn("without your guest", self.one(raj, "free_place")["body"])
        self.accept(ann, trip)
        self.assertIn(ann.id, self.going(trip))
        self.assertIsNone(self.guest_of(trip, ann))

    def test_example_08_phone_signup_on_a_full_walk_joins_the_queue(self):
        trip = self.trip()
        self.fill(trip, 1)
        raj, sue = self.add("Raj Rao"), self.add("Sue Shaw")
        self.join(raj, trip)
        self.set_time(london(6, 1, 12))
        self.mark()
        self.assertEqual({"status": "waiting", "position": 2}, self.put(sue, trip))
        self.assertIn("number 2", self.one(sue, "waiting")["body"])
        self.assertEqual([raj.id, sue.id], self.waiting(trip))

    def test_example_09_late_extra_place_is_first_come(self):
        trip = self.trip(places=12)
        self.fill(trip, 12)
        raj, sue = self.add("Raj Rao"), self.add("Sue Shaw")
        self.join(raj, trip)
        self.join(sue, trip)
        self.set_time(london(6, 11, 20))
        self.mark()
        self.ok(self.org, "PATCH", f"/trips/{trip}", {"places": 13})
        self.assertEqual([raj.id, sue.id], self.waiting(trip))
        self.one(raj, "free_place")
        self.one(sue, "free_place")
        self.one(self.org, "contact_notice")

    def test_example_10_moving_the_walk_gives_the_place_to_the_first_in_line(self):
        trip = self.trip()
        fillers = self.fill(trip, 1)
        raj, sue = self.add("Raj Rao"), self.add("Sue Shaw")
        self.join(raj, trip)
        self.join(sue, trip)
        self.set_time(london(6, 11, 12))
        self.leave(fillers[0], trip)
        self.mark()
        self.ok(self.org, "PATCH", f"/trips/{trip}", {"starts_at": london(6, 19, 9)})
        self.assertEqual([raj.id], self.going(trip))
        for person in (raj, sue):
            body = self.one(person, "moved")["body"]
            self.assertIn("Sat 12 June 09:00", body)
            self.assertIn("Sat 19 June 09:00", body)
        self.one(raj, "promoted")
        self.one(sue, "gone")

    def test_example_11_rejoining_gets_a_fresh_reminder(self):
        trip = self.trip(places=2)
        kim = self.add("Kim Kay")
        self.join(kim, trip)
        self.set_time(london(6, 10, 9))
        self.one(kim, "reminder")
        self.leave(kim, trip)
        self.set_time(london(6, 10, 19))
        self.mark()
        self.assertEqual({"status": "going"}, self.join(kim, trip))
        self.assertEqual(["signup", "reminder"], self.kinds(kim))

    def test_example_12_late_promotion_brings_the_reminder_at_once(self):
        trip = self.trip()
        fillers = self.fill(trip, 1)
        raj = self.add("Raj Rao")
        self.join(raj, trip)
        self.set_time(london(6, 10, 15))
        self.mark()
        self.leave(fillers[0], trip)
        self.assertEqual(["promoted", "reminder"], self.kinds(raj))
        self.assertEqual("You now have a place on Malham, Sat 12 June 09:00",
                         self.one(raj, "promoted")["subject"])
        self.assertIn("drop out", self.one(raj, "reminder")["body"])

    def test_example_13_moving_past_the_reminder_time(self):
        trip = self.trip(starts=london(6, 19, 9))
        fillers = self.fill(trip, 1)
        raj = self.add("Raj Rao")
        self.join(raj, trip)
        self.set_time(london(6, 9, 12))
        self.mark()
        self.ok(self.org, "PATCH", f"/trips/{trip}", {"starts_at": london(6, 10, 14)})
        self.assertEqual(["moved", "reminder"], self.kinds(fillers[0]))
        self.assertEqual(["moved"], self.kinds(raj))
        body = self.one(fillers[0], "moved")["body"]
        self.assertIn("Sat 19 June 09:00", body)
        self.assertIn("Thu 10 June 14:00", body)

    def test_example_14_new_time_same_day_new_reminder(self):
        trip = self.trip(places=2)
        people = self.fill(trip, 2)
        self.set_time(london(6, 10, 9))
        self.set_time(london(6, 11, 8))
        self.mark()
        self.ok(self.org, "PATCH", f"/trips/{trip}", {"starts_at": london(6, 12, 10)})
        self.settle()
        for person in people:
            self.assertEqual(["moved", "reminder"], self.kinds(person))
            self.assertIn("Sat 12 June 09:00", self.one(person, "moved")["body"])
            self.assertIn("Sat 12 June 10:00", self.one(person, "moved")["body"])
            self.assertIn("10:00", self.one(person, "reminder")["body"])

    def test_example_15_guest_refused_while_place_is_held(self):
        trip = self.trip(places=3)
        fillers = self.fill(trip, 2)
        ann, raj = self.add("Ann Ames"), self.add("Raj Rao")
        self.join(ann, trip)
        self.join(raj, trip, "Gita")
        self.leave(fillers[0], trip)  # one place free, offered to Raj
        self.one(raj, "offer")
        ann.session  # log in before counting mail
        self.mark()
        error = self.refused(ann, "POST", f"/trips/{trip}/signup", {"guest_name": "Gus"})
        self.assertEqual("That place is being held for someone on the waiting list", error)
        self.assertIsNone(self.guest_of(trip, ann))
        self.assertIn(ann.id, self.going(trip))
        self.assertEqual([], self.mail(ann))

    def test_example_16_guest_allowed_once_the_offer_has_run_out(self):
        trip = self.trip(places=3)
        fillers = self.fill(trip, 2)
        ann, raj = self.add("Ann Ames"), self.add("Raj Rao")
        self.join(ann, trip)
        self.join(raj, trip, "Gita")
        self.leave(fillers[0], trip)
        self.set_time(london(5, 3, 9))
        self.mark()
        self.join(ann, trip, "Gus")
        self.assertEqual("Gus", self.guest_of(trip, ann))
        self.assertEqual(3, self.view(trip)["places_taken"])
        self.one(ann, "guest")
        self.assertEqual([raj.id], self.waiting(trip))

    def test_example_17_changing_the_guest_name(self):
        trip = self.trip(places=2)
        ann = self.add("Ann Ames")
        self.join(ann, trip, "Bob Hale")
        self.mark()
        self.assertEqual({"status": "going"}, self.join(ann, trip, "Carol Hale"))
        self.assertEqual("Carol Hale", self.guest_of(trip, ann))
        self.assertEqual(2, self.view(trip)["places_taken"])
        self.assertIn("Carol Hale", self.one(ann, "guest")["body"])

    def test_example_18_over_full_walk_does_not_move_anyone_up(self):
        trip = self.trip(places=12)
        people = self.fill(trip, 12)
        raj = self.add("Raj Rao")
        self.join(raj, trip)
        self.ok(self.org, "PATCH", f"/trips/{trip}", {"places": 10})
        self.mark()
        self.leave(people[0], trip)
        self.assertEqual(11, self.view(trip)["places_taken"])
        self.leave(people[1], trip)
        self.assertEqual([raj.id], self.waiting(trip))
        self.assertEqual([], self.mail(raj))
        self.leave(people[2], trip)
        self.assertIn(raj.id, self.going(trip))

    def test_example_19_demoted_organiser_loses_access_at_once(self):
        self.stop()
        with open(f"{self.data}/config.json", "w") as f:
            f.write('{"club_contact": "hello@club.test"}')
        self.start()
        priya = self.add("Priya Patel", organiser=True)
        trip = self.trip(by=priya, places=2)
        self.assertEqual([priya.id], [c["member_id"] for c in self.view(trip)["contacts"]])
        self.ok(self.org, "PATCH", f"/members/{priya.id}", {"organiser": False})
        self.refused(priya, "POST", "/trips",
                     {"title": "X", "starts_at": london(7, 1), "places": 1})
        self.assertEqual([], self.view(trip)["contacts"])
        ann = self.add("Ann Ames")
        self.mark()
        self.join(ann, trip)
        self.assertEqual(["hello@club.test"], self.one(ann, "signup")["reply_to"])

    def test_example_20_removing_a_member_frees_both_places(self):
        trip = self.trip(places=2)
        dave, raj, sue = self.add("Dave Dunn"), self.add("Raj Rao"), self.add("Sue Shaw")
        self.join(dave, trip, "Di")
        self.join(raj, trip)
        self.join(sue, trip)
        self.set_time(london(6, 11, 15))
        self.mark()
        self.ok(self.org, "DELETE", f"/members/{dave.id}")
        self.settle()
        self.assertEqual([], self.mail(dave))
        self.assertEqual([], self.going(trip))
        self.assertEqual(0, self.view(trip)["places_taken"])
        for person in (raj, sue):
            self.assertIn("2 places", self.one(person, "free_place")["body"])
        self.assertIn("Dave Dunn", self.one(self.org, "contact_notice")["body"])

    def test_example_21_adding_a_removed_address_restores_the_record(self):
        past = self.trip(title="Ingleton", starts=london(5, 2, 9), places=2)
        future = self.trip(places=2)
        dave = self.add("Dave Dunn")
        self.join(dave, past)
        self.join(dave, future)
        old_session = dave.session
        self.assertEqual(200, self.request_link(dave.email)[0])
        self.settle()
        old_token = self.token_from(self.mail(dave, "login")[-1])
        self.set_time(london(5, 3, 9))
        self.ok(self.org, "DELETE", f"/members/{dave.id}")
        self.set_time(london(5, 4, 9))
        again = self.add("David Dunne", email=" DAVE.dunn@club.test ", phone="0123")
        self.assertEqual(dave.id, again.id)
        self.assertEqual([{"member_id": dave.id, "name": "David Dunne", "phone": "0123",
                           "guest_name": None}], self.view(past)["going"])
        self.assertEqual([], self.view(future)["going"])
        self.assertEqual(401, self.server.request("GET", "/trips", session=old_session)[0])
        self.assertEqual(401, self.server.request("POST", "/login", {"token": old_token})[0])

    def test_example_22_correcting_an_address(self):
        self.stop()
        self.start(MAIL_SENDER="tests.flaky_sender:FlakySender")
        sue = self.add("Sue Shaw", email="sue@wrnog.test")
        trip = self.trip()
        session = sue.session
        self.request_link(sue.email)
        self.settle()
        token = self.token_from(self.mail(sue, "login")[-1])
        self.mail_down()
        self.put(sue, trip)
        self.mark()
        self.ok(self.org, "PATCH", f"/members/{sue.id}", {"email": "sue@right.test"})
        self.assertEqual(401, self.server.request("GET", "/trips", session=session)[0])
        self.assertEqual(401, self.server.request("POST", "/login", {"token": token})[0])
        self.mail_down(False)
        self.one(Person(self, "sue@right.test"), "signup")
        self.assertEqual([], self.mail("sue@wrnog.test"))

    def down_mail_promotion(self):
        self.stop()
        self.start(MAIL_SENDER="tests.flaky_sender:FlakySender")
        trip = self.trip()
        fillers = self.fill(trip, 1)
        raj = self.add("Raj Rao")
        self.join(raj, trip)
        raj.session, fillers[0].session  # log in while mail still works
        self.settle()
        self.mail_down()
        self.mark()
        self.leave(fillers[0], trip)
        return trip, raj

    def test_example_23_failed_mail_is_retried_and_sent_once(self):
        trip, raj = self.down_mail_promotion()
        self.assertEqual([raj.id], self.going(trip))
        self.settle()
        entry = [f for f in self.failures() if f["to"] == raj.email]
        self.assertEqual(["retrying"], [f["status"] for f in entry])
        self.mail_down(False)
        self.one(raj, "promoted")
        self.assertEqual([], self.failures())

    def test_example_24_superseded_mail_is_never_sent(self):
        trip, raj = self.down_mail_promotion()
        self.leave(raj, trip)
        self.mail_down(False)
        self.assertEqual(["dropout"], self.kinds(raj))

    def test_example_25_failures_list_does_not_show_the_link(self):
        self.stop()
        self.start(MAIL_SENDER="tests.flaky_sender:FlakySender")
        sue = self.add("Sue Shaw")
        self.org.session
        self.mail_down()
        self.request_link(sue.email)
        self.settle()
        [entry] = self.failures()
        self.assertEqual(sue.email, entry["to"])
        self.assertTrue(entry["subject"])
        self.assertEqual(london(5, 1, 9), entry["at"])
        self.assertNotIn("token", str(entry))
        self.assertNotIn("body", entry)

    def test_example_26_missed_reminders_go_out_once_on_restart(self):
        early = self.trip(title="Early", starts=london(6, 11, 14))
        walk = self.trip(places=2)
        eve = self.add("Eve Eames")
        self.join(eve, early)
        people = self.fill(walk, 2)
        self.set_time(london(6, 9, 18))
        self.one(eve, "reminder")
        self.stop()
        self.mark()
        self.set_time(london(6, 11, 12), settle=False)
        self.start()
        self.settle()
        self.assertEqual([], self.mail(eve))
        for person in people:
            self.one(person, "reminder")
        self.stop()
        self.start()
        self.settle()
        self.assertEqual(2, len(self.mail(kind="reminder")))

    def test_example_27_first_day(self):
        reply = self.log_in(ORGANISER)
        self.assertTrue(reply["organiser"])
        members = self.ok(self.org, "GET", "/members")["members"]
        self.assertEqual(["Organiser"], [m["name"] for m in members])
        self.assertEqual([], self.ok(self.org, "GET", "/trips")["trips"])
        self.add("Ann Ames")
        self.settle()
        self.assertEqual({"login"}, {m["kind"] for _, m in self.outbox()})
        self.assertEqual({ORGANISER}, {m["to"] for _, m in self.outbox()})

    def test_example_28_walk_for_tomorrow(self):
        self.set_time(london(5, 1, 12))
        trip = self.trip(starts=london(5, 2, 9), places=8)
        self.mark()
        people = self.fill(trip, 8)
        for person in people:
            self.assertEqual(["signup", "reminder"], self.kinds(person))
            message = self.one(person, "signup")
            self.assertEqual([ORGANISER], message["reply_to"])
            self.assertIn(ORGANISER, message["body"])

    def test_example_29_new_organiser_setting_is_ignored_later(self):
        self.set_time(london(6, 1, 9))
        self.stop()
        self.start(ORGANISER_EMAIL="other@club.test")
        self.mark()
        self.assertEqual(200, self.request_link("other@club.test")[0])
        self.settle()
        self.assertEqual([], self.mail())
        self.assertTrue(self.log_in(ORGANISER)["organiser"])
        members = self.ok(self.org, "GET", "/members")["members"]
        self.assertEqual([ORGANISER], [m["email"] for m in members])

    def test_example_30_replies_go_to_the_longest_standing_organiser(self):
        second = self.add("Sam Second", organiser=True)
        self.set_time(london(5, 2, 9))
        third = self.add("Tia Third", organiser=True)
        trip = self.trip(places=2)  # the first organiser is its only contact
        self.ok(second, "DELETE", f"/members/{self.org.id}")
        self.assertEqual([], self.ok(third, "GET", f"/trips/{trip}")["contacts"])
        ann = self.add("Ann Ames", by=second)
        self.mark()
        self.ok(second, "POST", f"/trips/{trip}/signup", {"member_id": ann.id})
        self.assertEqual([second.email], self.one(ann, "signup")["reply_to"])

    def test_example_31_three_links_an_hour(self):
        sue = self.add("Sue Shaw")
        self.mark()
        replies = []
        for minute in (0, 5, 10, 20):
            self.set_time(london(5, 1, 10, minute))
            replies.append(self.request_link(sue.email))
        self.settle()
        self.assertEqual(1, len({str(r) for r in replies}))
        links = self.mail(sue, "login")
        self.assertEqual(3, len(links))
        self.set_time(london(5, 8, 9, 59))
        for message in links:
            status, _ = self.server.request("POST", "/login", {"token": self.token_from(message)})
            self.assertEqual(200, status)
        self.set_time(london(5, 8, 10, 11))
        status, _ = self.server.request("POST", "/login", {"token": self.token_from(links[0])})
        self.assertEqual(401, status)
        self.set_time(london(5, 9, 10))
        for minute in (0, 5, 10):
            self.set_time(london(5, 9, 10, minute))
            self.request_link(sue.email)
        self.mark()
        self.set_time(london(5, 9, 11, 1))
        self.request_link(sue.email)
        self.settle()
        self.assertEqual(1, len(self.mail(sue, "login")))

    def test_example_32_walk_created_inside_the_late_window(self):
        self.set_time(london(6, 11, 15))
        trip = self.trip(places=2)
        people = self.fill(trip, 2)
        raj, sue = self.add("Raj Rao"), self.add("Sue Shaw")
        self.join(raj, trip)
        self.join(sue, trip)
        self.set_time(london(6, 11, 19))
        self.mark()
        self.leave(people[0], trip)
        self.assertEqual([raj.id, sue.id], self.waiting(trip))
        self.one(raj, "free_place")
        self.one(sue, "free_place")

    def test_example_33_others_are_told_the_place_has_gone(self):
        trip = self.trip()
        fillers = self.fill(trip, 1)
        raj, sue = self.add("Raj Rao"), self.add("Sue Shaw")
        self.join(raj, trip)
        self.join(sue, trip)
        self.set_time(london(6, 11, 12))
        self.leave(fillers[0], trip)
        self.mark()
        self.accept(sue, trip)
        self.assertEqual(["promoted", "reminder"], self.kinds(sue))
        self.one(raj, "gone")
        self.assertEqual([], self.mail(self.org))
        error = self.refused(raj, "POST", f"/trips/{trip}/accept", {})
        self.assertEqual("That place has already been taken", error)
        self.assertEqual([raj.id], self.waiting(trip))
