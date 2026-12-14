from tests.support import ORGANISER, ServerTest


class LoginTest(ServerTest):
    def test_link_works_again_within_seven_days_and_not_after(self) -> None:
        token = self.token_for(ORGANISER)
        for _ in range(2):
            self.assertEqual(self.call("POST", "/login", {"token": token}).status, 200)
        self.set_time("2027-04-08T12:00:00Z")
        self.assertEqual(self.call("POST", "/login", {"token": token}).status, 401)

    def test_session_ends_after_ninety_days(self) -> None:
        self.set_time("2027-06-30T11:59:00Z")
        self.assertEqual(self.call("GET", "/trips", who=self.organiser).status, 200)
        self.set_time("2027-06-30T12:00:00Z")
        self.assertEqual(self.call("GET", "/trips", who=self.organiser).status, 401)

    def test_strangers_get_no_mail_and_the_same_answer(self) -> None:
        answer = self.call("POST", "/login/request", {"email": "who@club.example"})
        self.assertEqual(answer.status, 200)
        self.assertEqual(self.mail(to="who@club.example"), [])


class MembershipTest(ServerTest):
    def test_removal_logs_out_frees_the_place_and_keeps_history(self) -> None:
        ann, bob = self.member("Ann A"), self.member("Bob B")
        past = self.trip(starts_at="2027-04-02T08:00:00Z")
        future = self.trip()
        for trip in (past, future):
            self.sign_up(trip, ann)
        self.sign_up(future, bob)
        self.set_time("2027-04-03T08:00:00Z")
        self.call("DELETE", f"/members/{ann.id}", who=self.organiser)
        self.assertEqual(self.call("GET", "/trips", who=ann).status, 401)
        self.assertIn("Ann A", str(self.show(past, self.organiser)["going"]))
        self.assertIn("Bob B", str(self.show(future, self.organiser)["going"]))
        again = {"email": ann.email, "name": "Ann A", "phone": "07700 900123"}
        answer = self.call("POST", "/members", again, self.organiser)
        self.assertEqual(answer.body, {"id": ann.id})

    def test_the_only_organiser_cannot_be_removed(self) -> None:
        path = f"/members/{self.organiser.id}"
        self.assertEqual(self.call("DELETE", path, who=self.organiser).status, 409)


class TripListTest(ServerTest):
    def test_past_trips_are_hidden_unless_asked_and_cancelled_ones_stay(self) -> None:
        ann = self.member("Ann A")
        past = self.trip(starts_at="2027-04-02T08:00:00Z")
        off = self.trip()
        self.sign_up(off, ann)
        self.call("POST", f"/trips/{off}/cancel", {}, self.organiser)
        self.set_time("2027-04-03T08:00:00Z")
        listed = str(self.call("GET", "/trips", who=ann).body)
        self.assertNotIn(f"'id': {past},", listed)
        self.assertIn("'cancelled': True", listed)
        everything = str(self.call("GET", "/trips?past=true", who=ann).body)
        self.assertIn(f"'id': {past},", everything)
        self.assertEqual(len(self.mail("cancellation", ann.email)), 1)

    def test_repeated_create_with_one_key_makes_one_trip(self) -> None:
        body = {"title": "Fell", "starts_at": "2027-05-01T08:00:00Z", "places": 3}
        key = {"Idempotency-Key": "abc"}
        first = self.call("POST", "/trips", body, self.organiser, key)
        second = self.call("POST", "/trips", body, self.organiser, key)
        self.assertEqual(first.body, second.body)

    def test_bad_input_is_refused(self) -> None:
        for body in (
            {"title": "x", "starts_at": "2027-05-01T08:00:00", "places": 3},
            {"title": "x", "starts_at": "2027-05-01T08:00:00Z", "places": True},
            {"title": "x", "starts_at": "2027-05-01T08:00:00Z", "places": 3, "extra": 1},
        ):
            self.assertEqual(self.call("POST", "/trips", body, self.organiser).status, 400)
