from tests.support import START, ClubTest


class TripTests(ClubTest):
    def setUp(self) -> None:
        super().setUp()
        _, self.ann_email, self.ann = self.member("Ann Lee")
        _, self.bob_email, self.bob = self.member("Bob Ray")

    def test_fewer_places_removes_nobody_and_more_places_moves_people_up(self) -> None:
        trip = self.trip(places=2)
        self.signup(trip, self.ann)
        self.signup(trip, self.bob)
        self.call("PATCH", f"/trips/{trip}", {"places": 1}, self.boss)
        self.assertEqual(self.taken(trip), 2)
        _, _, cat = self.member("Cat Day")
        self.assertEqual(self.signup(trip, cat)["status"], "waiting")
        self.call("PATCH", f"/trips/{trip}", {"places": 3}, self.boss)
        self.assertEqual(self.taken(trip), 3)

    def test_changes_to_title_or_start_are_emailed_once(self) -> None:
        trip = self.trip()
        self.signup(trip, self.ann)
        self.signup(trip, self.bob)
        for _ in range(2):
            self.call("PATCH", f"/trips/{trip}", {"title": "Coast"}, self.boss)
        self.assertEqual(
            [m.to for m in self.mails("trip_change")], [self.ann_email, self.bob_email]
        )

    def test_cancelling_tells_everyone_and_the_trip_stays_listed(self) -> None:
        trip = self.trip()
        self.signup(trip, self.ann)
        self.signup(trip, self.bob)
        self.call("POST", f"/trips/{trip}/cancel", session=self.boss)
        self.call("POST", f"/trips/{trip}/cancel", session=self.boss)
        self.assertEqual(len(self.mails("trip_change")), 2)
        self.signup(trip, self.ann, status=409)
        listed = self.call("GET", "/trips", session=self.ann)["trips"]
        assert isinstance(listed, list)
        self.assertEqual([t["cancelled"] for t in listed], [True])

    def test_past_trips_are_listed_only_on_request(self) -> None:
        self.trip()
        self.set_time("2027-05-11T00:00:00Z")
        self.assertEqual(self.call("GET", "/trips", session=self.ann), {"trips": []})
        reply = self.call("GET", "/trips", session=self.ann, query="include_past=true")
        assert isinstance(reply["trips"], list)
        self.assertEqual(len(reply["trips"]), 1)

    def test_retried_creation_with_a_key_makes_one_trip(self) -> None:
        body = {"title": "Ridge", "starts_at": START, "places": 2}
        first = self.call("POST", "/trips", body, self.boss, 201, key="abc")
        self.assertEqual(self.call("POST", "/trips", body, self.boss, 201, key="abc"), first)
        self.call("POST", "/trips", {**body, "places": 3}, self.boss, 409, key="abc")

    def test_bad_input_is_refused(self) -> None:
        good = {"title": "Ridge", "starts_at": START, "places": 2}
        for wrong in (
            {"places": 0},
            {"places": True},
            {"places": "2"},
            {"title": "a\nb"},
            {"starts_at": "2027-05-10T08:00:00"},
            {"starts_at": "2027-04-01T08:00:00Z"},
            {"extra": 1},
        ):
            with self.subTest(wrong=wrong):
                self.call("POST", "/trips", {**good, **wrong}, self.boss, 400)
        self.call("GET", "/trips/999", session=self.boss, status=404)
        self.call("PUT", "/trips", session=self.boss, status=405)

    def test_contacts_must_be_organisers(self) -> None:
        trip = self.trip()
        cat_id, _, _ = self.member("Cat Day", organiser=True)
        self.call("PATCH", f"/trips/{trip}", {"contacts": [2]}, self.boss, 400)
        self.call("PATCH", f"/trips/{trip}", {"contacts": [1, cat_id]}, self.boss)
        self.assertEqual(self.show(trip, self.boss)["contacts"], [1, cat_id])
