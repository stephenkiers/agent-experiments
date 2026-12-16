"""Tests for reminders before a trip.

SOON starts 2027-05-10 08:00 UTC, which is 09:00 in London (summer time), so
with the defaults (2 days, 09:00 club time) its reminder is due at
2027-05-08 08:00 UTC.

Run from the repository root:  python3 -m unittest discover -s tests -t .
"""

import time

from club.app import App
from club.settings import load_settings
from tests.test_bookings import IN_LATE_WINDOW, BookingHelpers
from tests.test_members import BOSS
from tests.test_trips import SOON

REMINDER_DUE = "2027-05-08T08:00:00Z"
JUST_BEFORE = "2027-05-08T07:59:59Z"


class ReminderHelpers(BookingHelpers):
    def reminders(self, to=None):
        return self.mails(kind="reminder", to=to)

    def at(self, moment):
        """Move the clock and let the background work run once."""
        self.set_now(moment)
        self.app.runner.tick()

    def restart(self, **env):
        self.app = App(load_settings(self.env(**env)))
        self.app.runner.tick()


class ReminderTimingTests(ReminderHelpers):
    def test_goes_at_reminder_time_to_those_going_only_and_once(self):
        trip_id = self.create(places=1)
        (a_id, a), (b_id, b) = self.people(2)
        self.signup(trip_id, a)
        self.signup(trip_id, b)  # waiting
        self.at(JUST_BEFORE)
        self.assertEqual(self.reminders(), [])
        self.at(REMINDER_DUE)
        sent = self.reminders()
        self.assertEqual([m["to"] for m in sent], ["m0@example.com"])
        self.assertIn("Monday 10 May 2027, 09:00", sent[0]["body"])
        self.assertIn("drop out", sent[0]["body"])
        self.assertEqual(sent[0]["reply_to"], [BOSS])
        self.at("2027-05-08T09:00:00Z")
        self.assertEqual(len(self.reminders()), 1)

    def test_fires_within_two_seconds_from_the_background_thread(self):
        trip_id = self.create()
        _, a = self.member("a@example.com")
        self.signup(trip_id, a)
        self.app.runner.start()
        self.addCleanup(self.app.runner.stop)
        self.set_now(REMINDER_DUE)
        deadline = time.monotonic() + 2
        while not self.reminders() and time.monotonic() < deadline:
            time.sleep(0.05)
        self.assertEqual(len(self.reminders()), 1)

    def test_reminder_hour_and_days_follow_config_and_club_time(self):
        self.app = self.make_app(config={"reminder_days": 1, "reminder_hour": 18})
        self.boss = self.log_in(self.app, BOSS)
        # A winter trip: London is on GMT, so 18:00 club time is 18:00 UTC.
        trip_id = self.create(starts_at="2027-12-04T09:00:00Z")
        _, a = self.member("a@example.com")
        self.signup(trip_id, a)
        self.at("2027-12-03T17:59:59Z")
        self.assertEqual(self.reminders(), [])
        self.at("2027-12-03T18:00:00Z")
        self.assertEqual(len(self.reminders()), 1)

    def test_no_reminder_when_its_time_would_be_after_the_start(self):
        self.app = self.make_app(config={"reminder_days": 0, "reminder_hour": 10})
        self.boss = self.log_in(self.app, BOSS)
        trip_id = self.create()  # 09:00 club time
        _, a = self.member("a@example.com")
        self.signup(trip_id, a)
        self.at("2027-05-10T07:59:00Z")
        self.assertEqual(self.reminders(), [])


class LatePlacesTests(ReminderHelpers):
    def test_late_sign_up_is_reminded_at_once_but_rejoining_gets_no_repeat(self):
        trip_id = self.create()
        (a_id, a), = self.people(1)
        self.at(REMINDER_DUE)
        self.signup(trip_id, a)
        self.assertEqual(len(self.reminders(to="m0@example.com")), 1)
        self.do("dropout", trip_id, a)
        self.signup(trip_id, a)
        self.app.runner.tick()
        self.assertEqual(len(self.reminders(to="m0@example.com")), 1)

    def test_promotion_after_reminder_time_is_reminded_at_once(self):
        trip_id = self.create(places=1)
        (a_id, a), (b_id, b) = self.people(2)
        self.signup(trip_id, a)
        self.signup(trip_id, b)
        self.at(REMINDER_DUE)
        self.assertEqual([m["to"] for m in self.reminders()], ["m0@example.com"])
        self.do("dropout", trip_id, a)  # outside the late window: b is promoted
        self.assertEqual(self.reminders(to="m1@example.com")[0]["kind"], "reminder")

    def test_accepting_an_offer_in_the_late_window_is_reminded_at_once(self):
        trip_id = self.create(places=1)
        (a_id, a), (b_id, b) = self.people(2)
        self.signup(trip_id, a)
        self.signup(trip_id, b)
        self.at(IN_LATE_WINDOW)
        self.do("dropout", trip_id, a)
        self.assertEqual(self.reminders(to="m1@example.com"), [])
        self.do("accept", trip_id, b)
        self.assertEqual(len(self.reminders(to="m1@example.com")), 1)

    def test_switched_off_member_is_not_reminded(self):
        trip_id = self.create()
        (a_id, a), = self.people(1)
        self.signup(trip_id, a)
        self.assertEqual(self.call(self.app, "DELETE", f"/members/{a_id}", headers=self.boss)[0], 200)
        self.at(REMINDER_DUE)
        self.assertEqual(self.reminders(), [])


class ChangedTripTests(ReminderHelpers):
    def patch(self, trip_id, **body):
        status, reply = self.call(self.app, "PATCH", f"/trips/{trip_id}", body, headers=self.boss)
        self.assertEqual(status, 200, reply)

    def test_new_start_time_gets_a_fresh_reminder_at_its_own_time(self):
        trip_id = self.create()
        (a_id, a), = self.people(1)
        self.signup(trip_id, a)
        self.at(REMINDER_DUE)
        self.patch(trip_id, starts_at="2027-05-20T08:00:00Z")
        self.assertEqual(len(self.reminders()), 1)  # new reminder not due yet
        self.at("2027-05-18T07:59:00Z")
        self.assertEqual(len(self.reminders()), 1)
        self.at("2027-05-18T08:00:00Z")
        sent = self.reminders()
        self.assertEqual(len(sent), 2)
        self.assertIn("Thursday 20 May 2027, 09:00", sent[1]["body"])

    def test_new_start_time_past_its_reminder_time_reminds_at_once(self):
        trip_id = self.create(starts_at="2027-05-20T08:00:00Z")
        (a_id, a), = self.people(1)
        self.signup(trip_id, a)
        self.at("2027-05-09T08:00:00Z")
        self.patch(trip_id, starts_at="2027-05-10T10:00:00Z")
        self.assertEqual(len(self.reminders()), 1)
        # The old reminder time passing does nothing now.
        self.at("2027-05-18T08:00:00Z")
        self.assertEqual(len(self.reminders()), 1)

    def test_moving_back_and_forth_without_a_reminder_sends_just_one(self):
        trip_id = self.create()
        (a_id, a), = self.people(1)
        self.signup(trip_id, a)
        self.patch(trip_id, starts_at="2027-05-20T08:00:00Z")
        self.patch(trip_id, starts_at=SOON)
        self.at(REMINDER_DUE)
        self.at("2027-05-18T08:00:00Z")
        self.assertEqual(len(self.reminders()), 1)

    def test_cancelled_trip_gets_no_reminder(self):
        trip_id = self.create()
        (a_id, a), = self.people(1)
        self.signup(trip_id, a)
        self.assertEqual(self.call(self.app, "POST", f"/trips/{trip_id}/cancel",
                                   headers=self.boss)[0], 200)
        self.at(REMINDER_DUE)
        self.assertEqual(self.reminders(), [])


class RestartTests(ReminderHelpers):
    def test_reminder_due_while_down_goes_on_restart_exactly_once(self):
        trip_id = self.create()
        (a_id, a), = self.people(1)
        self.signup(trip_id, a)
        self.set_now("2027-05-09T10:00:00Z")  # the server was down at the reminder time
        self.restart()
        self.assertEqual(len(self.reminders()), 1)
        self.restart()
        self.app.runner.tick()
        self.assertEqual(len(self.reminders()), 1)

    def test_scheduled_reminder_survives_a_restart(self):
        trip_id = self.create()
        (a_id, a), = self.people(1)
        self.signup(trip_id, a)
        self.restart()
        self.assertEqual(self.reminders(), [])
        self.at(REMINDER_DUE)
        self.assertEqual(len(self.reminders()), 1)

    def test_nothing_goes_once_the_trip_has_started(self):
        trip_id = self.create()
        (a_id, a), = self.people(1)
        self.signup(trip_id, a)
        self.set_now("2027-05-10T08:00:00Z")
        self.restart()
        self.assertEqual(self.reminders(), [])

    def test_changed_reminder_setting_applies_after_restart(self):
        trip_id = self.create()
        (a_id, a), = self.people(1)
        self.signup(trip_id, a)
        self.write_json("config.json", {"reminder_days": 3})
        self.restart()
        self.at("2027-05-07T08:00:00Z")
        self.assertEqual(len(self.reminders()), 1)


class UnsentMailTests(ReminderHelpers):
    def test_failing_reminder_is_given_up_at_the_start(self):
        # Retries would last three days, but a reminder is no use after the start.
        self.app = self.make_app(config={"mail_retry_hours": 72},
                                 MAIL_SENDER="tests.failing_sender")
        self.boss = self.log_in_without_outbox()
        trip_id = self.create()
        member_id = self.add(self.app, self.boss, "a@example.com")
        self.signup(trip_id, self.boss, member_id=member_id)
        self.at(REMINDER_DUE)
        self.at("2027-05-10T07:59:00Z")
        failures = self.failures()
        reminder = [f for f in failures if f["kind"] == "reminder"][0]
        self.assertFalse(reminder["gave_up"])
        self.at(SOON)
        reminder = [f for f in self.failures() if f["kind"] == "reminder"][0]
        self.assertTrue(reminder["gave_up"])
        attempts = reminder["attempts"]
        self.at("2027-05-10T12:00:00Z")
        self.assertEqual([f for f in self.failures() if f["kind"] == "reminder"][0]["attempts"],
                         attempts)

    def test_failing_reminder_is_withdrawn_when_the_trip_is_cancelled(self):
        self.app = self.make_app(MAIL_SENDER="tests.failing_sender")
        self.boss = self.log_in_without_outbox()
        trip_id = self.create()
        member_id = self.add(self.app, self.boss, "a@example.com")
        self.signup(trip_id, self.boss, member_id=member_id)
        self.at(REMINDER_DUE)
        self.call(self.app, "POST", f"/trips/{trip_id}/cancel", headers=self.boss)
        reminder = [f for f in self.failures() if f["kind"] == "reminder"][0]
        self.assertTrue(reminder["gave_up"])
        self.assertIn("cancelled", reminder["last_error"])

    def test_unsent_offer_stops_at_the_start(self):
        trip_id = self.create(places=1)
        (a_id, a), (b_id, b) = self.people(2)
        self.signup(trip_id, a)
        self.signup(trip_id, b)
        self.set_now(IN_LATE_WINDOW)
        # Queue the offer without delivering it, as if the mail service lagged.
        with self.app.store.transaction() as state:
            from club import bookings
            trip = state["trips"][str(trip_id)]
            trip["going"].clear()
            bookings.settle(self.app, state, trip, self.app.clock.now())
        self.at(SOON)
        self.assertEqual(self.mails(kind="offer"), [])

    def log_in_without_outbox(self):
        """Log the boss in by session directly: with a failing sender no link arrives."""
        from club import auth
        with self.app.store.transaction() as state:
            token = auth.start_session(state, 1, self.app.clock.now(), 90)
        return {"Authorization": f"Bearer {token}"}

    def failures(self):
        return self.get("/mail/failures")["failures"]
