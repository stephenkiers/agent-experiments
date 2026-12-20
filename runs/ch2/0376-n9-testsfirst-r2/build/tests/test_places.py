from support import BOSS, LATE, TRIP_AT, ServerCase


class SignUp(ServerCase):
    def test_full_trip_puts_next_member_first_in_the_queue(self):
        t, a, b = self.trip(), self.member("Ann"), self.member("Bob")
        self.assertEqual(self.signup(t, a), {"status": "going"})
        self.assertEqual(self.signup(t, b), {"status": "waiting", "position": 1})
        self.assertEqual(self.view(t, b.session)["me"], {"status": "waiting", "position": 1})
        self.wait_mail(a.email, "going")
        self.wait_mail(b.email, "waiting")

    def test_signing_up_twice_changes_nothing(self):
        t, a = self.trip(), self.member("Ann")
        self.signup(t, a)
        self.assertEqual(self.signup(t, a), {"status": "going"})
        self.assertEqual(self.view(t, a.session)["places_taken"], 1)
        self.wait_mail(a.email, "going")

    def test_freed_place_goes_to_first_waiting_automatically(self):
        t, a, b, c = self.trip(), self.member("Ann"), self.member("Bob"), self.member("Cat")
        for p in (a, b, c):
            self.signup(t, p)
        self.assertEqual(self.dropout(t, a), {"status": "not_going"})
        self.assertEqual(self.view(t, b.session)["me"], {"status": "going"})
        self.assertEqual(self.view(t, c.session)["me"], {"status": "waiting", "position": 1})
        self.wait_mail(b.email, "promoted")

    def test_dropping_out_twice_succeeds(self):
        t, a = self.trip(), self.member("Ann")
        self.signup(t, a)
        self.dropout(t, a)
        self.assertEqual(self.dropout(t, a), {"status": "not_going"})
        self.wait_mail(a.email, "dropped_out")

    def test_nobody_signs_up_or_drops_out_once_started(self):
        t, a, b = self.trip(2), self.member("Ann"), self.member("Bob")
        self.signup(t, a)
        self.clock(TRIP_AT)
        self.refused("trip_started", "POST", f"/trips/{t}/signup", {}, b.session)
        self.refused("trip_started", "POST", f"/trips/{t}/dropout", {}, a.session)
        self.assertEqual(self.view(t, a.session)["me"], {"status": "going"})

    def test_organiser_signs_up_and_drops_a_phoning_member(self):
        t, a, b = self.trip(), self.member("Ann"), self.member("Bob")
        self.signup(t, a)
        r = self.ok("POST", f"/trips/{t}/signup", {"member_id": b.id}, self.boss)
        self.assertEqual(r, {"status": "waiting", "position": 1})   # no squeezing in
        self.wait_mail(b.email, "waiting")
        self.ok("POST", f"/trips/{t}/dropout", {"member_id": b.id}, self.boss)
        self.wait_mail(b.email, "dropped_out")
        self.refused("not_allowed", "POST", f"/trips/{t}/dropout", {"member_id": b.id}, a.session)


class Guests(ServerCase):
    def test_guest_takes_a_place(self):
        t, a = self.trip(3), self.member("Ann")
        self.signup(t, a, guest_name="Gus")
        self.assertEqual(self.view(t, a.session)["places_taken"], 2)

    def test_member_and_guest_wait_together(self):
        t, a = self.trip(1), self.member("Ann")
        self.assertEqual(self.signup(t, a, guest_name="Gus"), {"status": "waiting", "position": 1})
        self.assertEqual(self.view(t, a.session)["places_taken"], 0)

    def test_one_free_place_skips_a_pair_who_stay_first(self):
        t = self.trip(2)
        a, b, c, d = (self.member(n) for n in ("Ann", "Bob", "Cat", "Dan"))
        self.signup(t, a)
        self.signup(t, b)
        self.signup(t, c, guest_name="Gus")
        self.signup(t, d)
        self.dropout(t, a)
        self.assertEqual(self.view(t, d.session)["me"], {"status": "going"})
        self.assertEqual(self.view(t, c.session)["me"]["position"], 1)

    def test_adding_a_guest_to_a_full_trip_is_refused_and_keeps_the_place(self):
        t, a = self.trip(1), self.member("Ann")
        self.signup(t, a)
        self.refused("no_room_for_guest", "POST", f"/trips/{t}/signup", {"guest_name": "Gus"}, a.session)
        self.assertEqual(self.view(t, a.session)["me"], {"status": "going"})

    def test_second_guest_is_refused(self):
        t, a = self.trip(5), self.member("Ann")
        self.signup(t, a, guest_name="Gus")
        self.refused("guest_limit", "POST", f"/trips/{t}/signup", {"guest_name": "Hal"}, a.session)

    def test_removing_only_the_guest_keeps_the_member_and_passes_the_place_on(self):
        t, a, b = self.trip(2), self.member("Ann"), self.member("Bob")
        self.signup(t, a, guest_name="Gus")
        self.signup(t, b)
        self.assertEqual(self.dropout(t, a, guest_only=True), {"status": "going"})
        self.assertEqual(self.view(t, b.session)["me"], {"status": "going"})
        self.wait_mail(a.email, "guest_removed")

    def test_waiting_member_adds_a_guest_without_losing_their_spot(self):
        t, a, b, c = self.trip(), self.member("Ann"), self.member("Bob"), self.member("Cat")
        for p in (a, b, c):
            self.signup(t, p)
        self.assertEqual(self.signup(t, b, guest_name="Gus"), {"status": "waiting", "position": 1})
        self.wait_mail(b.email, "guest_added")


class NoGuests(ServerCase):
    config = {"guest_limit": 0}

    def test_club_can_turn_guests_off(self):
        t, a = self.trip(5), self.member("Ann")
        self.refused("guest_limit", "POST", f"/trips/{t}/signup", {"guest_name": "Gus"}, a.session)


class LateWindow(ServerCase):
    def setup_full(self, places=1, waiting=("Bob", "Cat"), going=("Ann",)):
        self.t = self.trip(places)
        people = [self.member(n) for n in going + waiting]
        for p in people:
            self.signup(self.t, p)
        return people

    def test_freed_place_is_offered_to_everyone_waiting(self):
        a, b, c = self.setup_full()
        self.clock(LATE)
        self.dropout(self.t, a)
        for p in (b, c):
            self.wait_mail(p.email, "place_offered")
            self.assertEqual(self.view(self.t, p.session)["me"]["status"], "offered")
        self.assertEqual(self.view(self.t, b.session)["places_taken"], 0)

    def test_first_to_accept_gets_it_and_the_rest_are_told_it_has_gone(self):
        a, b, c = self.setup_full()
        self.clock(LATE)
        self.dropout(self.t, a)
        self.assertEqual(self.ok("POST", f"/trips/{self.t}/accept", {}, c.session), {"status": "going"})
        self.wait_mail(b.email, "place_taken")
        self.assertEqual(self.mail(c.email, "place_taken"), [])
        self.refused("place_gone", "POST", f"/trips/{self.t}/accept", {}, b.session)
        self.assertEqual(self.view(self.t, b.session)["me"], {"status": "waiting", "position": 1})

    def test_newcomer_joins_the_queue_and_may_accept(self):
        a, b = self.setup_full(waiting=("Bob",))
        self.clock(LATE)
        self.dropout(self.t, a)
        d = self.member("Dan")
        self.assertEqual(self.signup(self.t, d), {"status": "waiting", "position": 2, "place_free": True})
        self.ok("POST", f"/trips/{self.t}/accept", {}, d.session)

    def test_waiting_pair_can_accept_only_with_two_places(self):
        a, b = self.setup_full(places=2, waiting=(), going=("Ann", "Bob"))
        c = self.member("Cat")
        self.signup(self.t, c, guest_name="Gus")
        self.clock(LATE)
        self.dropout(self.t, a)
        self.wait_mail(c.email, "place_offered")          # everyone waiting is emailed
        self.refused("place_gone", "POST", f"/trips/{self.t}/accept", {}, c.session)
        self.dropout(self.t, b)
        self.ok("POST", f"/trips/{self.t}/accept", {}, c.session)
        self.assertEqual(self.view(self.t, c.session)["places_taken"], 2)

    def test_added_places_are_offered_not_given(self):
        a, b, c = self.setup_full()
        self.clock(LATE)
        self.ok("PATCH", f"/trips/{self.t}", {"places": 3}, self.boss)
        self.wait_mail(b.email, "place_offered")
        self.assertEqual(self.view(self.t, b.session)["me"]["status"], "offered")

    def test_contacts_hear_of_a_place_still_empty_six_hours_before(self):
        a, b = self.setup_full(waiting=("Bob",))
        self.clock(LATE)
        self.dropout(self.t, a)
        self.wait_mail(BOSS, "contact_news", 2)   # the drop-out and the offer
        self.assertEqual(self.mail(BOSS, "empty_place"), [])
        self.clock("2027-05-15T03:00:00Z")
        self.wait_mail(BOSS, "empty_place")
        self.pause()
        self.wait_mail(BOSS, "empty_place")       # once only


class TripRules(ServerCase):
    def test_bad_trips_are_refused(self):
        for body in ({"title": "", "starts_at": TRIP_AT, "places": 5},
                     {"title": "A", "starts_at": "2027-04-01T09:00:00Z", "places": 5},
                     {"title": "A", "starts_at": TRIP_AT, "places": 0}):
            self.refused("bad_request", "POST", "/trips", body, self.boss)

    def test_fewer_places_keeps_everyone(self):
        t, a, b, c = self.trip(2), self.member("Ann"), self.member("Bob"), self.member("Cat")
        self.signup(t, a)
        self.signup(t, b)
        self.ok("PATCH", f"/trips/{t}", {"places": 1}, self.boss)
        self.assertEqual(self.view(t, self.boss)["places_taken"], 2)
        self.assertEqual(self.signup(t, c)["status"], "waiting")

    def test_added_places_move_people_up_in_order(self):
        t, a, b, c = self.trip(), self.member("Ann"), self.member("Bob"), self.member("Cat")
        for p in (a, b, c):
            self.signup(t, p)
        self.ok("PATCH", f"/trips/{t}", {"places": 2}, self.boss)
        self.assertEqual([p["member_id"] for p in self.view(t, self.boss)["going"]], [a.id, b.id])

    def test_new_time_keeps_places_and_emails_old_and_new_times(self):
        t, a, b = self.trip(), self.member("Ann"), self.member("Bob")
        self.signup(t, a)
        self.signup(t, b)
        self.ok("PATCH", f"/trips/{t}", {"starts_at": "2027-05-22T13:30:00Z"}, self.boss)
        for p in (a, b):
            body = self.wait_mail(p.email, "time_changed")[0]["body"]
            self.assertIn("10:00", body)
            self.assertIn("14:30", body)
        self.assertEqual(self.view(t, b.session)["me"], {"status": "waiting", "position": 1})

    def test_new_title_sends_nothing(self):
        t, a = self.trip(), self.member("Ann")
        self.signup(t, a)
        self.pause()
        before = len(self.mail())
        self.ok("PATCH", f"/trips/{t}", {"title": "Moor walk", "meeting_point": "Car park"}, self.boss)
        self.pause()
        self.assertEqual(len(self.mail()), before)

    def test_cancelled_trip_stays_listed_and_everyone_hears_why(self):
        t, a, b = self.trip(), self.member("Ann"), self.member("Bob")
        self.signup(t, a)
        self.signup(t, b)
        self.ok("POST", f"/trips/{t}/cancel", {"reason": "Flooding"}, self.boss)
        for p in (a, b):
            self.assertIn("Flooding", self.wait_mail(p.email, "cancelled")[0]["body"])
        trip = self.ok("GET", "/trips", session=a.session)["trips"][0]
        self.assertEqual((trip["cancelled"], trip["cancel_reason"]), (True, "Flooding"))
        self.refused("trip_cancelled", "POST", f"/trips/{t}/signup", {}, a.session)
        self.refused("trip_cancelled", "PATCH", f"/trips/{t}", {"title": "X"}, self.boss)

    def test_started_trip_cannot_be_edited_or_cancelled(self):
        t = self.trip()
        self.clock(TRIP_AT)
        self.refused("trip_started", "PATCH", f"/trips/{t}", {"title": "X"}, self.boss)
        self.refused("trip_started", "POST", f"/trips/{t}/cancel", {}, self.boss)

    def test_list_is_soonest_first_and_past_only_on_request(self):
        later = self.trip(starts_at="2027-06-01T09:00:00Z")
        soon = self.trip(starts_at="2027-05-02T09:00:00Z")
        ids = lambda q: [x["id"] for x in self.ok("GET", "/trips" + q, session=self.boss)["trips"]]
        self.assertEqual(ids(""), [soon, later])
        self.clock("2027-05-03T00:00:00Z")
        self.assertEqual(ids(""), [later])
        self.assertEqual(ids("?past=true"), [soon, later])
