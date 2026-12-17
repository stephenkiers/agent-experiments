"""Tests for sign-ups, drop-outs, guests, the waiting list and late-window offers.

Run from the repository root:  python3 -m unittest discover -s tests -t .
"""

import threading

from tests.test_members import BOSS
from tests.test_trips import SOON, TripHelpers

IN_LATE_WINDOW = "2027-05-09T12:00:00Z"  # 20 hours before SOON


class BookingHelpers(TripHelpers):
    def signup(self, trip_id, headers, expect=200, **body):
        status, reply = self.call(self.app, "POST", f"/trips/{trip_id}/signup", body, headers=headers)
        self.assertEqual(status, expect, reply)
        return reply

    def do(self, action, trip_id, headers, expect=200, method="POST", **body):
        path = f"/trips/{trip_id}/guest" if action == "guest" else f"/trips/{trip_id}/{action}"
        status, reply = self.call(self.app, method, path, body, headers=headers)
        self.assertEqual(status, expect, reply)
        return reply

    def me(self, trip_id, headers):
        return self.get(f"/trips/{trip_id}", headers)["me"]

    def going_ids(self, trip_id):
        return [p["member_id"] for p in self.get(f"/trips/{trip_id}")["going"]]

    def waiting_ids(self, trip_id):
        return [p["member_id"] for p in self.get(f"/trips/{trip_id}")["waiting"]]

    def mails(self, kind=None, to=None):
        return [m for m in self.trip_mails()
                if (kind is None or m["kind"] == kind) and (to is None or m["to"] == to)]

    def people(self, count, prefix="m"):
        return [self.member(f"{prefix}{n}@example.com", f"Person{n} Smith") for n in range(count)]


class SignUpTests(BookingHelpers):
    def test_sign_up_repeat_and_full_trip(self):
        trip_id = self.create(places=1)
        (a_id, a), (b_id, b), (c_id, c) = self.people(3)
        self.assertEqual(self.signup(trip_id, a), {"status": "going"})
        self.assertEqual(self.signup(trip_id, a), {"status": "going"})  # repeat: no change
        self.assertEqual(self.signup(trip_id, b), {"status": "waiting", "position": 1})
        self.assertEqual(self.signup(trip_id, c), {"status": "waiting", "position": 2})
        self.assertEqual(self.signup(trip_id, b), {"status": "waiting", "position": 1})

        self.assertEqual([m["kind"] for m in self.mails(to="m0@example.com")], ["signup"])
        waiting_mail = self.mails(kind="waiting", to="m2@example.com")[0]
        self.assertIn("position 2", waiting_mail["body"])
        self.assertEqual(waiting_mail["reply_to"], [BOSS])
        self.assertEqual(self.log_actions(trip_id)[1:], [("signup", "m0@example.com"),
                                                         ("signup", "m1@example.com"),
                                                         ("signup", "m2@example.com")])
        self.assertEqual(self.me(trip_id, c), {"status": "waiting", "position": 2})

    def test_drop_out_promotes_first_waiting_and_repeats_are_harmless(self):
        trip_id = self.create(places=1)
        (a_id, a), (b_id, b), (c_id, c) = self.people(3)
        for headers in (a, b, c):
            self.signup(trip_id, headers)
        self.assertEqual(self.do("dropout", trip_id, a), {"status": "none"})
        self.assertEqual(self.do("dropout", trip_id, a), {"status": "none"})
        self.assertEqual(self.going_ids(trip_id), [b_id])
        self.assertEqual(self.waiting_ids(trip_id), [c_id])
        self.assertEqual(self.me(trip_id, c), {"status": "waiting", "position": 1})
        self.assertEqual(len(self.mails(kind="promoted", to="m1@example.com")), 1)
        self.assertEqual(len(self.mails(kind="dropout", to="m0@example.com")), 1)
        # Dropping out of a trip you were never on is not an error either.
        _, d = self.member("d@example.com")
        self.assertEqual(self.do("dropout", trip_id, d), {"status": "none"})
        self.assertEqual(self.mails(to="d@example.com"), [])
        self.assertEqual([a for a, _ in self.log_actions(trip_id)].count("dropout"), 1)

    def test_waiting_member_can_drop_out(self):
        trip_id = self.create(places=1)
        (_, a), (b_id, b), (c_id, c) = self.people(3)
        for headers in (a, b, c):
            self.signup(trip_id, headers)
        self.assertEqual(self.do("dropout", trip_id, b), {"status": "none"})
        self.assertEqual(self.me(trip_id, c), {"status": "waiting", "position": 1})

    def test_started_and_cancelled_trips_refuse_booking_changes(self):
        started = self.create(places=1)
        cancelled = self.create(places=1)
        (a_id, a), = self.people(1)
        self.signup(started, a)
        self.call(self.app, "POST", f"/trips/{cancelled}/cancel", headers=self.boss)
        self.set_now(SOON)
        for trip_id, code in ((started, "trip_started"), (cancelled, "trip_cancelled")):
            for action, method in (("signup", "POST"), ("dropout", "POST"),
                                   ("accept", "POST"), ("guest", "DELETE")):
                reply = self.do(action, trip_id, a, expect=409, method=method)
                self.assertEqual(reply["error"], code)
                self.assertIn("message", reply)
        self.assertEqual(self.going_ids(started), [a_id])  # still shown as going

    def test_unknown_trip_and_bad_input(self):
        (_, a), = self.people(1)
        self.assertEqual(self.do("signup", 99, a, expect=404)["error"], "not_found")
        trip_id = self.create()
        for body in ({"guest_name": ""}, {"guest_name": 3}, {"colour": "red"},
                     {"member_id": "2"}):
            status, reply = self.call(self.app, "POST", f"/trips/{trip_id}/signup", body, headers=a)
            self.assertEqual((status, reply["error"]), (400, "invalid_input"), body)


class OnBehalfTests(BookingHelpers):
    def test_organiser_signs_up_and_drops_out_a_member(self):
        trip_id = self.create(places=1)
        (a_id, _), (b_id, _) = self.people(2)
        self.assertEqual(self.signup(trip_id, self.boss, member_id=a_id), {"status": "going"})
        # Not even an organiser can put someone over the limit.
        self.assertEqual(self.signup(trip_id, self.boss, member_id=b_id),
                         {"status": "waiting", "position": 1})
        self.assertEqual(self.do("dropout", trip_id, self.boss, member_id=a_id), {"status": "none"})
        self.assertEqual(self.going_ids(trip_id), [b_id])
        self.assertEqual(len(self.mails(kind="signup", to="m0@example.com")), 1)
        self.assertEqual(len(self.mails(kind="dropout", to="m0@example.com")), 1)
        log = self.get(f"/log?trip_id={trip_id}")["log"]
        self.assertEqual([(e["action"], e["by"], e["member"]) for e in log[1:]],
                         [("signup", BOSS, "m0@example.com"),
                          ("signup", BOSS, "m1@example.com"),
                          ("dropout", BOSS, "m0@example.com")])

    def test_members_cannot_act_for_others(self):
        trip_id = self.create()
        (a_id, a), (b_id, b) = self.people(2)
        self.assertEqual(self.signup(trip_id, a, member_id=a_id), {"status": "going"})
        for action in ("signup", "dropout", "accept"):
            self.assertEqual(self.do(action, trip_id, b, expect=403, member_id=a_id)["error"],
                             "not_allowed")
        self.assertEqual(self.do("guest", trip_id, b, expect=403, method="DELETE",
                                 member_id=a_id)["error"], "not_allowed")
        self.assertEqual(self.do("signup", trip_id, self.boss, expect=404, member_id=99)["error"],
                         "not_found")

    def test_switched_off_member_cannot_be_signed_up(self):
        trip_id = self.create()
        (a_id, _), = self.people(1)
        self.call(self.app, "DELETE", f"/members/{a_id}", headers=self.boss)
        self.assertEqual(self.signup(trip_id, self.boss, expect=400, member_id=a_id)["error"],
                         "invalid_input")


class GuestTests(BookingHelpers):
    def test_guest_takes_a_place_and_both_wait_together(self):
        trip_id = self.create(places=2)
        (a_id, a), (b_id, b) = self.people(2)
        self.signup(trip_id, a)
        self.assertEqual(self.signup(trip_id, b, guest_name="Ann"),
                         {"status": "waiting", "position": 1})
        trip = self.get(f"/trips/{trip_id}")
        self.assertEqual((trip["places_taken"], trip["waiting_count"]), (1, 2))
        self.assertEqual(trip["waiting"][0]["guest_name"], "Ann")
        self.assertEqual(self.log_actions(trip_id)[-2:], [("signup", "m1@example.com"),
                                                          ("guest_added", "m1@example.com")])

    def test_guest_limit(self):
        trip_id = self.create()
        (_, a), = self.people(1)
        self.assertEqual(self.signup(trip_id, a, guest_name="Ann"), {"status": "going"})
        self.assertEqual(self.signup(trip_id, a, guest_name="ann "), {"status": "going"})
        reply = self.signup(trip_id, a, expect=409, guest_name="Bob")
        self.assertEqual(reply["error"], "guest_limit")
        self.assertEqual(self.get(f"/trips/{trip_id}")["going"][0]["guest_name"], "Ann")

    def test_no_guests_when_the_club_allows_none(self):
        self.app = self.make_app(config={"guest_limit": 0})
        self.boss = self.log_in(self.app, BOSS)
        trip_id = self.create()
        (_, a), = self.people(1)
        self.assertEqual(self.signup(trip_id, a, expect=409, guest_name="Ann")["error"],
                         "guest_limit")
        self.assertEqual(self.me(trip_id, a), {"status": "none"})

    def test_adding_a_guest_later(self):
        trip_id = self.create(places=2)
        (a_id, a), (b_id, b), (c_id, c) = self.people(3)
        self.signup(trip_id, a)
        self.assertEqual(self.signup(trip_id, a, guest_name="Ann"), {"status": "going"})
        self.assertEqual(self.get(f"/trips/{trip_id}")["places_taken"], 2)
        self.assertEqual(len(self.mails(kind="guest", to="m0@example.com")), 1)
        # Full now: B waits, and cannot add a guest to a place that does not exist...
        self.signup(trip_id, b)
        self.signup(trip_id, c)
        # ...but a waiting member can add one and keep their spot.
        self.assertEqual(self.signup(trip_id, b, guest_name="Bea"),
                         {"status": "waiting", "position": 1})

    def test_adding_a_guest_to_a_full_trip_is_refused(self):
        trip_id = self.create(places=1)
        (a_id, a), = self.people(1)
        self.signup(trip_id, a)
        reply = self.signup(trip_id, a, expect=409, guest_name="Ann")
        self.assertEqual(reply["error"], "trip_full")
        self.assertEqual(self.get(f"/trips/{trip_id}")["going"][0]["guest_name"], None)

    def test_member_with_guest_is_passed_over_but_keeps_first_spot(self):
        trip_id = self.create(places=3)
        (a_id, a), (b_id, b), (c_id, c), (p_id, p), (s_id, s), (t_id, t) = self.people(6)
        for headers in (a, b, c):
            self.signup(trip_id, headers)
        self.signup(trip_id, p, guest_name="Pat")
        self.signup(trip_id, s)
        self.signup(trip_id, t)
        self.do("dropout", trip_id, a)  # one place: S gets it, P keeps first spot
        self.assertEqual(self.going_ids(trip_id), [b_id, c_id, s_id])
        self.assertEqual(self.waiting_ids(trip_id), [p_id, t_id])
        self.do("dropout", trip_id, s)  # one place again: T gets it
        self.assertEqual(self.waiting_ids(trip_id), [p_id])
        self.do("dropout", trip_id, b)  # one place: nobody fits, it stays free
        self.assertEqual(self.get(f"/trips/{trip_id}")["places_taken"], 2)
        self.do("dropout", trip_id, c)  # two places: P and guest go
        self.assertEqual(self.going_ids(trip_id), [t_id, p_id])
        self.assertEqual(self.get(f"/trips/{trip_id}")["places_taken"], 3)

    def test_newcomer_takes_a_place_nobody_waiting_can_use(self):
        trip_id = self.create(places=2)
        (a_id, a), (b_id, b), (p_id, p), (n_id, n) = self.people(4)
        self.signup(trip_id, a)
        self.signup(trip_id, b)
        self.signup(trip_id, p, guest_name="Pat")
        self.do("dropout", trip_id, a)
        self.assertEqual(self.signup(trip_id, n), {"status": "going"})
        self.assertEqual(self.waiting_ids(trip_id), [p_id])

    def test_removing_a_guest(self):
        trip_id = self.create(places=2)
        (a_id, a), (b_id, b), (c_id, c) = self.people(3)
        self.signup(trip_id, a, guest_name="Ann")
        self.signup(trip_id, b, guest_name="Bea")
        self.signup(trip_id, c)
        self.assertEqual(self.do("guest", trip_id, a, method="DELETE"), {"status": "going"})
        self.assertEqual(self.do("guest", trip_id, a, method="DELETE"), {"status": "going"})
        # The freed place passes over B (needs two) to C.
        self.assertEqual(self.going_ids(trip_id), [a_id, c_id])
        # B removes their guest while waiting, keeping their spot.
        self.assertEqual(self.do("guest", trip_id, b, method="DELETE"),
                         {"status": "waiting", "position": 1})
        self.assertEqual(self.do("guest", trip_id, self.boss, method="DELETE", member_id=c_id),
                         {"status": "going"})
        (_, d), = self.people(1, prefix="d")
        self.assertEqual(self.do("guest", trip_id, d, method="DELETE"), {"status": "none"})
        actions = [a for a, _ in self.log_actions(trip_id)]
        self.assertEqual(actions.count("guest_removed"), 2)

    def test_removing_a_waiting_guest_can_bring_a_place(self):
        trip_id = self.create(places=2)
        (a_id, a), (b_id, b), (p_id, p) = self.people(3)
        self.signup(trip_id, a)
        self.signup(trip_id, b)
        self.signup(trip_id, p, guest_name="Pat")
        self.do("dropout", trip_id, a)  # one place free, P needs two
        self.assertEqual(self.do("guest", trip_id, p, method="DELETE"), {"status": "going"})


class PlacesChangeTests(BookingHelpers):
    def test_raising_places_moves_waiting_people_up(self):
        trip_id = self.create(places=1)
        (a_id, a), (b_id, b), (c_id, c) = self.people(3)
        for headers in (a, b, c):
            self.signup(trip_id, headers)
        self.call(self.app, "PATCH", f"/trips/{trip_id}", {"places": 2}, headers=self.boss)
        self.assertEqual(self.going_ids(trip_id), [a_id, b_id])
        self.assertEqual(len(self.mails(kind="promoted")), 1)

    def test_over_full_trip_takes_no_more(self):
        trip_id = self.create(places=2)
        (a_id, a), (b_id, b), (c_id, c) = self.people(3)
        self.signup(trip_id, a)
        self.signup(trip_id, b)
        self.call(self.app, "PATCH", f"/trips/{trip_id}", {"places": 1}, headers=self.boss)
        self.do("dropout", trip_id, a)
        self.assertEqual(self.signup(trip_id, c), {"status": "waiting", "position": 1})

    def test_switch_off_frees_places_without_mail(self):
        trip_id = self.create(places=1)
        (a_id, a), (b_id, b) = self.people(2)
        self.signup(trip_id, a)
        self.signup(trip_id, b)
        self.call(self.app, "DELETE", f"/members/{a_id}", headers=self.boss)
        self.assertEqual(self.going_ids(trip_id), [b_id])
        self.assertEqual([m["kind"] for m in self.mails(to="m0@example.com")], ["signup"])

    def test_switch_off_keeps_history_of_started_trips(self):
        trip_id = self.create(places=1, starts_at="2027-05-02T08:00:00Z")
        (a_id, a), = self.people(1)
        self.signup(trip_id, a)
        self.set_now("2027-05-03T08:00:00Z")
        self.call(self.app, "DELETE", f"/members/{a_id}", headers=self.boss)
        self.assertEqual(self.going_ids(trip_id), [a_id])


class LateWindowTests(BookingHelpers):
    def full_trip_with_waiting(self, waiting=2, places=1):
        trip_id = self.create(places=places)
        everyone = self.people(places + waiting)
        for _, headers in everyone:
            self.signup(trip_id, headers)
        return trip_id, everyone

    def test_freed_place_is_offered_to_all_and_first_to_accept_wins(self):
        trip_id, [(a_id, a), (b_id, b), (c_id, c)] = self.full_trip_with_waiting()
        self.set_now(IN_LATE_WINDOW)
        self.do("dropout", trip_id, a)
        self.assertEqual(self.going_ids(trip_id), [])  # not handed out automatically
        offers = self.mails(kind="offer")
        self.assertEqual(sorted(m["to"] for m in offers), ["m1@example.com", "m2@example.com"])
        self.assertEqual(self.me(trip_id, b), {"status": "offered"})
        self.assertEqual(self.me(trip_id, c), {"status": "offered"})
        notices = self.mails(kind="contact_notice")
        self.assertEqual([m["to"] for m in notices], [BOSS])
        self.assertIn("Person0 Smith", notices[0]["body"])

        self.assertEqual(self.do("accept", trip_id, c), {"status": "going"})
        self.assertEqual(self.do("accept", trip_id, c), {"status": "going"})
        reply = self.do("accept", trip_id, b, expect=409)
        self.assertEqual(reply["error"], "place_gone")
        self.assertEqual(self.me(trip_id, b), {"status": "waiting", "position": 1})
        self.assertEqual(len(self.mails(kind="contact_notice")), 2)
        self.assertEqual(len(self.mails(kind="promoted", to="m2@example.com")), 1)
        self.assertIn(("accept", "m2@example.com"), self.log_actions(trip_id))

    def test_accept_with_nothing_on_offer(self):
        trip_id, [(a_id, a), (b_id, b), (c_id, c)] = self.full_trip_with_waiting()
        self.assertEqual(self.do("accept", trip_id, b, expect=409)["error"], "place_gone")
        (_, d), = self.people(1, prefix="d")
        self.assertEqual(self.do("accept", trip_id, d, expect=409)["error"], "place_gone")

    def test_newcomer_joins_the_end_and_can_accept(self):
        trip_id, [(a_id, a), (b_id, b), (c_id, c)] = self.full_trip_with_waiting()
        self.set_now(IN_LATE_WINDOW)
        self.do("dropout", trip_id, a)
        (n_id, n), = self.people(1, prefix="n")
        self.assertEqual(self.signup(trip_id, n), {"status": "waiting", "position": 3})
        self.assertEqual(self.me(trip_id, n), {"status": "offered"})
        self.assertEqual(len(self.mails(kind="offer", to="n0@example.com")), 1)
        self.assertEqual(self.do("accept", trip_id, n), {"status": "going"})

    def test_guest_pair_offered_only_when_two_free(self):
        trip_id = self.create(places=2)
        (a_id, a), (b_id, b), (p_id, p) = self.people(3)
        self.signup(trip_id, a)
        self.signup(trip_id, b)
        self.signup(trip_id, p, guest_name="Pat")
        self.set_now(IN_LATE_WINDOW)
        self.do("dropout", trip_id, a)
        self.assertEqual(self.me(trip_id, p), {"status": "waiting", "position": 1})
        self.assertEqual(self.mails(kind="offer"), [])
        self.assertEqual(self.do("accept", trip_id, p, expect=409)["error"], "place_gone")
        # Nobody waiting can use one place, so a newcomer takes it.
        (n_id, n), = self.people(1, prefix="n")
        self.assertEqual(self.signup(trip_id, n), {"status": "going"})
        self.do("dropout", trip_id, b)
        self.do("dropout", trip_id, n)
        self.assertEqual(self.me(trip_id, p), {"status": "offered"})
        self.assertEqual(len(self.mails(kind="offer", to="m2@example.com")), 1)
        self.assertEqual(self.do("accept", trip_id, p), {"status": "going"})
        self.assertEqual(self.get(f"/trips/{trip_id}")["places_taken"], 2)

    def test_raised_places_are_offered_in_late_window(self):
        trip_id, everyone = self.full_trip_with_waiting()
        self.set_now(IN_LATE_WINDOW)
        self.call(self.app, "PATCH", f"/trips/{trip_id}", {"places": 2}, headers=self.boss)
        self.assertEqual(len(self.going_ids(trip_id)), 1)
        self.assertEqual(len(self.mails(kind="offer")), 2)

    def test_offers_are_mailed_once_and_end_at_the_start(self):
        trip_id, [(a_id, a), (b_id, b), (c_id, c)] = self.full_trip_with_waiting()
        self.set_now(IN_LATE_WINDOW)
        self.do("dropout", trip_id, a)
        self.call(self.app, "PATCH", f"/trips/{trip_id}", {"places": 3}, headers=self.boss)
        self.assertEqual(len(self.mails(kind="offer")), 2)  # already told
        self.set_now(SOON)
        self.assertEqual(self.me(trip_id, b), {"status": "waiting", "position": 1})
        self.assertEqual(self.do("accept", trip_id, b, expect=409)["error"], "trip_started")

    def test_moving_trip_out_of_late_window_hands_out_offered_places(self):
        trip_id, [(a_id, a), (b_id, b), (c_id, c)] = self.full_trip_with_waiting()
        self.set_now(IN_LATE_WINDOW)
        self.do("dropout", trip_id, a)
        self.call(self.app, "PATCH", f"/trips/{trip_id}", {"starts_at": "2027-05-20T08:00:00Z"},
                  headers=self.boss)
        self.assertEqual(self.going_ids(trip_id), [b_id])


class ViewTests(BookingHelpers):
    def test_who_sees_what(self):
        trip_id = self.create(places=3)
        (a_id, a), (b_id, b), (c_id, c) = self.people(3)
        self.signup(trip_id, a, guest_name="Ann")
        self.signup(trip_id, b)
        self.signup(trip_id, c)
        organiser_view = self.get(f"/trips/{trip_id}")
        self.assertEqual(organiser_view["places_taken"], 3)
        self.assertEqual(organiser_view["waiting_count"], 1)
        self.assertEqual(organiser_view["going"][0],
                         {"member_id": a_id, "name": "Person0 Smith", "phone": "0123",
                          "guest_name": "Ann"})
        member_view = self.get(f"/trips/{trip_id}", a)
        self.assertEqual(member_view["going"], [{"name": "Person0 S. + guest"},
                                                {"name": "Person1 S."}])
        self.assertNotIn("waiting_count", member_view)
        self.assertNotIn("waiting", member_view)
        waiting_view = self.get(f"/trips/{trip_id}", c)
        self.assertNotIn("going", waiting_view)
        self.assertEqual(waiting_view["places_taken"], 3)
        listed = self.get("/trips", c)["trips"][0]
        self.assertEqual(listed["me"], {"status": "waiting", "position": 1})


class RaceTests(BookingHelpers):
    def test_exactly_one_gets_the_last_place(self):
        trip_id = self.create(places=1)
        racers = self.people(12)
        start = threading.Barrier(len(racers))
        replies = {}

        def race(member_id, headers):
            start.wait()
            replies[member_id] = self.call(self.app, "POST", f"/trips/{trip_id}/signup", {},
                                           headers=headers)

        threads = [threading.Thread(target=race, args=r) for r in racers]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        statuses = [reply for status, reply in replies.values() if status == 200]
        self.assertEqual(len(statuses), len(racers))
        self.assertEqual(sum(1 for r in statuses if r["status"] == "going"), 1)
        self.assertEqual(sorted(r["position"] for r in statuses if r["status"] == "waiting"),
                         list(range(1, len(racers))))
        trip = self.get(f"/trips/{trip_id}")
        self.assertEqual(len(trip["going"]), 1)
        # The waiting order is the order the replies were given.
        by_position = sorted((r["position"], m) for m, (_, r) in replies.items()
                             if r["status"] == "waiting")
        self.assertEqual([p["member_id"] for p in trip["waiting"]], [m for _, m in by_position])

    def test_booking_survives_a_restart(self):
        from club.app import App
        from club.settings import load_settings
        trip_id = self.create(places=1)
        (a_id, a), = self.people(1)
        self.signup(trip_id, a)
        again = App(load_settings(self.env()))
        with again.store.read() as state:
            self.assertEqual(state["trips"][str(trip_id)]["going"][0]["member_id"], a_id)


class HookTests(BookingHelpers):
    def test_placed_hook_runs_for_each_new_place(self):
        seen = []
        self.app.booking_hooks.placed.append(
            lambda state, trip, member_id, now: seen.append(member_id))
        trip_id = self.create(places=1)
        (a_id, a), (b_id, b) = self.people(2)
        self.signup(trip_id, a)
        self.signup(trip_id, b)
        self.do("dropout", trip_id, a)
        self.assertEqual(seen, [a_id, b_id])
