import threading
from unittest import mock

from club import app
from tests.support import ORGANISER, START, ClubTestCase


class AccessTests(ClubTestCase):
    def test_login_link_expires_after_seven_days_but_can_be_reused(self) -> None:
        token = self.mail("login")[0]["body"].split("?token=")[1].split()[0]
        self.call("POST", "/login", {"token": token})
        self.set_time("2027-04-08T12:00:00Z")
        self.call("POST", "/login", {"token": token}, status=401)

    def test_session_lasts_ninety_days(self) -> None:
        self.set_time("2027-06-29T12:00:00Z")
        self.call("GET", "/trips", session=self.organiser)
        self.set_time("2027-06-30T12:00:00Z")
        self.call("GET", "/trips", session=self.organiser, status=401)

    def test_unknown_address_gets_no_mail(self) -> None:
        sent = len(self.mail())
        self.call("POST", "/login/request", {"email": "stranger@example.org"})
        self.assertEqual(len(self.mail()), sent)

    def test_login_requests_are_limited(self) -> None:
        for _ in range(9):
            self.call("POST", "/login/request", {"email": ORGANISER})
        self.call("POST", "/login/request", {"email": ORGANISER}, status=429)

    def test_bad_input_is_refused(self) -> None:
        body = {"title": "Two\nlines", "starts_at": START, "places": 1}
        self.call("POST", "/trips", body, self.organiser, status=400)
        body = {"title": "Ridge", "starts_at": START, "places": True}
        self.call("POST", "/trips", body, self.organiser, status=400)
        self.call("POST", "/login", [1], status=400)
        self.call("POST", "/login", {"token": "x" * 20_000}, status=413)

    def test_unsupported_method_is_refused_in_json(self) -> None:
        self.call("PUT", "/trips", status=405)

    def test_member_cannot_set_up_trips(self) -> None:
        _, ann = self.member("Ann Ames")
        self.call("POST", "/trips", {}, ann, status=403)

    def test_removed_member_is_logged_out_freed_and_kept_in_history(self) -> None:
        ann_id, ann = self.member("Ann Ames")
        _, bob = self.member("Bob Bell")
        past = self.trip(1, "2027-04-02T08:00:00Z")
        future = self.trip(1)
        for trip in (past, future):
            self.sign_up(trip, ann)
            self.sign_up(trip, bob)
        self.set_time("2027-04-03T08:00:00Z")
        self.call("DELETE", f"/members/{ann_id}", session=self.organiser)
        self.call("GET", "/trips", session=ann, status=401)
        self.assertEqual(self.names(past, "going"), ["Ann"])
        self.assertEqual(self.names(future, "going"), ["Bob"])
        again = {"email": "ann@example.org", "name": "Ann Ames", "phone": "07700 900123"}
        self.assertEqual(
            self.call("POST", "/members", again, self.organiser, status=201), {"id": ann_id}
        )

    def test_last_organiser_cannot_be_removed(self) -> None:
        self.call("DELETE", "/members/1", session=self.organiser, status=409)


class VisibilityTests(ClubTestCase):
    def test_who_sees_what(self) -> None:
        _, ann = self.member("Ann Ames")
        _, mary = self.member("Mary Oakes")
        _, cat = self.member("Cat Cole")
        trip = self.trip(3)
        self.sign_up(trip, ann)
        self.sign_up(trip, mary, guest_name="Gil Guest")
        self.assertEqual(self.show(trip, ann)["going"], [{"name": "Mary O."}, {"name": "Gil G."}])
        outsider = self.show(trip, cat)
        self.assertNotIn("going", outsider)
        self.assertNotIn("waiting", outsider)
        self.assertEqual(outsider["places_taken"], 3)
        self.assertIn("07700 900123", str(self.show(trip)["going"]))

    def test_list_hides_past_trips_and_marks_cancelled_ones(self) -> None:
        self.trip(1, "2027-04-02T08:00:00Z")
        later = self.trip(1)
        self.call("POST", f"/trips/{later}/cancel", session=self.organiser)
        self.set_time("2027-04-03T08:00:00Z")
        listed = self.call("GET", "/trips", session=self.organiser)["trips"]
        assert isinstance(listed, list)
        self.assertEqual([(t["id"], t["cancelled"]) for t in listed], [(later, True)])
        with_past = self.call("GET", "/trips?past=true", session=self.organiser)["trips"]
        assert isinstance(with_past, list)
        self.assertEqual(len(with_past), 2)

    def test_repeated_idempotency_key_makes_one_trip(self) -> None:
        body = {"title": "Ridge walk", "starts_at": START, "places": 2}
        key = {"Idempotency-Key": "abc"}
        first = self.call("POST", "/trips", body, self.organiser, 201, key)
        self.assertEqual(self.call("POST", "/trips", body, self.organiser, 201, key), first)


class TimedTests(ClubTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.ann = self.member("Ann Ames")[1]
        self.bob = self.member("Bob Bell")[1]

    def test_cancelling_tells_everyone_once(self) -> None:
        trip = self.trip(1)
        self.sign_up(trip, self.ann)
        self.sign_up(trip, self.bob)
        for _ in range(2):
            self.call("POST", f"/trips/{trip}/cancel", session=self.organiser)
        self.assertEqual(self.recipients("cancelled"), ["ann", "bob"])

    def test_reminder_at_nine_club_time_to_those_going_only_once(self) -> None:
        trip = self.trip(1)
        self.sign_up(trip, self.ann)
        self.sign_up(trip, self.bob)
        self.set_time("2027-04-29T07:59:59Z")
        self.tick()
        self.assertEqual(self.recipients("reminder"), [])
        self.set_time("2027-04-29T08:00:00Z")
        self.tick()
        self.tick()
        self.assertEqual(self.recipients("reminder"), ["ann"])
        self.assertIn("09:00", self.mail("reminder")[0]["body"])

    def test_late_place_gets_a_reminder_at_once(self) -> None:
        trip = self.trip(1)
        self.set_time("2027-04-29T12:00:00Z")
        self.sign_up(trip, self.ann)
        self.tick()
        self.assertEqual(self.recipients("reminder"), ["ann"])

    def test_new_start_time_tells_members_and_reminds_again(self) -> None:
        trip = self.trip(1)
        self.sign_up(trip, self.ann)
        self.set_time("2027-04-29T08:00:00Z")
        self.tick()
        change = {"starts_at": "2027-05-08T08:00:00Z"}
        self.call("PATCH", f"/trips/{trip}", change, self.organiser)
        self.set_time("2027-05-06T08:00:00Z")
        self.tick()
        self.assertEqual(self.recipients("rescheduled"), ["ann"])
        self.assertEqual(self.recipients("reminder"), ["ann", "ann"])

    def test_empty_place_alert_goes_once_to_contacts(self) -> None:
        olly, _ = self.member("Olly Orr", organiser=True)
        trip = self.trip(2)
        self.call("PATCH", f"/trips/{trip}", {"contacts": [1, olly]}, self.organiser)
        self.set_time("2027-05-01T01:59:59Z")
        self.tick()
        self.assertEqual(self.recipients("empty_place"), [])
        self.set_time("2027-05-01T02:00:00Z")
        self.tick()
        self.tick()
        self.assertEqual(self.recipients("empty_place"), ["olive", "olly"])

    def test_full_trip_raises_no_alert(self) -> None:
        trip = self.trip(1)
        self.sign_up(trip, self.ann)
        self.set_time("2027-05-01T02:00:00Z")
        self.tick()
        self.assertEqual(self.recipients("empty_place"), [])


class TimerLoopTests(ClubTestCase):
    def test_sends_due_reminders_without_any_request(self) -> None:
        _, ann = self.member("Ann Ames")
        self.sign_up(self.trip(1), ann)
        self.set_time("2027-04-29T08:00:00Z")
        stop = threading.Event()
        thread = threading.Thread(target=app.run_timer, args=(self.context, stop))
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(stop.set)
        pause = threading.Event()
        for _ in range(40):
            if self.mail("reminder"):
                break
            pause.wait(0.05)
        self.assertEqual(self.recipients("reminder"), ["ann"])

    def test_gives_up_after_repeated_failures(self) -> None:
        self.set_time("not a time")
        with mock.patch.object(app, "TICK_SECONDS", 0.001), self.assertLogs("club"):
            self.assertFalse(app.run_timer(self.context, threading.Event()))


class ConfiguredContactTests(ClubTestCase):
    config = '{"club_contact": "club@example.org", "late_window_hours": 48}'

    def test_empty_contact_list_falls_back_to_club_contact(self) -> None:
        trip = self.trip(1)
        self.call("PATCH", f"/trips/{trip}", {"contacts": []}, self.organiser)
        self.set_time("2027-05-01T02:00:00Z")
        self.tick()
        self.assertEqual(self.recipients("empty_place"), ["club"])

    def test_late_window_length_comes_from_config(self) -> None:
        _, ann = self.member("Ann Ames")
        _, bob = self.member("Bob Bell")
        trip = self.trip(1)
        self.sign_up(trip, ann)
        self.sign_up(trip, bob)
        self.set_time("2027-04-29T09:00:00Z")
        self.drop_out(trip, ann)
        self.assertEqual(self.recipients("offer"), ["bob"])
