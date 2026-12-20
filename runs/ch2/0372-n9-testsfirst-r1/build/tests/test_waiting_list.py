from tests.support import ClubTest, LATE, ORGANISER


class FirstComeFirstServed(ClubTest):
    def test_first_waiting_gets_a_freed_place_automatically_and_is_emailed(self):
        a, b, c = self.member("Ann"), self.member("Bob"), self.member("Cat")
        t = self.trip(places=1)
        self.assertEqual(self.signup(t, a), {"status": "going"})
        self.assertEqual(self.signup(t, b), {"status": "waiting", "position": 1})
        self.assertEqual(self.signup(t, c), {"status": "waiting", "position": 2})
        self.assertEqual(self.dropout(t, a), {"status": "none"})
        self.assertEqual(self.me(t, b)["status"], "going")
        self.assertEqual(len(self.mail(b.email, "promoted")), 1)
        self.assertEqual(self.me(t, c)["position"], 1)

    def test_signing_up_again_changes_nothing_and_sends_nothing(self):
        a = self.member("Ann")
        t = self.trip()
        self.signup(t, a)
        self.clear_mail()
        self.assertEqual(self.signup(t, a), {"status": "going"})
        self.assertEqual(self.mail(), [])

    def test_rejoining_a_full_trip_goes_to_the_back(self):
        a, b, c = self.member("Ann"), self.member("Bob"), self.member("Cat")
        t = self.trip()
        self.signup(t, a), self.signup(t, b), self.signup(t, c)
        self.dropout(t, b)
        self.assertEqual(self.signup(t, b), {"status": "waiting", "position": 2})

    def test_raising_places_promotes_and_lowering_throws_nobody_off(self):
        a, b, c = self.member("Ann"), self.member("Bob"), self.member("Cat")
        t = self.trip()
        self.signup(t, a), self.signup(t, b)
        self.ok("PATCH", f"/trips/{t}", {"places": 2}, self.org)
        self.assertEqual(self.me(t, b)["status"], "going")
        self.ok("PATCH", f"/trips/{t}", {"places": 1}, self.org)
        self.assertEqual(self.view(t)["places_taken"], 2)
        self.assertEqual(self.signup(t, c)["status"], "waiting")
        self.dropout(t, a)   # still full: nobody moves up
        self.assertEqual(self.me(t, c)["status"], "waiting")


class Guests(ClubTest):
    def test_member_and_guest_wait_together(self):
        a, b = self.member("Ann"), self.member("Bob")
        t = self.trip(places=2)
        self.signup(t, a)
        self.assertEqual(self.signup(t, b, guest="Gil")["status"], "waiting")
        self.assertEqual(self.view(t)["places_taken"], 1)

    def test_adding_a_guest_on_a_full_trip_is_refused_and_booking_stays(self):
        a = self.member("Ann")
        t = self.trip(places=1)
        self.signup(t, a)
        self.refused(409, "POST", f"/trips/{t}/signup", {"guest_name": "Gil"}, a.session)
        me = self.me(t, a)
        self.assertEqual((me["status"], me["guest_name"]), ("going", None))

    def test_guest_party_is_passed_over_but_stays_first_in_line(self):
        a, b, c, d = (self.member(n) for n in ("Ann", "Bob", "Cat", "Dan"))
        t = self.trip(places=2)
        self.signup(t, a), self.signup(t, b)
        self.signup(t, c, guest="Gil")
        self.signup(t, d)
        self.dropout(t, a)
        self.assertEqual(self.me(t, d)["status"], "going")
        self.assertEqual(self.me(t, c)["position"], 1)
        self.dropout(t, b), self.dropout(t, d)
        self.assertEqual(self.me(t, c)["status"], "going")
        self.assertEqual(self.view(t)["places_taken"], 2)

    def test_removing_just_the_guest_keeps_the_member_and_frees_a_place(self):
        a, b = self.member("Ann"), self.member("Bob")
        t = self.trip(places=2)
        self.signup(t, a, guest="Gil")
        self.signup(t, b)
        reply = self.ok("DELETE", f"/trips/{t}/guest", session=a.session)
        self.assertEqual(reply, {"status": "going"})
        self.assertEqual(self.me(t, b)["status"], "going")


class Offers(ClubTest):
    """One place free and only member-plus-guest bookings waiting."""

    def setUp(self):
        super().setUp()
        self.a, self.b, self.c, self.d = (self.member(n) for n in ("Ann", "Bob", "Cat", "Dan"))
        self.t = self.trip(places=1)
        self.signup(self.t, self.a)
        self.signup(self.t, self.b, guest="Gil")
        self.signup(self.t, self.c, guest="Gus")
        self.dropout(self.t, self.a)

    def test_offered_to_the_first_in_line_for_24_hours(self):
        me = self.me(self.t, self.b)
        self.assertEqual(me["status"], "offered")
        self.assertEqual(me["offer_expires_at"], "2027-04-02T12:00:00Z")
        self.assertEqual(len(self.mail(self.b.email, "offer")), 1)
        self.assertEqual(self.mail(self.c.email, "offer"), [])

    def test_nobody_else_can_take_it_while_the_offer_is_held(self):
        self.assertEqual(self.signup(self.t, self.d)["status"], "waiting")
        self.refused(409, "POST", f"/trips/{self.t}/accept", {}, self.c.session)

    def test_accepting_takes_the_place_without_the_guest(self):
        self.assertEqual(self.accept(self.t, self.b), {"status": "going"})
        self.assertIsNone(self.me(self.t, self.b)["guest_name"])
        self.assertEqual(self.view(self.t)["places_taken"], 1)

    def test_unclaimed_offer_passes_to_the_next(self):
        self.at("2027-04-02T12:00:01Z")
        self.assertEqual(self.me(self.t, self.c)["status"], "offered")
        self.assertEqual(self.me(self.t, self.b)["status"], "waiting")
        self.refused(409, "POST", f"/trips/{self.t}/accept", {}, self.b.session)

    def test_claim_hours_comes_from_the_config(self):
        self.config(claim_hours=2)
        self.at("2027-04-02T12:00:01Z")
        self.assertEqual(self.me(self.t, self.c)["offer_expires_at"], "2027-04-02T14:00:01Z")


class LateWindow(ClubTest):
    def setUp(self):
        super().setUp()
        self.a, self.b, self.c, self.d = (self.member(n) for n in ("Ann", "Bob", "Cat", "Dan"))
        self.t = self.trip(places=1)
        self.signup(self.t, self.a)
        self.signup(self.t, self.b)
        self.signup(self.t, self.c)
        self.at(LATE)
        self.clear_mail()
        self.dropout(self.t, self.a)

    def test_everyone_waiting_is_emailed_and_nobody_is_moved_up(self):
        self.assertEqual(len(self.mail(self.b.email, "place_free")), 1)
        self.assertEqual(len(self.mail(self.c.email, "place_free")), 1)
        self.assertEqual(self.view(self.t)["places_taken"], 0)

    def test_first_to_accept_gets_it(self):
        self.assertEqual(self.accept(self.t, self.c), {"status": "going"})
        self.refused(409, "POST", f"/trips/{self.t}/accept", {}, self.b.session)

    def test_a_newcomer_cannot_jump_in(self):
        self.assertEqual(self.signup(self.t, self.d), {"status": "waiting", "position": 3})
        self.assertEqual(len(self.mail(self.d.email, "place_free")), 1)

    def test_contacts_are_told_of_a_late_drop_out(self):
        self.assertEqual(len(self.mail(ORGANISER, "late_dropout")), 1)

    def test_window_length_comes_from_the_config(self):
        self.config(late_window_hours=1)
        t = self.trip(places=1, starts_at="2027-04-30T12:00:00Z")   # three hours away
        self.signup(t, self.a), self.signup(t, self.b)
        self.dropout(t, self.a)
        self.assertEqual(self.me(t, self.b)["status"], "going")
