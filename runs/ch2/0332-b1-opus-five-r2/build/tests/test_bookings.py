"""Tests for ticket 4: the booking engine (sign-up, drop-out, accept, guests)."""

import threading

from tests.helpers import ORGANISER, call
from tests.test_trips import FUTURE, TripBase

# FUTURE is 2027-05-01T08:00:00Z; the late window (24 hours) opens at:
LATE = "2027-04-30T09:00:00Z"


class BookingBase(TripBase):
    def signup(self, trip_id, who, **body):
        return call(self.app, "POST", f"/trips/{trip_id}/signup", body, headers=who)

    def dropout(self, trip_id, who, **body):
        return call(self.app, "POST", f"/trips/{trip_id}/dropout", body, headers=who)

    def accept(self, trip_id, who, **body):
        return call(self.app, "POST", f"/trips/{trip_id}/accept", body, headers=who)

    def remove_guest(self, trip_id, who, **body):
        return call(self.app, "DELETE", f"/trips/{trip_id}/guest", body, headers=who)

    def people(self, n):
        """n members as (id, headers), named Walker A, Walker B, ..."""
        letters = "ABCDEFGHIJ"
        return [self.member(f"w{i}@example.org", name=f"Walker {letters[i]}") for i in range(n)]

    def going_ids(self, trip_id):
        return [p["member_id"] for p in self.get(trip_id)[1]["going"]]

    def waiting_ids(self, trip_id):
        return [p["member_id"] for p in self.get(trip_id)[1]["waiting"]]

    def mail_to(self, address, kind=None):
        return [m for m in self.outbox() if m["to"] == address and (kind is None or m["kind"] == kind)]


class SignupTests(BookingBase):
    def test_going_then_waiting_in_order(self):
        trip_id = self.new_trip(places=2)
        (a, ha), (b, hb), (c, hc), (d, hd) = self.people(4)
        self.assertEqual(self.signup(trip_id, ha), (200, {"status": "going"}))
        self.assertEqual(self.signup(trip_id, hb), (200, {"status": "going"}))
        self.assertEqual(self.signup(trip_id, hc), (200, {"status": "waiting", "position": 1}))
        self.assertEqual(self.signup(trip_id, hd), (200, {"status": "waiting", "position": 2}))
        trip = self.get(trip_id)[1]
        self.assertEqual((trip["places_taken"], trip["waiting_count"]), (2, 2))
        self.assertEqual([p["member_id"] for p in trip["going"]], [a, b])
        self.assertEqual(trip["waiting"][0], {"member_id": c, "name": "Walker C", "phone": "", "guest_name": None})
        self.assertEqual(self.mail_to("w0@example.org", "signup")[0]["reply_to"], [ORGANISER])
        [waiting_mail] = self.mail_to("w3@example.org", "waiting")
        self.assertIn("position 2", waiting_mail["body"])

    def test_repeat_signup_just_shows_status(self):
        trip_id = self.new_trip(places=1)
        (_, ha), (_, hb) = self.people(2)
        self.signup(trip_id, ha)
        self.signup(trip_id, hb)
        mail_before = len(self.outbox())
        self.assertEqual(self.signup(trip_id, ha), (200, {"status": "going"}))
        self.assertEqual(self.signup(trip_id, hb), (200, {"status": "waiting", "position": 1}))
        self.assertEqual(len(self.outbox()), mail_before)
        self.assertEqual(self.get(trip_id)[1]["places_taken"], 1)

    def test_member_view_and_me(self):
        trip_id = self.new_trip(places=2)
        (_, ha), (_, hb), (_, hc) = self.people(3)
        self.signup(trip_id, ha, guest_name="Sam")
        self.signup(trip_id, hb)
        trip = self.get(trip_id, ha)[1]
        self.assertEqual(trip["going"], [{"name": "Walker A. + guest"}])
        self.assertEqual(trip["me"], {"status": "going"})
        self.assertNotIn("waiting", trip)
        self.assertNotIn("waiting_count", trip)
        outsider = self.get(trip_id, hb)[1]
        self.assertEqual(outsider["me"], {"status": "waiting", "position": 1})
        self.assertNotIn("going", outsider)
        self.assertEqual(outsider["places_taken"], 2)
        listed = call(self.app, "GET", "/trips", headers=hc)[1]["trips"][0]
        self.assertEqual(listed["me"], {"status": "none"})
        organiser = self.get(trip_id)[1]
        self.assertEqual(organiser["going"][0]["guest_name"], "Sam")

    def test_refused_on_started_and_cancelled_trips(self):
        trip_id = self.new_trip()
        (_, ha), = self.people(1)
        self.signup(trip_id, ha)
        self.set_now("2027-05-01T08:00:00Z")
        for action in (self.signup, self.dropout, self.accept, self.remove_guest):
            status, body = action(trip_id, ha)
            self.assertEqual((status, body["error"]), (409, "trip_started"))
        self.assertEqual(call(self.app, "GET", "/trips?past=true", headers=ha)[1]["trips"][0]["me"], {"status": "going"})
        self.set_now("2027-03-01T10:00:00Z")
        other = self.new_trip()
        call(self.app, "POST", f"/trips/{other}/cancel", headers=self.boss)
        status, body = self.signup(other, ha)
        self.assertEqual((status, body["error"]), (409, "trip_cancelled"))

    def test_unknown_trip_and_bad_input(self):
        (_, ha), = self.people(1)
        self.assertEqual(self.signup(999, ha)[0], 404)
        trip_id = self.new_trip()
        for bad in ({"guest_name": 5}, {"guest_name": ""}, {"member_id": "x"}):
            status, body = self.signup(trip_id, ha, **bad)
            self.assertEqual((status, body["error"]), (400, "invalid_input"), bad)
        self.assertEqual(self.signup(trip_id, {})[0], 401)

    def test_signups_are_logged(self):
        trip_id = self.new_trip()
        (_, ha), = self.people(1)
        self.signup(trip_id, ha)
        self.dropout(trip_id, ha)
        log = call(self.app, "GET", "/log", headers=self.boss)[1]["log"]
        self.assertEqual(
            [(e["action"], e["by"], e["member"], e["trip_id"]) for e in log[-2:]],
            [("signup", "w0@example.org", "w0@example.org", trip_id),
             ("dropout", "w0@example.org", "w0@example.org", trip_id)],
        )


class OnBehalfTests(BookingBase):
    def test_organiser_books_and_drops_out_for_a_member(self):
        trip_id = self.new_trip(places=1)
        (a, ha), = self.people(1)
        self.assertEqual(self.signup(trip_id, self.boss, member_id=a), (200, {"status": "going"}))
        self.assertEqual(len(self.mail_to("w0@example.org", "signup")), 1)
        self.assertEqual(self.get(trip_id)[1]["me"], {"status": "none"})
        self.assertEqual(self.dropout(trip_id, self.boss, member_id=a), (200, {"status": "none"}))
        self.assertEqual(len(self.mail_to("w0@example.org", "dropout")), 1)
        log = call(self.app, "GET", "/log", headers=self.boss)[1]["log"]
        self.assertEqual(
            [(e["action"], e["by"], e["member"]) for e in log[-2:]],
            [("signup", ORGANISER, "w0@example.org"), ("dropout", ORGANISER, "w0@example.org")],
        )

    def test_members_cannot_act_for_others(self):
        trip_id = self.new_trip()
        (a, ha), (b, hb) = self.people(2)
        status, body = self.signup(trip_id, ha, member_id=b)
        self.assertEqual((status, body["error"]), (403, "not_allowed"))
        self.assertEqual(self.signup(trip_id, ha, member_id=a), (200, {"status": "going"}))

    def test_unknown_or_switched_off_member(self):
        trip_id = self.new_trip()
        (a, _), = self.people(1)
        call(self.app, "DELETE", f"/members/{a}", headers=self.boss)
        self.assertEqual(self.signup(trip_id, self.boss, member_id=a)[0], 404)
        self.assertEqual(self.signup(trip_id, self.boss, member_id=999)[0], 404)

    def test_organiser_cannot_go_over_the_limit(self):
        trip_id = self.new_trip(places=1)
        (a, _), (b, _) = self.people(2)
        self.signup(trip_id, self.boss, member_id=a)
        self.assertEqual(self.signup(trip_id, self.boss, member_id=b), (200, {"status": "waiting", "position": 1}))
        self.patch(trip_id, {"places": 2})
        self.assertEqual(self.going_ids(trip_id), [a, b])
        self.assertEqual(len(self.mail_to("w1@example.org", "promoted")), 1)


class DropoutAndPromotionTests(BookingBase):
    def test_dropout_promotes_first_waiting(self):
        trip_id = self.new_trip(places=1)
        (a, ha), (b, hb), (c, hc) = self.people(3)
        for h in (ha, hb, hc):
            self.signup(trip_id, h)
        self.assertEqual(self.dropout(trip_id, ha), (200, {"status": "none"}))
        self.assertEqual(self.going_ids(trip_id), [b])
        self.assertEqual(self.waiting_ids(trip_id), [c])
        [promoted] = self.mail_to("w1@example.org", "promoted")
        self.assertIn("drop out", promoted["body"])
        self.assertEqual(self.get(trip_id, hc)[1]["me"], {"status": "waiting", "position": 1})
        # Outside the late window the trip's contacts are not told.
        self.assertEqual(self.mail_to(ORGANISER, "contact_notice"), [])

    def test_dropout_when_not_on_trip_is_fine(self):
        trip_id = self.new_trip()
        (_, ha), = self.people(1)
        self.assertEqual(self.dropout(trip_id, ha), (200, {"status": "none"}))
        self.signup(trip_id, ha)
        self.dropout(trip_id, ha)
        self.assertEqual(self.dropout(trip_id, ha), (200, {"status": "none"}))
        self.assertEqual(len(self.mail_to("w0@example.org", "dropout")), 1)

    def test_waiting_dropout_moves_queue_up(self):
        trip_id = self.new_trip(places=1)
        (_, ha), (_, hb), (_, hc) = self.people(3)
        for h in (ha, hb, hc):
            self.signup(trip_id, h)
        self.dropout(trip_id, hb)
        self.assertEqual(self.get(trip_id, hc)[1]["me"], {"status": "waiting", "position": 1})

    def test_guest_passed_over_until_two_places_free(self):
        trip_id = self.new_trip(places=2)
        (a, ha), (b, hb), (c, hc), (d, hd) = self.people(4)
        self.signup(trip_id, ha)
        self.signup(trip_id, hb)
        self.assertEqual(self.signup(trip_id, hc, guest_name="Sam"), (200, {"status": "waiting", "position": 1}))
        self.signup(trip_id, hd)
        self.dropout(trip_id, ha)  # one place: C needs two, so D gets it
        self.assertEqual(self.going_ids(trip_id), [b, d])
        self.assertEqual(self.waiting_ids(trip_id), [c])
        self.dropout(trip_id, hb)  # still only one free
        self.assertEqual(self.going_ids(trip_id), [d])
        self.assertEqual(self.waiting_ids(trip_id), [c])
        self.dropout(trip_id, hd)  # two free: C and guest go
        self.assertEqual(self.going_ids(trip_id), [c])
        self.assertEqual(self.get(trip_id)[1]["places_taken"], 2)

    def test_guest_waiting_keeps_first_spot(self):
        trip_id = self.new_trip(places=1)
        (_, ha), (_, hb), (_, hc) = self.people(3)
        self.signup(trip_id, ha)
        self.signup(trip_id, hb, guest_name="Sam")
        self.signup(trip_id, hc)
        self.dropout(trip_id, ha)
        self.assertEqual(self.get(trip_id, hb)[1]["me"], {"status": "waiting", "position": 1})

    def test_member_and_guest_wait_together(self):
        trip_id = self.new_trip(places=2)
        (a, ha), (b, hb) = self.people(2)
        self.signup(trip_id, ha)
        self.assertEqual(self.signup(trip_id, hb, guest_name="Sam"), (200, {"status": "waiting", "position": 1}))
        self.assertEqual(self.get(trip_id)[1]["places_taken"], 1)

    def test_raising_places_promotes_in_order(self):
        trip_id = self.new_trip(places=1)
        (a, ha), (b, hb), (c, hc), (d, hd) = self.people(4)
        for h in (ha, hb, hc, hd):
            self.signup(trip_id, h)
        self.patch(trip_id, {"places": 3})
        self.assertEqual(self.going_ids(trip_id), [a, b, c])
        self.assertEqual(self.waiting_ids(trip_id), [d])

    def test_lowering_places_keeps_everyone_and_takes_no_more(self):
        trip_id = self.new_trip(places=3)
        (_, ha), (_, hb), (_, hc) = self.people(3)
        self.signup(trip_id, ha)
        self.signup(trip_id, hb)
        self.patch(trip_id, {"places": 1})
        self.assertEqual(self.signup(trip_id, hc), (200, {"status": "waiting", "position": 1}))
        self.dropout(trip_id, ha)  # still full (1 of 1)
        self.assertEqual(self.get(trip_id, hc)[1]["me"], {"status": "waiting", "position": 1})

    def test_switch_off_frees_places(self):
        trip_id = self.new_trip(places=1)
        (a, ha), (b, hb) = self.people(2)
        self.signup(trip_id, ha)
        self.signup(trip_id, hb)
        call(self.app, "DELETE", f"/members/{a}", headers=self.boss)
        self.assertEqual(self.going_ids(trip_id), [b])
        self.assertEqual(self.mail_to("w0@example.org", "dropout"), [])
        self.assertEqual(len(self.mail_to("w1@example.org", "promoted")), 1)

    def test_switch_off_leaves_started_trips_alone(self):
        trip_id = self.new_trip(places=1)
        (a, ha), = self.people(1)
        self.signup(trip_id, ha)
        self.set_now("2027-05-01T09:00:00Z")
        call(self.app, "DELETE", f"/members/{a}", headers=self.boss)
        self.assertEqual(self.going_ids(trip_id), [a])


class GuestTests(BookingBase):
    def test_add_guest_later_when_place_free(self):
        trip_id = self.new_trip(places=2)
        (a, ha), = self.people(1)
        self.signup(trip_id, ha)
        self.assertEqual(self.signup(trip_id, ha, guest_name="Sam"), (200, {"status": "going"}))
        self.assertEqual(self.get(trip_id)[1]["places_taken"], 2)
        self.assertEqual(len(self.mail_to("w0@example.org", "guest")), 1)
        # Repeating it changes nothing.
        self.assertEqual(self.signup(trip_id, ha, guest_name="Sam"), (200, {"status": "going"}))
        self.assertEqual(len(self.mail_to("w0@example.org", "guest")), 1)

    def test_add_guest_on_full_trip_is_refused(self):
        trip_id = self.new_trip(places=1)
        (a, ha), = self.people(1)
        self.signup(trip_id, ha)
        status, body = self.signup(trip_id, ha, guest_name="Sam")
        self.assertEqual((status, body["error"]), (409, "trip_full"))
        self.assertIsNone(self.get(trip_id)[1]["going"][0]["guest_name"])

    def test_waiting_member_adds_guest_and_keeps_spot(self):
        trip_id = self.new_trip(places=1)
        (_, ha), (_, hb), (_, hc) = self.people(3)
        self.signup(trip_id, ha)
        self.signup(trip_id, hb)
        self.signup(trip_id, hc)
        self.assertEqual(self.signup(trip_id, hb, guest_name="Sam"), (200, {"status": "waiting", "position": 1}))

    def test_guest_limit_zero(self):
        self.write_config({"guest_limit": 0})
        self.app = self.make_app()
        self.boss = self.log_in(self.app, ORGANISER)
        trip_id = self.new_trip()
        (_, ha), = self.people(1)
        status, body = self.signup(trip_id, ha, guest_name="Sam")
        self.assertEqual((status, body["error"]), (409, "guest_limit"))
        self.assertEqual(self.get(trip_id)[1]["places_taken"], 0)

    def test_remove_guest_keeps_place_and_passes_it_on(self):
        trip_id = self.new_trip(places=2)
        (a, ha), (b, hb) = self.people(2)
        self.signup(trip_id, ha, guest_name="Sam")
        self.signup(trip_id, hb)
        self.assertEqual(self.remove_guest(trip_id, ha), (200, {"status": "going"}))
        self.assertEqual(self.going_ids(trip_id), [a, b])
        self.assertEqual(self.remove_guest(trip_id, ha), (200, {"status": "going"}))
        self.assertEqual(self.remove_guest(trip_id, self.boss, member_id=b), (200, {"status": "going"}))
        actions = [e["action"] for e in call(self.app, "GET", "/log", headers=self.boss)[1]["log"]]
        self.assertEqual(actions.count("guest_removed"), 1)

    def test_remove_guest_while_waiting_can_promote(self):
        trip_id = self.new_trip(places=2)
        (_, ha), (_, hb) = self.people(2)
        self.signup(trip_id, ha)
        self.signup(trip_id, hb, guest_name="Sam")
        self.assertEqual(self.remove_guest(trip_id, hb), (200, {"status": "going"}))


class LateWindowTests(BookingBase):
    def full_trip_with_queue(self, places=1, waiting=2):
        trip_id = self.new_trip(places=places)
        people = self.people(places + waiting)
        for _, h in people:
            self.signup(trip_id, h)
        return trip_id, people

    def test_freed_place_is_offered_to_all_and_first_to_accept_wins(self):
        trip_id, [(a, ha), (b, hb), (c, hc)] = self.full_trip_with_queue()
        self.set_now(LATE)
        self.dropout(trip_id, ha)
        self.assertEqual(self.going_ids(trip_id), [])
        self.assertEqual(len(self.mail_to("w1@example.org", "offer")), 1)
        self.assertEqual(len(self.mail_to("w2@example.org", "offer")), 1)
        self.assertEqual(self.get(trip_id, hc)[1]["me"]["status"], "offered")
        self.assertEqual(self.accept(trip_id, hc), (200, {"status": "going"}))
        status, body = self.accept(trip_id, hb)
        self.assertEqual((status, body["error"]), (409, "place_gone"))
        self.assertEqual(self.get(trip_id, hb)[1]["me"], {"status": "waiting", "position": 1})
        self.assertEqual(self.accept(trip_id, hc), (200, {"status": "going"}))
        notices = self.mail_to(ORGANISER, "contact_notice")
        self.assertEqual(len(notices), 2)  # A dropped out, C took the place
        self.assertIn("Walker C", notices[1]["body"])
        actions = [e["action"] for e in call(self.app, "GET", "/log", headers=self.boss)[1]["log"]]
        self.assertEqual(actions[-1], "accept")

    def test_newcomer_cannot_jump_the_queue_in_late_window(self):
        trip_id, [(first, _), _] = self.full_trip_with_queue(waiting=1)
        _, ha = self.member("x@example.org", name="X Y")
        _, hb = self.member("y@example.org", name="Y Z")
        self.set_now(LATE)
        self.dropout(trip_id, self.boss, member_id=first)
        self.assertEqual(self.signup(trip_id, ha), (200, {"status": "waiting", "position": 2}))
        self.assertEqual(self.get(trip_id, ha)[1]["me"]["status"], "offered")
        self.assertEqual(self.accept(trip_id, ha), (200, {"status": "going"}))
        self.assertEqual(self.signup(trip_id, hb), (200, {"status": "waiting", "position": 2}))

    def test_free_place_nobody_can_use_goes_to_next_signup(self):
        trip_id = self.new_trip(places=2)
        (_, ha), (_, hb), (_, hc), (_, hd) = self.people(4)
        self.signup(trip_id, ha)
        self.signup(trip_id, hb)
        self.signup(trip_id, hc, guest_name="Sam")
        self.set_now(LATE)
        self.dropout(trip_id, ha)
        self.assertEqual(self.mail_to("w2@example.org", "offer"), [])  # needs two places
        self.assertEqual(self.get(trip_id, hc)[1]["me"], {"status": "waiting", "position": 1})
        self.assertEqual(self.signup(trip_id, hd), (200, {"status": "going"}))

    def test_guest_offered_only_when_two_free(self):
        trip_id = self.new_trip(places=2)
        (_, ha), (_, hb), (_, hc) = self.people(3)
        self.signup(trip_id, ha)
        self.signup(trip_id, hb)
        self.signup(trip_id, hc, guest_name="Sam")
        self.set_now(LATE)
        self.dropout(trip_id, ha)
        self.assertEqual(self.accept(trip_id, hc)[1]["error"], "place_gone")
        self.dropout(trip_id, hb)
        self.assertEqual(len(self.mail_to("w2@example.org", "offer")), 1)
        self.assertEqual(self.accept(trip_id, hc), (200, {"status": "going"}))
        self.assertEqual(self.get(trip_id)[1]["places_taken"], 2)

    def test_raising_places_in_late_window_offers(self):
        trip_id, [(a, _), (b, hb), (c, _)] = self.full_trip_with_queue()
        self.set_now(LATE)
        self.patch(trip_id, {"places": 2})
        self.assertEqual(self.going_ids(trip_id), [a])
        self.assertEqual(len(self.mail_to("w1@example.org", "offer")), 1)
        self.assertEqual(self.accept(trip_id, hb), (200, {"status": "going"}))

    def test_moving_trip_out_of_late_window_promotes_offered(self):
        trip_id, [(_, ha), (b, _), _] = self.full_trip_with_queue()
        self.set_now(LATE)
        self.dropout(trip_id, ha)
        self.patch(trip_id, {"starts_at": "2027-06-01T08:00:00Z"})
        self.assertEqual(self.going_ids(trip_id), [b])

    def test_offer_ends_when_trip_starts(self):
        trip_id, [(_, ha), (_, hb), _] = self.full_trip_with_queue()
        self.set_now(LATE)
        self.dropout(trip_id, ha)
        self.set_now(FUTURE)
        self.assertEqual(self.accept(trip_id, hb)[1]["error"], "trip_started")

    def test_accept_outside_late_window_or_not_waiting(self):
        trip_id, [_, (_, hb), _] = self.full_trip_with_queue()
        self.assertEqual(self.accept(trip_id, hb)[1]["error"], "place_gone")
        (_, hx), = [self.member("x@example.org", name="X Y")]
        self.assertEqual(self.accept(trip_id, hx)[1]["error"], "place_gone")


class RaceTests(BookingBase):
    def test_exactly_one_gets_the_last_place(self):
        trip_id = self.new_trip(places=1)
        racers = self.people(8)
        results = {}

        def go(member_id, headers):
            results[member_id] = self.signup(trip_id, headers)

        threads = [threading.Thread(target=go, args=r) for r in racers]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        statuses = [body["status"] for _, body in results.values()]
        self.assertEqual(statuses.count("going"), 1)
        positions = sorted(body["position"] for _, body in results.values() if body["status"] == "waiting")
        self.assertEqual(positions, list(range(1, 8)))
        trip = self.get(trip_id)[1]
        self.assertEqual(trip["places_taken"], 1)
        for member_id, (_, body) in results.items():
            if body["status"] == "waiting":
                self.assertEqual(trip["waiting"][body["position"] - 1]["member_id"], member_id)
