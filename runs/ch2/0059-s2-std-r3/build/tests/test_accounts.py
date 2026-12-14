from tests.support import ORGANISER, ClubTest


class LoginTests(ClubTest):
    def test_link_works_repeatedly_for_seven_days_only(self) -> None:
        token = self.link_token(ORGANISER)
        self.set_time("2027-05-08T11:59:59Z")
        self.call("POST", "/login", {"token": token})
        self.call("POST", "/login", {"token": token})
        self.set_time("2027-05-08T12:00:00Z")
        self.call("POST", "/login", {"token": token}, status=401)

    def test_session_lasts_ninety_days(self) -> None:
        self.set_time("2027-07-30T11:59:59Z")
        self.call("GET", "/trips", session=self.boss)
        self.set_time("2027-07-30T12:00:00Z")
        self.call("GET", "/trips", session=self.boss, status=401)

    def test_unknown_address_gets_the_same_reply_and_no_mail(self) -> None:
        before = len(self.mails())
        self.assertEqual(self.call("POST", "/login/request", {"email": "who@example.org"}), {})
        self.assertEqual(len(self.mails()), before)

    def test_login_mail_is_limited_per_hour(self) -> None:
        for _ in range(30):
            self.call("POST", "/login/request", {"email": ORGANISER})
        self.assertEqual(len(self.mails("login")), 20)

    def test_members_cannot_do_organiser_work_or_act_for_others(self) -> None:
        _, _, ann = self.member("Ann Lee")
        bob_id, _, _ = self.member("Bob Ray")
        trip = self.trip()
        self.call("POST", "/trips", {}, ann, 403)
        self.call("POST", f"/trips/{trip}/signup", {"member_id": bob_id}, ann, 403)
        self.call("GET", "/trips", status=401)


class RemovalTests(ClubTest):
    def test_removed_member_is_logged_out_and_their_place_passes_on(self) -> None:
        ann_id, ann_email, ann = self.member("Ann Lee")
        _, bob_email, bob = self.member("Bob Ray")
        trip = self.trip(places=1)
        self.signup(trip, ann)
        self.signup(trip, bob)
        self.call("DELETE", f"/members/{ann_id}", session=self.boss)
        self.call("GET", "/trips", session=ann, status=401)
        self.assertIn("You're in", self.mails("booking", bob_email)[-1].subject)
        links = len(self.mails("login", ann_email))
        self.call("POST", "/login/request", {"email": ann_email})
        self.assertEqual(len(self.mails("login", ann_email)), links)

    def test_past_trips_keep_removed_members_and_they_can_be_added_again(self) -> None:
        ann_id, ann_email, ann = self.member("Ann Lee")
        trip = self.trip()
        self.signup(trip, ann)
        self.set_time("2027-05-11T00:00:00Z")
        self.call("DELETE", f"/members/{ann_id}", session=self.boss)
        going = self.show(trip, self.boss)["going"]
        self.assertEqual(going, [{"member_id": ann_id, "name": "Ann Lee", "phone": "07700 900123"}])
        body = {"email": ann_email, "name": "Ann Lee", "phone": "07700 900123"}
        again = self.call("POST", "/members", body, self.boss, 201)
        self.assertEqual(again["id"], ann_id)
        self.call("POST", "/members", body, self.boss, 409)

    def test_the_last_organiser_cannot_be_removed(self) -> None:
        self.call("DELETE", "/members/1", session=self.boss, status=409)
