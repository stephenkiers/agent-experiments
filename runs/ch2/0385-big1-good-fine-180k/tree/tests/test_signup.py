"""Members, trips, sign-up, the waiting list and offers of free places."""

import unittest

from support import AFTER, ALERT, LATE, START, ClubTest


class MembersAndTripsTest(ClubTest):
    def test_only_organisers_manage_members_and_trips(self):
        ann = self.member("Ann Lee")
        trip = self.trip()
        for method, path, body in [
            ("POST", "/members", {"email": "x@example.org", "name": "X"}),
            ("DELETE", "/members/1", None),
            ("POST", "/trips", {"title": "T", "starts_at": START, "places": 1}),
            ("PATCH", f"/trips/{trip}", {"places": 1}),
            ("POST", f"/trips/{trip}/cancel", None),
        ]:
            with self.subTest(path=path, method=method):
                self.refused(403, method, path, body, who=ann)

    def test_member_details_are_checked(self):
        self.member("Ann Lee")
        for body, status in [({"name": "X"}, 400), ({"email": "nope", "name": "X"}, 400),
                             ({"email": "x@example.org", "name": " "}, 400),
                             ({"email": " ANN@example.org ", "name": "Other"}, 409),
                             ({"email": "x@example.org", "name": "X", "organiser": "yes"}, 400),
                             ({"email": 5, "name": "X"}, 400)]:
            with self.subTest(body=body):
                self.refused(status, "POST", "/members", body)

    def test_removed_member_loses_access_and_future_places(self):
        ann, bob = self.members("Ann Lee", "Bob Ray")
        trip = self.trip(places=1)
        self.join(trip, ann)
        self.join(trip, bob)
        self.ok("DELETE", f"/members/{ann}")
        self.ok("DELETE", f"/members/{ann}")  # again changes nothing
        self.refused(401, "GET", "/trips", who=ann)
        self.assertEqual(self.standing(trip, bob), {"status": "going"})
        self.assertEqual(self.mailed("moved"), ["bob"])
        self.refused(404, "DELETE", "/members/99")

    def test_trip_details_are_checked(self):
        good = {"title": "T", "starts_at": START, "places": 3}
        for change in [{"title": ""}, {"starts_at": "soon"}, {"places": -1}, {"places": True},
                       {"places": "3"}, {"title": None}]:
            with self.subTest(change=change):
                self.refused(400, "POST", "/trips", {**good, **change})
        ann = self.member("Ann Lee")
        trip = self.trip()
        self.refused(400, "PATCH", f"/trips/{trip}", {"contacts": [ann]})
        self.refused(400, "PATCH", f"/trips/{trip}", {"contacts": "1"})
        self.refused(404, "GET", "/trips/99")

    def test_list_hides_past_trips_unless_asked_and_sorts_by_start(self):
        later = self.trip(starts_at="2027-06-01T08:00:00Z")
        sooner = self.trip()
        past = self.trip(starts_at="2027-03-01T08:00:00Z")
        self.assertEqual([t["id"] for t in self.ok("GET", "/trips")["trips"]], [sooner, later])
        self.assertEqual([t["id"] for t in self.ok("GET", "/trips?past=yes")["trips"]], [past, sooner, later])

    def test_who_sees_the_names_on_a_trip(self):
        ann, bob = self.members("Ann Lee", "Bob Ray")
        trip = self.trip()
        self.join(trip, ann, guest="Gus")
        outsider = self.ok("GET", f"/trips/{trip}", who=bob)
        self.assertNotIn("going", outsider)
        self.assertEqual(outsider["places_taken"], 2)
        self.assertEqual(self.ok("GET", f"/trips/{trip}", who=ann)["going"], [{"name": "Ann L."}])
        self.assertEqual(self.ok("GET", f"/trips/{trip}")["going"],
                         [{"member_id": ann, "name": "Ann Lee", "phone": "0700", "guest_name": "Gus",
                          "guest_diet": "none", "guest_allergies": [],
                          "reminder_at": "2027-04-29T08:00:00Z"}])

    def test_changing_title_or_time_tells_everyone_booked(self):
        ann, bob = self.members("Ann Lee", "Bob Ray")
        trip = self.trip(places=1)
        self.join(trip, ann)
        self.join(trip, bob)
        self.ok("PATCH", f"/trips/{trip}", {"title": "Peak walk"})  # same as before
        self.assertEqual(self.mails("changed"), [])
        self.ok("PATCH", f"/trips/{trip}", {"title": "Fell walk"})
        self.assertEqual(self.mailed("changed"), ["ann", "bob"])

    def test_cancelling_tells_everyone_once_and_closes_the_trip(self):
        ann, bob, cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        trip = self.trip(places=1)
        self.join(trip, ann)
        self.join(trip, bob)
        self.ok("POST", f"/trips/{trip}/cancel")
        self.ok("POST", f"/trips/{trip}/cancel")
        self.assertEqual(self.mailed("cancelled"), ["ann", "bob"])
        self.refused(409, "POST", f"/trips/{trip}/signup", {}, who=cat)


class SignUpTest(ClubTest):
    def test_waiting_list_is_first_come_first_served(self):
        ann, bob, cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        trip = self.trip(places=1)
        self.assertEqual(self.join(trip, ann), {"status": "going"})
        self.assertEqual(self.join(trip, bob), {"status": "waiting", "position": 1})
        self.assertEqual(self.join(trip, cat), {"status": "waiting", "position": 2})
        self.assertEqual(self.join(trip, bob), {"status": "waiting", "position": 1})  # repeat
        self.leave(trip, ann)
        self.assertEqual(self.standing(trip, bob), {"status": "going"})
        self.assertEqual(self.standing(trip, cat), {"status": "waiting", "position": 1})
        self.assertEqual(self.mailed("moved"), ["bob"])
        self.assertEqual(self.join(trip, ann), {"status": "waiting", "position": 2})  # to the back

    def test_dropping_out_when_not_booked_does_nothing(self):
        ann = self.member("Ann Lee")
        self.assertEqual(self.leave(self.trip(), ann), {"status": "none"})

    def test_guest_takes_a_second_place(self):
        ann, bob = self.members("Ann Lee", "Bob Ray")
        trip = self.trip(places=3)
        self.join(trip, ann)
        self.join(trip, ann, guest="Gus")  # adds the guest to the booking
        self.join(trip, bob)
        self.assertEqual(self.ok("GET", f"/trips/{trip}")["places_taken"], 3)

    def test_guest_refused_when_there_is_no_room(self):
        ann = self.member("Ann Lee")
        trip = self.trip(places=1)
        self.join(trip, ann)
        self.refused(409, "POST", f"/trips/{trip}/signup", {"guest_name": "Gus"}, who=ann)
        self.assertEqual(self.standing(trip, ann), {"status": "going"})

    def test_single_goes_ahead_of_a_pair_that_does_not_fit(self):
        ann, bob, cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        trip = self.trip(places=1)
        self.join(trip, ann)
        self.join(trip, bob, guest="Gus")
        self.join(trip, cat)
        self.leave(trip, ann)
        self.assertEqual(self.standing(trip, cat), {"status": "going"})
        self.assertEqual(self.standing(trip, bob), {"status": "waiting", "position": 1})

    def test_organiser_acts_for_a_member(self):
        ann, bob = self.members("Ann Lee", "Bob Ray")
        trip = self.trip(places=1)
        self.ok("POST", f"/trips/{trip}/signup", {"member_id": ann})
        self.ok("POST", f"/trips/{trip}/signup", {"member_id": bob})
        self.assertEqual(self.mailed("booked"), ["ann"])
        self.assertEqual(self.mailed("waiting"), ["bob"])
        self.ok("POST", f"/trips/{trip}/dropout", {"member_id": ann})
        self.assertEqual(self.mailed("dropped"), ["ann"])
        self.refused(403, "POST", f"/trips/{trip}/signup", {"member_id": ann}, who=bob)
        self.refused(404, "POST", f"/trips/{trip}/signup", {"member_id": 99})
        self.refused(400, "POST", f"/trips/{trip}/signup", {"member_id": "2"})

    def test_nothing_changes_once_the_trip_has_started(self):
        ann, bob = self.members("Ann Lee", "Bob Ray")
        trip = self.trip()
        self.join(trip, ann)
        self.set_time(AFTER)
        self.refused(409, "POST", f"/trips/{trip}/signup", {}, who=bob)
        self.refused(409, "POST", f"/trips/{trip}/dropout", {}, who=ann)
        self.refused(409, "POST", f"/trips/{trip}/signup", {"guest_name": "Gus"}, who=ann)

    def test_raising_the_places_moves_people_up(self):
        ann, bob = self.members("Ann Lee", "Bob Ray")
        trip = self.trip(places=0)
        self.join(trip, ann)
        self.join(trip, bob)
        self.ok("PATCH", f"/trips/{trip}", {"places": 2})
        self.assertEqual(self.mailed("moved"), ["ann", "bob"])

    def test_lowering_the_places_removes_nobody(self):
        ann, bob = self.members("Ann Lee", "Bob Ray")
        trip = self.trip(places=2)
        self.join(trip, ann)
        self.join(trip, bob)
        self.ok("PATCH", f"/trips/{trip}", {"places": 1})
        self.assertEqual(self.standing(trip, bob), {"status": "going"})


class NoGuestsTest(ClubTest):
    config = {"guest_limit": 0}

    def test_guests_are_refused(self):
        self.refused(400, "POST", f"/trips/{self.trip()}/signup", {"guest_name": "Gus"})


class HeldPlaceTest(ClubTest):
    """One free place and only pairs waiting."""

    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.walk = self.trip(places=1)
        self.join(self.walk, self.ann)
        self.join(self.walk, self.bob, guest="Gus")
        self.join(self.walk, self.cat, guest="Cy")
        self.leave(self.walk, self.ann)

    def accept(self, who, status=200):
        got, reply = self.call("POST", f"/trips/{self.walk}/accept", who=who)
        self.assertEqual(got, status, reply)
        return reply

    def test_first_pair_may_claim_without_the_guest(self):
        self.assertEqual(self.standing(self.walk, self.bob), {"status": "offered"})
        self.assertEqual(self.mailed("claim"), ["bob"])
        self.accept(self.cat, 409)
        self.assertEqual(self.accept(self.bob), {"status": "going"})
        self.assertEqual(self.accept(self.bob), {"status": "going"})
        self.assertIsNone(self.ok("GET", f"/trips/{self.walk}")["going"][0]["guest_name"])

    def test_newcomers_cannot_take_the_held_place(self):
        dan = self.member("Dan Poe")
        self.assertEqual(self.join(self.walk, dan)["status"], "waiting")

    def test_unclaimed_place_passes_on_after_the_claim_time(self):
        self.at("2027-04-02T12:00:00Z")
        self.assertEqual(self.mailed("claim"), ["bob", "cat"])
        self.assertEqual(self.standing(self.walk, self.bob), {"status": "waiting", "position": 1})
        self.accept(self.bob, 409)
        self.accept(self.cat)

    def test_holder_dropping_out_passes_the_place_on(self):
        self.leave(self.walk, self.bob)
        self.assertEqual(self.mailed("claim"), ["bob", "cat"])

    def test_accept_needs_a_place_on_offer(self):
        self.accept(1, 409)
        self.set_time(AFTER)
        self.accept(self.bob, 409)


class LateWindowTest(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob, self.cat = self.members("Ann Lee", "Bob Ray", "Cat Fox")
        self.walk = self.trip(places=1)
        for who in (self.ann, self.bob, self.cat):
            self.join(self.walk, who)
        self.at(LATE)
        self.leave(self.walk, self.ann)

    def test_everyone_waiting_is_asked_and_the_first_wins(self):
        self.assertEqual(self.mailed("offer"), ["bob", "cat"])
        self.assertEqual(self.mails("moved"), [])
        self.ok("POST", f"/trips/{self.walk}/accept", who=self.cat)
        self.assertEqual(self.mailed("taken"), ["bob"])
        self.refused(409, "POST", f"/trips/{self.walk}/accept", who=self.bob)
        self.office.tick()
        self.assertEqual(len(self.mails("offer")), 2)

    def test_contacts_are_alerted_once_if_nobody_takes_the_place(self):
        self.at(ALERT)
        self.office.tick()
        self.assertEqual(self.mailed("alert"), ["boss"])
        self.assertIn("2 people waiting", self.mails("alert")[0]["body"])


if __name__ == "__main__":
    unittest.main()


class SignupClosesTest(ClubTest):
    config = {"signup_closes_hours": 12}

    def test_signup_refused_inside_the_closing_hours(self):
        ann, bob = self.members("Ann Lee", "Bob Ray")
        trip = self.trip()
        self.join(trip, ann)
        self.at("2027-04-30T20:00:00Z")  # 12 hours before: still open
        self.join(trip, bob)
        carl = self.member("Carl Fox")
        self.at("2027-04-30T20:00:01Z")
        self.refused(409, "POST", f"/trips/{trip}/signup", {}, who=carl)
        self.refused(409, "POST", f"/trips/{trip}/signup", {"member_id": carl}, who=1)
        self.join(trip, ann)  # repeating changes nothing
        self.refused(409, "POST", f"/trips/{trip}/signup", {"guest_name": "G"}, who=ann)

    def test_dropping_out_and_accepting_still_work(self):
        ann, bob = self.members("Ann Lee", "Bob Ray")
        trip = self.trip(places=1)
        self.join(trip, ann)
        self.join(trip, bob)
        self.at("2027-04-30T22:00:00Z")
        self.leave(trip, ann)
        self.assertEqual(self.standing(trip, bob)["status"], "offered")
        self.ok("POST", f"/trips/{trip}/accept", who=bob)
        self.assertEqual(self.standing(trip, bob)["status"], "going")


class SignupClosesDefaultTest(ClubTest):
    def test_open_until_start(self):
        ann = self.member("Ann Lee")
        trip = self.trip()
        self.at("2027-05-01T07:59:00Z")
        self.join(trip, ann)


class SignupClosesBadSettingTest(ClubTest):
    def test_bad_values_stop_the_server(self):
        from club.settings import StartupProblem
        import json
        for value in ["soon", -1, True, None, [1]]:
            with self.subTest(value=value):
                (self.data / "config.json").write_text(json.dumps({"signup_closes_hours": value}))
                with self.assertRaises(StartupProblem) as caught:
                    self.open()
                self.assertNotIn("\n", str(caught.exception))


class SignupClosesDayBeforeTest(ClubTest):
    config = {"signup_closes_day_before": True}  # trip starts 2027-05-01 08:00Z = 09:00 London

    def test_open_to_the_end_of_the_day_before_then_refused(self):
        ann, bob = self.members("Ann Lee", "Bob Ray")
        trip = self.trip()
        self.at("2027-04-30T22:59:59Z")  # still 30 April in London
        self.join(trip, ann)
        self.at("2027-04-30T23:00:01Z")
        self.refused(409, "POST", f"/trips/{trip}/signup", {}, who=bob)
        self.join(trip, ann)  # repeating changes nothing
        self.refused(409, "POST", f"/trips/{trip}/signup", {"guest_name": "G"}, who=ann)

    def test_dropping_out_and_accepting_still_work(self):
        ann, bob = self.members("Ann Lee", "Bob Ray")
        trip = self.trip(places=1)
        self.join(trip, ann)
        self.join(trip, bob)
        self.at("2027-05-01T06:00:00Z")
        self.leave(trip, ann)
        self.assertEqual(self.standing(trip, bob)["status"], "offered")
        self.ok("POST", f"/trips/{trip}/accept", who=bob)
        self.assertEqual(self.standing(trip, bob)["status"], "going")

    def test_signup_closes_at_is_shown(self):
        ann = self.member("Ann Lee")
        trip = self.trip()
        self.assertEqual(self.ok("GET", f"/trips/{trip}", who=ann)["signup_closes_at"], "2027-04-30T23:00:00Z")
        self.assertEqual(self.ok("GET", "/trips", who=ann)["trips"][0]["signup_closes_at"],
                         "2027-04-30T23:00:00Z")

    def test_member_zone_sets_the_day(self):
        ann = self.member("Ann Lee")
        self.ok("PATCH", "/me", {"timezone": "Asia/Bishkek"}, who=ann)  # UTC+6: trip is 14:00 on 1 May
        trip = self.trip()
        self.assertEqual(self.ok("GET", f"/trips/{trip}", who=ann)["signup_closes_at"], "2027-04-30T18:00:00Z")


class SignupClosesBothTest(ClubTest):
    config = {"signup_closes_day_before": True, "signup_closes_hours": 48}

    def test_the_earlier_wins(self):
        ann, bob = self.members("Ann Lee", "Bob Ray")
        trip = self.trip()
        self.assertEqual(self.ok("GET", f"/trips/{trip}", who=ann)["signup_closes_at"], "2027-04-29T08:00:00Z")
        self.at("2027-04-29T08:00:01Z")
        self.refused(409, "POST", f"/trips/{trip}/signup", {}, who=bob)


class SignupClosesHoursOnlyViewTest(ClubTest):
    config = {"signup_closes_hours": 12}

    def test_shown_for_hours_alone_and_null_when_off(self):
        ann = self.member("Ann Lee")
        trip = self.trip()
        self.assertEqual(self.ok("GET", f"/trips/{trip}", who=ann)["signup_closes_at"], "2027-04-30T20:00:00Z")


class SignupClosesOffViewTest(ClubTest):
    def test_null_by_default(self):
        ann = self.member("Ann Lee")
        trip = self.trip()
        self.assertIsNone(self.ok("GET", f"/trips/{trip}", who=ann)["signup_closes_at"])


class SignupClosesDayBeforeBadSettingTest(ClubTest):
    def test_bad_values_stop_the_server(self):
        from club.settings import StartupProblem
        import json
        for value in ["yes", 1, 0, None, [True]]:
            with self.subTest(value=value):
                (self.data / "config.json").write_text(json.dumps({"signup_closes_day_before": value}))
                with self.assertRaises(StartupProblem) as caught:
                    self.open()
                self.assertNotIn("\n", str(caught.exception))
