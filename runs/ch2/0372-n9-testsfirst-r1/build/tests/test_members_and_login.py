from tests.support import ClubTest, ORGANISER


class Login(ClubTest):
    def test_same_reply_for_strangers_who_get_no_mail(self):
        self.clear_mail()
        self.assertEqual(self.ok("POST", "/login/request", {"email": "who@example.org"}), {})
        self.assertEqual(self.mail(), [])

    def test_at_most_three_links_an_hour(self):
        self.clear_mail()   # setUp already used one of the organiser's three
        for _ in range(5):
            self.assertEqual(self.ok("POST", "/login/request", {"email": ORGANISER}), {})
        self.assertEqual(len(self.mail(ORGANISER, "login")), 2)
        self.at("2027-04-01T13:00:01Z")
        self.ok("POST", "/login/request", {"email": ORGANISER})
        self.assertEqual(len(self.mail(ORGANISER, "login")), 3)

    def test_link_lasts_seven_days_and_works_twice(self):
        self.clear_mail()
        self.ok("POST", "/login/request", {"email": ORGANISER})
        token = self.mail(kind="login")[0]["body"].split("token=")[1].split()[0]
        self.ok("POST", "/login/request", {"email": ORGANISER})   # does not cancel it
        self.at("2027-04-08T11:00:00Z")
        for _ in range(2):
            self.assertTrue(self.ok("POST", "/login", {"token": token})["organiser"])
        self.at("2027-04-08T12:00:01Z")
        self.refused(401, "POST", "/login", {"token": token})

    def test_session_lasts_ninety_days(self):
        self.at("2027-06-30T11:00:00Z")
        self.ok("GET", "/trips", session=self.org)
        self.at("2027-06-30T12:00:01Z")
        self.refused(401, "GET", "/trips", session=self.org)

    def test_sign_out_one_device_or_all(self):
        a = self.member("Ann")
        other = self.login(a.email)
        third = self.login(a.email)
        self.ok("POST", "/logout", {}, a.session)
        self.refused(401, "GET", "/trips", session=a.session)
        self.ok("GET", "/trips", session=other)
        self.ok("POST", "/logout/all", {}, other)
        self.refused(401, "GET", "/trips", session=third)


class Members(ClubTest):
    def test_address_is_unique_ignoring_case_and_spaces(self):
        self.member("Ann")
        self.refused(409, "POST", "/members",
                     {"email": " ANN@Club.Example ", "name": "A", "phone": ""}, self.org)

    def test_ordinary_members_cannot_organise(self):
        a = self.member("Ann")
        self.refused(403, "POST", "/trips", {"title": "x", "starts_at": "2027-05-01T08:00:00Z", "places": 1}, a.session)
        self.refused(403, "GET", "/log", session=a.session)

    def test_removal_switches_off_frees_places_and_sends_them_nothing(self):
        a, b = self.member("Ann"), self.member("Bob")
        t = self.trip()
        self.signup(t, a), self.signup(t, b)
        self.clear_mail()
        self.ok("DELETE", f"/members/{a.id}", session=self.org)
        self.assertEqual(self.mail(a.email), [])
        self.refused(401, "GET", "/trips", session=a.session)
        self.assertEqual(self.me(t, b)["status"], "going")
        listed = {m["id"]: m for m in self.ok("GET", "/members", session=self.org)["members"]}
        self.assertFalse(listed[a.id]["active"])
        again = self.ok("POST", "/members", {"email": a.email, "name": "Ann B", "phone": ""},
                        self.org, status=201)
        self.assertEqual(again["id"], a.id)

    def test_past_trips_still_show_a_removed_member(self):
        a = self.member("Ann")
        t = self.trip()
        self.signup(t, a)
        self.at("2027-05-02T00:00:00Z")
        self.ok("DELETE", f"/members/{a.id}", session=self.org)
        self.assertEqual(self.view(t)["going"][0]["name"], "Ann Smith")

    def test_the_last_organiser_cannot_be_removed_or_demoted(self):
        me = self.ok("GET", "/members", session=self.org)["members"][0]["id"]
        self.refused(409, "DELETE", f"/members/{me}", session=self.org)
        self.refused(409, "PATCH", f"/members/{me}", {"organiser": False}, self.org)

    def test_erasing_leaves_an_unnamed_entry(self):
        a = self.member("Ann")
        t = self.trip(places=2)
        self.signup(t, a, guest="Gil")
        self.at("2027-05-02T00:00:00Z")   # the trip is now history
        self.ok("POST", f"/members/{a.id}/erase", {}, self.org)
        entry = self.view(t)["going"][0]
        self.assertEqual((entry["name"], entry["phone"], entry["guest_name"]),
                         ("Former member", "", "Former member"))
        self.assertNotIn(a.email, str(self.ok("GET", "/log", session=self.org)))

    def test_organiser_signs_a_phoning_member_up_and_it_is_logged(self):
        a = self.member("Ann")
        t = self.trip()
        reply = self.ok("POST", f"/trips/{t}/signup", {"member_id": a.id}, self.org)
        self.assertEqual(reply, {"status": "going"})
        self.assertEqual(len(self.mail(a.email, "signed_up")), 1)
        self.ok("POST", f"/trips/{t}/dropout", {"member_id": a.id}, self.org)
        log = self.ok("GET", "/log", session=self.org)["log"]
        self.assertEqual(log[-1], {"at": "2027-04-01T12:00:00Z", "by": ORGANISER,
                                   "action": "dropout", "member": a.email, "trip_id": t})

    def test_a_member_cannot_act_for_another(self):
        a, b = self.member("Ann"), self.member("Bob")
        t = self.trip()
        self.refused(403, "POST", f"/trips/{t}/signup", {"member_id": b.id}, a.session)
