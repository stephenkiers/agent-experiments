"""Tests for ticket 5: reminders, expiring offers, GET /export and IMPORT_FILE."""

import json
import os
import shutil
import tempfile
import time

from club import clock
from club.config import ConfigError
from club.features.reminders import reminder_time
from tests.helpers import ORGANISER, call
from tests.test_bookings import LATE, BookingBase
from tests.test_foundation import FailingSenderMixin
from tests.test_trips import FUTURE

# FUTURE is Saturday 2027-05-01T08:00:00Z (09:00 in London, summer time).
# Two days before at 09:00 London is 08:00 UTC on Thursday 29 April.
REMINDER_AT = "2027-04-29T08:00:00Z"
JUST_BEFORE = "2027-04-29T07:59:59Z"


class ReminderBase(BookingBase):
    def tick(self, app=None):
        """One pass of the background runner, as happens twice a second."""
        (app or self.app).runner.run_once()

    def reminders(self, address=None):
        return [m for m in self.outbox() if m["kind"] == "reminder" and (address is None or m["to"] == address)]

    def restart(self, **env):
        self.app = self.make_app(**env)
        self.app.runner.run_once()  # what start-up does before serving
        return self.app


class ReminderTimeTests(ReminderBase):
    def test_club_time_and_daylight_saving(self):
        london = self.app.settings.timezone
        start = clock.parse_utc(FUTURE)
        self.assertEqual(clock.to_iso(reminder_time(start, london, 2, 9)), REMINDER_AT)
        # Winter: 09:00 London is 09:00 UTC.
        winter = clock.parse_utc("2027-01-10T10:00:00Z")
        self.assertEqual(clock.to_iso(reminder_time(winter, london, 2, 9)), "2027-01-08T09:00:00Z")
        # The day counts in club time: 00:30 BST on 2 May is still 1 May in UTC.
        late_night = clock.parse_utc("2027-05-01T23:30:00Z")
        self.assertEqual(clock.to_iso(reminder_time(late_night, london, 2, 9)), "2027-04-30T08:00:00Z")


class ReminderTests(ReminderBase):
    def test_one_reminder_at_the_set_time_with_dropout_instructions(self):
        trip_id = self.new_trip(places=1)
        (_, ha), (_, hb) = self.people(2)
        self.signup(trip_id, ha)
        self.signup(trip_id, hb)  # waiting: gets no reminder (Q12)
        self.set_now(JUST_BEFORE)
        self.tick()
        self.assertEqual(self.reminders(), [])
        self.set_now(REMINDER_AT)
        self.tick()
        [reminder] = self.reminders()
        self.assertEqual(reminder["to"], "w0@example.org")
        self.assertEqual(reminder["reply_to"], [ORGANISER])
        self.assertIn("Saturday 1 May 2027 at 09:00", reminder["body"])
        self.assertIn("drop out", reminder["body"])
        self.set_now("2027-04-30T08:00:00Z")
        self.tick()
        self.assertEqual(len(self.reminders()), 1)

    def test_fires_within_two_seconds_with_the_runner_running(self):
        trip_id = self.new_trip()
        (_, ha), = self.people(1)
        self.signup(trip_id, ha)
        self.app.runner.start()
        self.addCleanup(self.app.runner.stop)
        self.set_now(REMINDER_AT)
        deadline = time.monotonic() + 2
        while not self.reminders() and time.monotonic() < deadline:
            time.sleep(0.05)
        self.assertEqual(len(self.reminders()), 1)

    def test_place_gained_after_reminder_time_gets_one_at_once(self):
        trip_id = self.new_trip(places=1)
        (_, ha), (_, hb), (_, hc) = self.people(3)
        self.signup(trip_id, ha)
        self.signup(trip_id, hb)
        self.set_now(REMINDER_AT)
        self.tick()
        self.dropout(trip_id, ha)  # b is moved up after the reminder time
        self.assertEqual(len(self.reminders("w1@example.org")), 1)
        self.patch(trip_id, {"places": 2})
        self.signup(trip_id, hc)  # late sign-up into a free place
        self.assertEqual(len(self.reminders("w2@example.org")), 1)
        self.tick()
        self.assertEqual(len(self.reminders()), 3)  # a, b, c once each

    def test_accepting_an_offer_sends_one_at_once(self):
        trip_id = self.new_trip(places=1)
        (_, ha), (_, hb) = self.people(2)
        self.signup(trip_id, ha)
        self.signup(trip_id, hb)
        self.set_now(LATE)
        self.tick()
        self.dropout(trip_id, ha)
        self.assertEqual(self.reminders("w1@example.org"), [])
        self.accept(trip_id, hb)
        self.assertEqual(len(self.reminders("w1@example.org")), 1)

    def test_rejoining_for_the_same_start_gets_no_repeat(self):
        trip_id = self.new_trip()
        (_, ha), = self.people(1)
        self.signup(trip_id, ha)
        self.set_now(REMINDER_AT)
        self.tick()
        self.dropout(trip_id, ha)
        self.signup(trip_id, ha)
        self.tick()
        self.assertEqual(len(self.reminders()), 1)

    def test_dropping_out_before_the_reminder_time_cancels_it(self):
        trip_id = self.new_trip()
        (_, ha), = self.people(1)
        self.signup(trip_id, ha)
        self.dropout(trip_id, ha)
        self.set_now(REMINDER_AT)
        self.tick()
        self.assertEqual(self.reminders(), [])
        with self.app.store.read() as state:
            self.assertEqual(state["jobs"], {})

    def test_new_start_time_gets_a_fresh_reminder(self):
        trip_id = self.new_trip()
        (_, ha), (_, hb) = self.people(2)
        self.signup(trip_id, ha)
        self.set_now(REMINDER_AT)
        self.tick()
        # Moved one day later: the new reminder time (30 April 09:00) is still ahead.
        self.patch(trip_id, {"starts_at": "2027-05-02T08:00:00Z"})
        self.tick()
        self.assertEqual(len(self.reminders()), 1)
        self.set_now("2027-04-30T08:00:00Z")
        self.tick()
        reminders = self.reminders()
        self.assertEqual(len(reminders), 2)
        self.assertIn("Sunday 2 May 2027", reminders[1]["body"])
        # Moved earlier, past its reminder time: a fresh one at once.
        self.patch(trip_id, {"starts_at": "2027-05-01T12:00:00Z"})
        self.assertEqual(len(self.reminders()), 3)
        self.tick()
        self.assertEqual(len(self.reminders()), 3)

    def test_nothing_for_cancelled_or_started_trips(self):
        cancelled = self.new_trip()
        other = self.new_trip(starts_at="2027-05-08T08:00:00Z")
        (_, ha), = self.people(1)
        self.signup(cancelled, ha)
        self.signup(other, ha)
        call(self.app, "POST", f"/trips/{cancelled}/cancel", {}, headers=self.boss)
        # The server was down from before the reminder time until after the start.
        self.set_now("2027-05-08T08:00:00Z")
        self.restart()
        self.tick()
        self.assertEqual(self.reminders(), [])
        with self.app.store.read() as state:
            self.assertEqual(state["jobs"], {})

    def test_sent_exactly_once_across_restarts(self):
        trip_id = self.new_trip()
        (_, ha), = self.people(1)
        self.signup(trip_id, ha)
        self.set_now("2027-04-30T12:00:00Z")  # due while the server was down
        self.restart()
        self.assertEqual(len(self.reminders()), 1)
        self.restart()
        self.tick()
        self.assertEqual(len(self.reminders()), 1)

    def test_bookings_without_a_planned_reminder_are_picked_up_at_start(self):
        trip_id = self.new_trip()
        member_id, _ = self.member("w9@example.org", name="Pat Old")
        self.book(trip_id, member_id)  # e.g. data from before reminders existed
        self.restart()
        self.set_now(REMINDER_AT)
        self.tick()
        self.assertEqual(len(self.reminders("w9@example.org")), 1)

    def test_reminder_settings(self):
        self.write_config({"reminder_days": 1, "reminder_hour": 18})
        self.restart()
        trip_id = self.new_trip()
        (_, ha), = self.people(1)
        self.signup(trip_id, ha)
        self.set_now("2027-04-30T16:59:59Z")
        self.tick()
        self.assertEqual(self.reminders(), [])
        self.set_now("2027-04-30T17:00:00Z")  # 18:00 London
        self.tick()
        self.assertEqual(len(self.reminders()), 1)


class ExpiringMailTests(ReminderBase, FailingSenderMixin):
    def test_unsent_offers_stop_at_the_start(self):
        trip_id = self.new_trip(places=1)
        (_, ha), (_, hb) = self.people(2)
        self.signup(trip_id, ha)
        self.signup(trip_id, hb)
        self.set_now(LATE)
        self.restart(**self.failing_sender_env())
        self.dropout(trip_id, ha)  # b's offer fails and is retried...
        self.set_now("2027-05-01T07:00:00Z")
        self.tick()
        with self.app.store.read() as state:
            offer = next(e for e in state["mail"] if e["message"]["kind"] == "offer")
            self.assertFalse(offer["gave_up"])
            self.assertGreater(offer["attempts"], 1)
        self.set_now(FUTURE)  # ...until the trip starts, well inside 24 hours
        self.tick()
        with self.app.store.read() as state:
            offer = next(e for e in state["mail"] if e["message"]["kind"] == "offer")
            self.assertTrue(offer["gave_up"])
            attempts = offer["attempts"]
        self.set_now("2027-05-01T09:00:00Z")
        self.tick()
        with self.app.store.read() as state:
            offer = next(e for e in state["mail"] if e["message"]["kind"] == "offer")
            self.assertEqual(offer["attempts"], attempts)
        failures = call(self.app, "GET", "/mail/failures", headers=self.boss)[1]["failures"]
        self.assertIn("offer", [f["kind"] for f in failures])

    def test_untried_mail_past_its_start_is_dropped(self):
        trip_id = self.new_trip()
        with self.app.store.transaction() as state:
            self.app.mailer.queue(state, "offer", "w0@example.org", self.app.clock.now(),
                                  trip_id=trip_id, expires_at=clock.parse_utc(FUTURE))
        self.set_now(FUTURE)
        self.app.mailer.flush()
        with self.app.store.read() as state:
            self.assertEqual(state["mail"], [])
        self.assertEqual([m for m in self.outbox() if m["kind"] == "offer"], [])

    def test_cancelling_withdraws_unsent_reminders(self):
        trip_id = self.new_trip()
        (_, ha), = self.people(1)
        self.signup(trip_id, ha)
        self.set_now(REMINDER_AT)
        self.restart(**self.failing_sender_env())  # the reminder fails and waits for a retry
        call(self.app, "POST", f"/trips/{trip_id}/cancel", {}, headers=self.boss)
        with self.app.store.read() as state:
            reminder = next(e for e in state["mail"] if e["message"]["kind"] == "reminder")
            self.assertTrue(reminder["gave_up"])


class ExportImportBase(ReminderBase, FailingSenderMixin):
    def export(self, app=None, who=None):
        status, body = call(app or self.app, "GET", "/export", headers=who or self.boss)
        self.assertEqual(status, 200, body)
        return body

    def build_club(self):
        """A small club with every kind of record in it."""
        trip_id = self.new_trip(places=2)
        other = self.new_trip(title="Edale", starts_at="2027-06-05T08:00:00Z")
        (a, ha), (b, hb), (c, hc), (d, hd) = self.people(4)
        self.signup(trip_id, ha, guest_name="Sam")
        self.signup(trip_id, hc)
        self.signup(trip_id, hb)
        self.signup(other, hd)
        call(self.app, "POST", f"/members/{d}/erase", {}, headers=self.boss)
        call(self.app, "POST", "/trips", {"title": "Gone", "starts_at": FUTURE, "places": 3}, headers=self.boss)
        call(self.app, "POST", "/trips/3/cancel", {}, headers=self.boss)
        self.set_now(REMINDER_AT)
        self.tick()  # a reminder goes to a
        # A failure that is still being retried, and a login link that fails.
        self.restart(**self.failing_sender_env())
        self.patch(trip_id, {"title": "Kinder Scout circuit"})
        self.dropout(trip_id, hb)
        call(self.app, "POST", "/login/request", {"email": "w0@example.org"})
        return trip_id, other

    def import_into_fresh_dir(self, document, now=REMINDER_AT, **env):
        new_tmp = tempfile.mkdtemp(prefix="club-import-")
        self.addCleanup(shutil.rmtree, new_tmp, True)
        path = os.path.join(new_tmp, "export.json")
        with open(path, "w") as f:
            json.dump(document, f)
        self.data_dir = os.path.join(new_tmp, "data")
        self.set_now(now)
        return self.restart(IMPORT_FILE=path, **env), path


class ExportTests(ExportImportBase):
    def test_organisers_only(self):
        (_, ha), = self.people(1)
        self.assertEqual(call(self.app, "GET", "/export", headers=ha)[0], 403)
        self.assertEqual(call(self.app, "GET", "/export")[0], 401)

    def test_shape_and_exclusions(self):
        trip_id, _ = self.build_club()
        doc = self.export()
        self.assertEqual(set(doc), {"format_version", "members", "trips", "log", "mail_failures"})
        self.assertEqual(doc["format_version"], 1)
        self.assertEqual([m["id"] for m in doc["members"]], [1, 2, 3, 4, 5])
        erased = doc["members"][4]
        self.assertEqual((erased["email"], erased["name"], erased["erased"], erased["active"]), (None, "", True, False))
        trip = doc["trips"][0]
        self.assertEqual(trip["title"], "Kinder Scout circuit")
        self.assertEqual(trip["going"], [{"member_id": 2, "guest_name": "Sam"}])
        self.assertEqual(trip["waiting"], [{"member_id": 4, "guest_name": None, "offer_sent": False}])
        self.assertEqual(trip["contacts"], [1])
        self.assertEqual(trip["reminders_sent"], {"2": FUTURE})
        self.assertTrue(doc["trips"][2]["cancelled"])
        self.assertEqual(doc["trips"][1]["going"], [])  # the erased member's place was freed
        actions = [e["action"] for e in doc["log"]]
        self.assertIn("member_erased", actions)
        self.assertEqual(actions[-1], "dropout")
        self.assertEqual(doc["log"][-1]["member"], "w1@example.org")
        kinds = {f["kind"] for f in doc["mail_failures"]}
        self.assertIn("dropout", kinds)
        self.assertNotIn("login", kinds)
        text = json.dumps(doc)
        for secret in ("session", "token", "login_links", "throttle", "timezone", "Subject:"):
            self.assertNotIn(secret, text)


class ImportTests(ExportImportBase):
    def test_round_trip_sends_nothing_and_keeps_working(self):
        trip_id, other = self.build_club()
        before = self.export()
        app, _ = self.import_into_fresh_dir(before)
        self.assertEqual(self.export(app, self.log_in(app, ORGANISER)), before)
        mail = [m for m in self.outbox() if m["kind"] != "login"]
        self.assertEqual(mail, [])  # nothing old is sent again
        self.tick()
        self.assertEqual([m for m in self.outbox() if m["kind"] != "login"], [])

        # Imported failures are kept as they were and not retried.
        self.set_now("2027-04-29T09:00:00Z")
        self.tick()
        boss = self.log_in(app, ORGANISER)
        failures = call(app, "GET", "/mail/failures", headers=boss)[1]["failures"]
        self.assertEqual([f["attempts"] for f in failures], [f["attempts"] for f in before["mail_failures"]])

        # The service works: logins, sign-ups, the waiting list, new ids, reminders.
        self.boss = boss
        hc = self.log_in(app, "w2@example.org")
        self.assertEqual(self.signup(trip_id, hc), (200, {"status": "waiting", "position": 1}))
        status, body = self.add(app, boss, "new@example.org", name="New Person")
        self.assertEqual((status, body["id"]), (201, 6))
        newcomer = self.log_in(app, "new@example.org")
        self.assertEqual(self.signup(trip_id, newcomer), (200, {"status": "waiting", "position": 2}))
        hb = self.log_in(app, "w1@example.org")
        self.assertEqual(self.signup(other, hb), (200, {"status": "going"}))
        self.assertEqual(self.new_trip(), 4)
        self.assertEqual(self.export(app)["log"][: len(before["log"])], before["log"])

    def test_reminders_still_due_go_from_the_new_server(self):
        trip_id = self.new_trip()
        (_, ha), = self.people(1)
        self.signup(trip_id, ha)
        app, path = self.import_into_fresh_dir(self.export(), now="2027-04-28T10:00:00Z")
        self.assertEqual(self.reminders(), [])
        self.set_now(REMINDER_AT)
        self.tick()
        self.assertEqual(len(self.reminders("w0@example.org")), 1)
        self.restart(IMPORT_FILE=path)  # IMPORT_FILE left set: ignored, nothing repeats
        self.tick()
        self.assertEqual(len(self.reminders()), 1)

    def test_never_overwrites_existing_data(self):
        self.new_trip()
        doc = self.export()
        doc["trips"] = []
        path = os.path.join(self.tmp, "export.json")
        with open(path, "w") as f:
            json.dump(doc, f)
        app = self.restart(IMPORT_FILE=path)
        with app.store.read() as state:
            self.assertEqual(len(state["trips"]), 1)

    def test_bad_file_stops_start_and_names_the_problem(self):
        doc = self.export()
        doc["trips"] = [{"id": 1, "title": "X", "starts_at": FUTURE, "places": 2, "cancelled": False,
                         "contacts": [1], "going": [{"member_id": 99}], "waiting": []}]
        with self.assertRaises(ConfigError) as caught:
            self.import_into_fresh_dir(doc)
        self.assertIn("IMPORT_FILE", str(caught.exception))
        self.assertIn("trips[0].going[0]", str(caught.exception))
        self.assertFalse(os.path.exists(os.path.join(self.data_dir, "state.json")))  # nothing half-loaded
