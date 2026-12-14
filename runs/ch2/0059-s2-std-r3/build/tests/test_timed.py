import threading
import time

from club.scheduler import Scheduler
from tests.support import ORGANISER, ClubTest

# The trip starts 2027-05-10T08:00Z. London is on summer time, an hour ahead of UTC.
REMINDER_DUE = "2027-05-08T08:00:00Z"
ALERT_DUE = "2027-05-10T02:00:00Z"


class ReminderTests(ClubTest):
    def setUp(self) -> None:
        super().setUp()
        _, self.ann_email, self.ann = self.member("Ann Lee")
        _, self.bob_email, self.bob = self.member("Bob Ray")
        self.ride = self.trip(places=1)
        self.signup(self.ride, self.ann)
        self.signup(self.ride, self.bob)

    def reminded(self) -> list[str]:
        self.app.run_due()
        return [m.to for m in self.mails("reminder")]

    def test_sent_at_nine_club_time_two_days_before_to_people_going_once(self) -> None:
        self.set_time("2027-05-08T07:59:59Z")
        self.assertEqual(self.reminded(), [])
        self.set_time(REMINDER_DUE)
        self.assertEqual(self.reminded(), [self.ann_email])
        self.assertEqual(self.reminded(), [self.ann_email])
        self.assertIn("at 09:00", self.mails("reminder")[0].body)

    def test_late_arrival_is_reminded_at_once_and_never_twice(self) -> None:
        self.set_time(REMINDER_DUE)
        self.reminded()
        self.dropout(self.ride, self.ann)
        self.assertEqual(self.reminded(), [self.ann_email, self.bob_email])
        self.signup(self.ride, self.ann)
        self.dropout(self.ride, self.bob)
        self.assertEqual(self.reminded(), [self.ann_email, self.bob_email])

    def test_a_new_start_time_is_reminded_again(self) -> None:
        self.set_time(REMINDER_DUE)
        self.reminded()
        body = {"starts_at": "2027-05-10T10:00:00Z"}
        self.call("PATCH", f"/trips/{self.ride}", body, self.boss)
        self.assertEqual(self.reminded(), [self.ann_email, self.ann_email])

    def test_empty_place_alerts_contacts_once_even_with_people_waiting(self) -> None:
        self.set_time("2027-05-09T09:00:00Z")
        self.dropout(self.ride, self.ann)
        self.app.run_due()
        self.assertEqual(self.mails("empty_place"), [])
        self.set_time(ALERT_DUE)
        self.app.run_due()
        self.app.run_due()
        self.assertEqual([m.to for m in self.mails("empty_place")], [ORGANISER])

    def test_alert_goes_to_the_club_contact_when_no_contact_is_left(self) -> None:
        (self.data / "config.json").write_text('{"club_contact": "club@example.org"}')
        self.start_server()
        other = self.trip(places=2, title="Coast")
        self.call("PATCH", f"/trips/{other}", {"contacts": []}, self.boss)
        self.set_time(ALERT_DUE)
        self.app.run_due()
        alerts = [m for m in self.mails("empty_place") if "Coast" in m.subject]
        self.assertEqual([m.to for m in alerts], ["club@example.org"])

    def test_restart_keeps_data_and_does_not_resend(self) -> None:
        self.set_time(REMINDER_DUE)
        self.reminded()
        self.start_server()
        self.assertEqual(self.reminded(), [self.ann_email])

    def test_background_thread_sends_within_two_seconds_without_a_request(self) -> None:
        gave_up = threading.Event()
        scheduler = Scheduler(self.app, on_give_up=gave_up.set)
        scheduler.start()
        self.addCleanup(scheduler.stop)
        self.set_time(REMINDER_DUE)
        deadline = time.monotonic() + 2
        while not self.mails("reminder") and time.monotonic() < deadline:
            time.sleep(0.05)
        self.assertEqual([m.to for m in self.mails("reminder")], [self.ann_email])
        self.assertFalse(gave_up.is_set())
