from tests.support import ClubTest

LATE = "2027-05-09T08:00:00Z"  # exactly 24 hours before the start


class WaitingListTests(ClubTest):
    def setUp(self) -> None:
        super().setUp()
        self.ann_id, self.ann_email, self.ann = self.member("Ann Lee")
        self.bob_id, self.bob_email, self.bob = self.member("Bob Ray")
        self.cat_id, self.cat_email, self.cat = self.member("Cat Day")

    def test_full_trip_queues_and_first_in_line_moves_up(self) -> None:
        trip = self.trip(places=1)
        self.assertEqual(self.signup(trip, self.ann), {"status": "going"})
        self.assertEqual(self.signup(trip, self.bob), {"status": "waiting", "position": 1})
        self.assertEqual(self.signup(trip, self.cat), {"status": "waiting", "position": 2})
        self.dropout(trip, self.ann)
        self.assertEqual(self.signup(trip, self.bob), {"status": "going"})
        self.assertEqual(self.signup(trip, self.ann), {"status": "waiting", "position": 2})

    def test_repeating_a_request_sends_no_more_mail(self) -> None:
        trip = self.trip()
        self.signup(trip, self.ann)
        self.signup(trip, self.ann)
        self.assertEqual(len(self.mails("booking", self.ann_email)), 1)
        self.dropout(trip, self.ann)
        self.dropout(trip, self.ann)
        self.assertEqual(len(self.mails("booking", self.ann_email)), 2)

    def test_late_window_offers_the_place_and_first_to_accept_gets_it(self) -> None:
        trip = self.trip(places=1)
        for session in (self.ann, self.bob, self.cat):
            self.signup(trip, session)
        self.set_time(LATE)
        self.dropout(trip, self.ann)
        self.assertEqual(self.taken(trip), 0)
        self.assertEqual([m.to for m in self.mails("offer")], [self.bob_email, self.cat_email])
        accept = f"/trips/{trip}/accept"
        self.assertEqual(self.call("POST", accept, {}, self.cat), {"status": "going"})
        self.assertEqual(self.call("POST", accept, {}, self.cat), {"status": "going"})
        self.call("POST", accept, {}, self.bob, 409)

    def test_late_window_length_comes_from_config(self) -> None:
        (self.data / "config.json").write_text('{"late_window_hours": 0}')
        self.start_server()
        trip = self.trip(places=1)
        self.signup(trip, self.ann)
        self.signup(trip, self.bob)
        self.set_time(LATE)
        self.dropout(trip, self.ann)
        self.assertEqual(self.signup(trip, self.bob), {"status": "going"})

    def test_nothing_changes_once_the_trip_has_started(self) -> None:
        trip = self.trip()
        self.signup(trip, self.ann)
        self.set_time("2027-05-10T08:00:00Z")
        self.signup(trip, self.bob, status=409)
        self.call("POST", f"/trips/{trip}/dropout", {}, self.ann, 409)

    def test_pair_waits_together_and_a_single_passes_them(self) -> None:
        trip = self.trip(places=2)
        self.signup(trip, self.ann)
        self.assertEqual(self.signup(trip, self.bob, "Gus Poe")["status"], "waiting")
        self.assertEqual(self.signup(trip, self.cat), {"status": "going"})
        self.dropout(trip, self.cat)
        self.assertEqual(self.signup(trip, self.cat), {"status": "going"})
        self.dropout(trip, self.cat)
        self.dropout(trip, self.ann)
        self.assertEqual(self.signup(trip, self.bob), {"status": "going"})
        self.assertEqual(self.taken(trip), 2)

    def test_first_waiting_pair_is_skipped_but_keeps_its_place(self) -> None:
        trip = self.trip(places=1)
        self.signup(trip, self.ann)
        self.signup(trip, self.bob, "Gus Poe")
        self.signup(trip, self.cat)
        self.dropout(trip, self.ann)
        self.assertEqual(self.signup(trip, self.cat), {"status": "going"})
        self.assertEqual(self.signup(trip, self.bob), {"status": "waiting", "position": 1})

    def test_guest_can_be_added_only_when_there_is_room(self) -> None:
        trip = self.trip(places=2)
        self.signup(trip, self.ann)
        self.signup(trip, self.bob)
        refused = self.signup(trip, self.ann, "Gus Poe", status=409)
        self.assertIn("unchanged", str(refused["error"]))
        self.assertEqual(self.signup(trip, self.ann), {"status": "going"})
        self.dropout(trip, self.bob)
        self.signup(trip, self.ann, "Gus Poe")
        self.assertEqual(self.taken(trip), 2)

    def test_removing_a_guest_frees_their_place(self) -> None:
        trip = self.trip(places=2)
        self.signup(trip, self.ann, "Gus Poe")
        self.signup(trip, self.bob)
        self.call("POST", f"/trips/{trip}/signup", {"guest_name": None}, self.ann)
        self.assertEqual(self.signup(trip, self.bob), {"status": "going"})

    def test_organiser_signs_up_and_drops_a_member_who_is_emailed(self) -> None:
        trip = self.trip()
        self.signup(trip, self.ann)
        path = f"/trips/{trip}"
        reply = self.call("POST", f"{path}/signup", {"member_id": self.bob_id}, self.boss)
        self.assertEqual(reply, {"status": "waiting", "position": 1})
        self.call("POST", f"{path}/dropout", {"member_id": self.bob_id}, self.boss)
        self.assertEqual(len(self.mails("booking", self.bob_email)), 2)
        self.assertEqual(self.show(int(trip), self.boss)["waiting"], [])

    def test_who_can_see_names_and_phones(self) -> None:
        trip = self.trip(places=3)
        self.signup(trip, self.ann, "Gus Poe")
        self.signup(trip, self.bob)
        self.assertNotIn("going", self.show(trip, self.cat))
        seen = self.show(trip, self.bob)
        self.assertEqual(seen["going"], [{"name": "Ann L."}, {"name": "Gus P."}])
        self.assertNotIn("07700", str(seen))
        self.assertNotIn("waiting", seen)
        full = self.show(trip, self.boss)["going"]
        assert isinstance(full, list)
        self.assertEqual(
            full[0],
            {
                "member_id": self.ann_id,
                "name": "Ann Lee",
                "phone": "07700 900123",
                "guest_name": "Gus Poe",
            },
        )
