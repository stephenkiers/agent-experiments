from tests.support import ClubTest, LATE, ORGANISER, REMINDER_DUE


class Edges(ClubTest):
    def setUp(self):
        super().setUp()
        self.a, self.b, self.c, self.d = (self.member(n) for n in ("Ann", "Bob", "Cat", "Dan"))

    def test_an_offer_becomes_first_to_accept_inside_the_last_24_hours(self):
        t = self.trip(places=1)
        self.signup(t, self.a)
        self.signup(t, self.b, guest="Gil"), self.signup(t, self.c, guest="Gus")
        self.at("2027-04-29T12:00:00Z")
        self.dropout(t, self.a)
        self.assertEqual(self.me(t, self.b)["offer_expires_at"], "2027-04-30T08:00:00Z")
        self.clear_mail()
        self.at(LATE)
        self.assertEqual(len(self.mail(kind="place_free")), 2)
        self.at(LATE)
        self.assertEqual(len(self.mail(kind="place_free")), 2)   # told once
        self.assertEqual(self.accept(t, self.c), {"status": "going"})
        self.assertEqual(self.view(t)["places_taken"], 1)

    def test_two_places_free_go_to_the_first_party_even_if_another_holds_the_offer(self):
        t = self.trip(places=1)
        self.signup(t, self.a)
        self.signup(t, self.b, guest="Gil"), self.signup(t, self.c, guest="Gus")
        self.dropout(t, self.a)
        self.at("2027-04-02T13:00:00Z")          # Bob's offer lapsed, Cat holds it
        self.ok("PATCH", f"/trips/{t}", {"places": 2}, self.org)
        self.assertEqual(self.me(t, self.b)["status"], "going")
        self.assertEqual(self.me(t, self.c)["status"], "waiting")

    def test_each_further_late_drop_out_is_announced(self):
        t = self.trip(places=2)
        self.signup(t, self.a), self.signup(t, self.b), self.signup(t, self.c)
        self.at(LATE)
        self.dropout(t, self.a), self.dropout(t, self.b)
        self.assertEqual(len(self.mail(self.c.email, "place_free")), 2)

    def test_removing_a_guest_replies_with_the_waiting_position(self):
        t = self.trip(places=1)
        self.signup(t, self.a)
        self.signup(t, self.b), self.signup(t, self.c, guest="Gil")
        reply = self.ok("DELETE", f"/trips/{t}/guest", session=self.c.session)
        self.assertEqual(reply, {"status": "waiting", "position": 2})

    def test_emails_to_members_never_name_other_members(self):
        t = self.trip(places=1)
        self.signup(t, self.a), self.signup(t, self.b)
        self.at(REMINDER_DUE)
        self.dropout(t, self.a)
        for mail in self.mail(self.b.email):
            self.assertNotIn("Ann", mail["body"])
        self.assertEqual(len(self.mail(self.b.email, "reminder")), 1)   # moved up late

    def test_bad_requests_get_a_sentence_not_a_crash(self):
        t = self.trip()
        for body in ({"member_id": "1"}, {"member_id": 10 ** 30}, {"guest_name": 5}):
            self.refused(400, "POST", f"/trips/{t}/signup", body, self.org)
        self.refused(400, "POST", "/trips", {"title": "x", "starts_at": 5, "places": 1}, self.org)
        self.refused(400, "POST", "/login", [1])
        self.refused(404, "GET", "/trips/999", session=self.org)
        self.refused(401, "GET", "/trips")

    def test_a_restart_does_not_give_a_replaced_first_organiser_rights_again(self):
        self.ok("PATCH", f"/members/{self.a.id}", {"organiser": True}, self.org)
        first = self.ok("GET", "/members", session=self.a.session)["members"][0]["id"]
        self.ok("PATCH", f"/members/{first}", {"organiser": False}, self.a.session)
        self.boot()
        self.assertFalse(self.ok("GET", "/members", session=self.a.session)["members"][0]["organiser"])
