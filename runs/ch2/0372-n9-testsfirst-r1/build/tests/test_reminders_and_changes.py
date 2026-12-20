from tests.support import ClubTest, ORGANISER, REMINDER_DUE, TRIP, LATE


class Reminders(ClubTest):
    def test_sent_once_two_days_before_at_nine_to_those_with_a_place_only(self):
        a, b = self.member("Ann"), self.member("Bob")
        t = self.trip()
        self.signup(t, a), self.signup(t, b)
        self.at("2027-04-29T07:59:59Z")
        self.assertEqual(self.mail(kind="reminder"), [])
        self.at(REMINDER_DUE)
        self.at("2027-04-29T10:00:00Z")
        [mail] = self.mail(kind="reminder")
        self.assertEqual(mail["to"], a.email)
        self.assertIn("09:00", mail["body"])
        self.assertIn("drop out", mail["body"].lower())
        self.assertEqual(mail["reply_to"], [ORGANISER])

    def test_late_sign_up_is_reminded_at_once_and_never_twice(self):
        a = self.member("Ann")
        t = self.trip()
        self.at("2027-04-29T12:00:00Z")
        self.signup(t, a)
        self.assertEqual(len(self.mail(a.email, "reminder")), 1)
        self.dropout(t, a), self.signup(t, a)
        self.assertEqual(len(self.mail(a.email, "reminder")), 1)

    def test_not_resent_after_restart_but_sent_if_missed(self):
        a = self.member("Ann")
        t = self.trip()
        self.signup(t, a)
        self.app.stop()
        self._write_now("2027-04-29T15:00:00Z")   # server was down when it was due
        self.boot()
        self.app.tick()
        self.boot()
        self.app.tick()
        self.assertEqual(len(self.mail(a.email, "reminder")), 1)

    def test_none_once_the_trip_has_started(self):
        a = self.member("Ann")
        t = self.trip()
        self.signup(t, a)
        self.at(TRIP)
        self.assertEqual(self.mail(kind="reminder"), [])

    def test_a_new_date_gets_a_new_reminder(self):
        a = self.member("Ann")
        t = self.trip()
        self.signup(t, a)
        self.at(REMINDER_DUE)
        self.ok("PATCH", f"/trips/{t}", {"starts_at": "2027-05-08T08:00:00Z"}, self.org)
        self.assertEqual(len(self.mail(a.email, "trip_changed")), 1)
        self.assertEqual(self.me(t, a)["status"], "going")
        self.at("2027-05-06T08:00:00Z")
        self.assertEqual(len(self.mail(a.email, "reminder")), 2)

    def test_the_background_timer_sends_without_any_request(self):
        import time
        a = self.member("Ann")
        t = self.trip()
        self.signup(t, a)
        self.app.start()
        self._write_now(REMINDER_DUE)
        deadline = time.time() + 2
        while not self.mail(a.email, "reminder") and time.time() < deadline:
            time.sleep(0.05)
        self.assertEqual(len(self.mail(a.email, "reminder")), 1)


class TripChanges(ClubTest):
    def test_cancelling_emails_everyone_and_the_trip_stays_listed(self):
        a, b = self.member("Ann"), self.member("Bob")
        t = self.trip()
        self.signup(t, a), self.signup(t, b)
        reply = self.ok("POST", f"/trips/{t}/cancel", {"reason": "Flooded paths"}, self.org)
        self.assertEqual((reply["cancelled"], reply["cancel_reason"]), (True, "Flooded paths"))
        for p in (a, b):
            [mail] = self.mail(p.email, "trip_cancelled")
            self.assertIn("Flooded paths", mail["body"])
        [listed] = self.ok("GET", "/trips", session=a.session)["trips"]
        self.assertTrue(listed["cancelled"])
        self.refused(409, "POST", f"/trips/{t}/signup", {}, a.session)
        self.refused(409, "PATCH", f"/trips/{t}", {"title": "Again"}, self.org)

    def test_a_title_change_sends_nothing(self):
        a = self.member("Ann")
        t = self.trip()
        self.signup(t, a)
        self.clear_mail()
        self.ok("PATCH", f"/trips/{t}", {"title": "New", "description": "Bring lunch"}, self.org)
        self.assertEqual(self.mail(), [])

    def test_once_started_no_signups_dropouts_or_edits(self):
        a, b = self.member("Ann"), self.member("Bob")
        t = self.trip(places=2)
        self.signup(t, a)
        self.at(TRIP)
        for path, who in (("signup", b), ("dropout", a)):
            self.assertIn("started", self.refused(409, "POST", f"/trips/{t}/{path}", {}, who.session))
        self.refused(409, "PATCH", f"/trips/{t}", {"places": 3}, self.org)
        self.refused(409, "POST", f"/trips/{t}/cancel", {}, self.org)
        self.assertEqual([p["member_id"] for p in self.view(t)["going"]], [a.id])

    def test_past_dates_and_no_places_are_refused(self):
        for body in ({"title": "x", "starts_at": "2027-01-01T00:00:00Z", "places": 3},
                     {"title": "x", "starts_at": TRIP, "places": 0}):
            self.refused(400, "POST", "/trips", body, self.org)

    def test_past_trips_only_when_asked_and_soonest_first(self):
        later = self.trip(starts_at="2027-06-01T08:00:00Z")
        sooner = self.trip(starts_at=TRIP)
        ids = lambda path: [x["id"] for x in self.ok("GET", path, session=self.org)["trips"]]
        self.assertEqual(ids("/trips"), [sooner, later])
        self.at("2027-05-02T00:00:00Z")
        self.assertEqual(ids("/trips"), [later])
        self.assertEqual(ids("/trips?past=true"), [sooner, later])

    def test_replies_go_to_contacts_or_else_the_club(self):
        self.config(club_contact="hello@club.example")
        a = self.member("Ann")
        t = self.trip()
        self.ok("PATCH", f"/trips/{t}", {"contacts": []}, self.org)
        self.signup(t, a)
        self.assertEqual(self.mail(a.email, "signed_up")[-1]["reply_to"], ["hello@club.example"])


class Privacy(ClubTest):
    def setUp(self):
        super().setUp()
        self.a = self.member("Ann", "Jones")
        self.b = self.member("Mary", "O'Neil")
        self.c = self.member("Cat")
        self.t = self.trip(places=3)
        self.signup(self.t, self.a)
        self.signup(self.t, self.b, guest="Gil Secret")
        self.signup(self.t, self.c)

    def test_a_member_with_a_place_sees_the_others_by_first_name_and_initial(self):
        trip = self.view(self.t, self.a)
        self.assertEqual(trip["going"], [{"name": "Mary O. + guest"}])
        self.assertNotIn("waiting", trip)
        self.assertNotIn("waiting_count", trip)

    def test_a_member_without_a_place_sees_only_numbers_and_their_position(self):
        trip = self.view(self.t, self.c)
        self.assertNotIn("going", trip)
        self.assertNotIn("waiting_count", trip)
        self.assertEqual((trip["places_taken"], trip["me"]["position"]), (3, 1))

    def test_organisers_see_names_and_phones(self):
        trip = self.view(self.t)
        self.assertEqual(trip["going"][0],
                         {"member_id": self.a.id, "name": "Ann Jones", "phone": "0700 Ann", "guest_name": None})
        self.assertEqual(trip["waiting"][0]["name"], "Cat Smith")
        self.assertEqual(trip["waiting_count"], 1)
        self.assertEqual(trip["contacts"][0]["name"], "Organiser")
