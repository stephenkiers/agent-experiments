from club.main import build_app

from .support import BOSS, ClubTest


class Timed(ClubTest):
    def setUp(self):
        super().setUp()
        self.ann, self.bob = self.member("ann"), self.member("bob")

    def test_reminder_at_nine_club_time_once(self):
        trip = self.trip()
        self.ann.join(trip)
        self.mail()
        self.tick("2027-04-29T07:59:59Z")  # 08:59 in London, summer time
        self.assertEqual(self.to("reminder"), [])
        self.tick("2027-04-29T08:00:00Z")
        reminders = self.mail("reminder")
        self.assertEqual(len(reminders), 1)
        self.assertIn("09:00", reminders[0]["body"])
        self.tick("2027-04-29T10:00:00Z")
        self.assertEqual(self.to("reminder"), [])
        self.bob.join(trip)  # late joiner gets it at once
        self.assertEqual(self.to("reminder"), ["bob"])
        self.bob.post(trip, "dropout")
        self.bob.join(trip)
        self.assertEqual(self.to("reminder"), [])

    def test_moving_a_trip_tells_people_and_reminds_again(self):
        trip = self.trip()
        self.ann.join(trip)
        self.tick("2027-04-29T09:00:00Z")
        self.mail()
        self.call("PATCH", "/trips/%d" % trip, {"starts_at": "2027-04-30T08:00:00Z"}, self.boss)
        mail = self.mail()
        self.assertEqual(sorted(m["kind"] for m in mail), ["change", "reminder"])

    def test_empty_place_alert_once(self):
        trip = self.trip()
        self.ann.join(trip)
        self.tick("2027-05-01T01:59:00Z")
        self.assertEqual(self.to("empty-place"), [])
        self.tick("2027-05-01T02:00:00Z")
        self.assertEqual(self.to("empty-place"), ["boss"])
        self.call("PATCH", "/trips/%d" % trip, {"starts_at": "2027-05-03T08:00:00Z"}, self.boss)
        self.tick("2027-05-03T03:00:00Z")
        self.assertEqual(self.to("empty-place"), [])

    def test_cancelled_trip(self):
        trip = self.trip(places=1)
        self.ann.join(trip)
        self.bob.join(trip)
        self.mail()
        self.call("POST", "/trips/%d/cancel" % trip, who=self.boss)
        self.assertEqual(self.to("cancelled"), ["ann", "bob"])
        self.tick("2027-05-01T03:00:00Z")
        self.assertEqual(self.mail(), [])
        self.assertTrue(self.call("GET", "/trips", who=self.ann.session)["trips"][0]["cancelled"])

    def test_missed_reminders_are_sent_after_a_restart(self):
        trip = self.trip()
        self.ann.join(trip)
        self.mail()
        self.set_now("2027-04-30T09:00:00Z")
        self.app = build_app(self.data, BOSS)
        self.app.mailer.start()
        self.tick()
        self.assertEqual(self.to("reminder"), ["ann"])

    def test_failed_mail_is_kept(self):
        def broken(message):
            raise OSError("mail service down")

        working, self.app.mailer.send = self.app.mailer.send, broken
        self.ann.join(self.trip())
        self.assertEqual(self.mail(), [])
        self.app.mailer.send = working
        self.app.mailer._retry.clear()
        self.app.mailer.wake()
        for _ in range(200):
            with self.app.transaction() as tx:
                if not tx.one("SELECT 1 FROM mail"):
                    break
        self.assertEqual(self.to("booking"), ["ann"])
