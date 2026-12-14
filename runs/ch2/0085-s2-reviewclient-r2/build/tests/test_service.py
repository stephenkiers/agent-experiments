"""Run with ./check (lint, types and tests) or:  python3 -m unittest discover -s tests

Drives the whole service through App.handle and the HTTP handler, with the clock
moved via DATA_DIR/now.txt. No network port is needed.
"""

import io
import json
import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from club.app import App
from club.errors import ConfigError, SendError, StartupError
from club.http import make_handler, read_environment

START = "2027-05-10T08:00:00Z"


class BrokenSender:
    def send(self, message_id, message):
        raise SendError("mail service is down")


class ServiceTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir)
        self.clock("2027-05-01T08:00:00Z")
        self.app = App(self.dir, "boss@club.test")
        self.addCleanup(self.app.close)
        self.boss = self.login("boss@club.test")

    # -- helpers
    def clock(self, time):
        with open(os.path.join(self.dir, "now.txt"), "w") as f:
            f.write(time)

    def call(self, method, path, body=None, who=None, status=None):
        auth = f"Bearer {who['session']}" if who else None
        code, reply = self.app.handle(method, path, body, auth)
        if status is None:
            self.assertLess(code, 300, reply)
        else:
            self.assertEqual(code, status, reply)
        return reply

    def mails(self, kind=None, to=None):
        outbox = os.path.join(self.dir, "outbox")
        found = []
        for name in sorted(os.listdir(outbox)):
            with open(os.path.join(outbox, name)) as f:
                found.append(json.load(f))
        return [m for m in found
                if (kind is None or m["kind"] == kind) and (to is None or m["to"] == to)]

    def login(self, email):
        self.call("POST", "/login/request", {"email": email})
        token = self.mails("login", email)[-1]["body"].split("?token=")[1].split()[0]
        return self.call("POST", "/login", {"token": token})

    def member(self, name, organiser=False):
        email = f"{name.split()[0].lower()}@club.test"
        self.call("POST", "/members", {"email": email, "name": name, "phone": "07700 900000",
                                       "organiser": organiser}, self.boss)
        return dict(self.login(email), email=email)

    def trip(self, places=1, starts_at=START):
        return self.call("POST", "/trips", {"title": "Ridge walk", "starts_at": starts_at,
                                            "places": places}, self.boss)["id"]

    def signup(self, trip, who, **body):
        return self.call("POST", f"/trips/{trip}/signup", body, who)

    def dropout(self, trip, who, **body):
        return self.call("POST", f"/trips/{trip}/dropout", body, who)

    def show(self, trip, who=None):
        return self.call("GET", f"/trips/{trip}", who=who or self.boss)

    def going(self, trip):
        return [p["member_id"] for p in self.show(trip)["going"]]

    # -- logging in and members
    def test_login_reply_does_not_reveal_members_and_is_limited(self):
        stranger = self.call("POST", "/login/request", {"email": "nobody@x.test"})
        for _ in range(4):
            self.assertEqual(stranger, self.call("POST", "/login/request", {"email": "BOSS@club.test "}))
        self.assertEqual(len(self.mails("login")), 3)

    def test_link_is_reusable_for_seven_days(self):
        token = self.mails("login")[0]["body"].split("?token=")[1].split()[0]
        self.call("POST", "/login", {"token": token})
        self.clock("2027-05-08T07:59:59Z")  # just inside the seven days
        self.call("POST", "/login", {"token": token})
        self.clock("2027-05-08T08:00:00Z")
        self.call("POST", "/login", {"token": token}, status=401)

    def test_duplicate_address_and_last_organiser(self):
        self.member("Ann Lee")
        self.call("POST", "/members", {"email": " ANN@club.test", "name": "A"}, self.boss, status=409)
        self.call("DELETE", f"/members/{self.boss['member_id']}", who=self.boss, status=409)

    def test_removed_member_is_logged_out_and_place_passes_on(self):
        ann, bob = self.member("Ann Lee"), self.member("Bob Ray")
        trip = self.trip()
        self.signup(trip, ann)
        self.signup(trip, bob)
        before = len(self.mails(to=ann["email"]))
        self.call("DELETE", f"/members/{ann['member_id']}", who=self.boss)
        self.call("GET", "/trips", who=ann, status=401)
        self.assertEqual(self.going(trip), [bob["member_id"]])
        self.assertEqual(len(self.mails(to=ann["email"])), before)

    # -- places
    def test_waiting_list_moves_up_in_order(self):
        ann, bob, cat = self.member("Ann Lee"), self.member("Bob Ray"), self.member("Cat Fox")
        trip = self.trip()
        self.assertEqual(self.signup(trip, ann), {"status": "going"})
        self.assertEqual(self.signup(trip, bob), {"status": "waiting", "position": 1})
        self.assertEqual(self.signup(trip, cat), {"status": "waiting", "position": 2})
        self.dropout(trip, ann)
        self.assertEqual(self.going(trip), [bob["member_id"]])
        self.assertEqual(len(self.mails("promoted", bob["email"])), 1)

    def test_pair_is_passed_over_but_keeps_first_place_in_line(self):
        ann, bob, cat, dan = (self.member(n) for n in ("Ann Lee", "Bob Ray", "Cat Fox", "Dan Orr"))
        trip = self.trip(places=2)
        self.signup(trip, ann)
        self.signup(trip, bob)
        self.signup(trip, cat, guest_name="Pat")
        self.signup(trip, dan)
        self.dropout(trip, ann)
        self.assertEqual(self.going(trip), [bob["member_id"], dan["member_id"]])
        self.dropout(trip, bob)
        self.dropout(trip, dan)
        self.assertEqual(self.going(trip), [cat["member_id"]])
        self.assertEqual(self.show(trip)["places_taken"], 2)

    def test_guest_that_does_not_fit_leaves_booking_alone(self):
        ann = self.member("Ann Lee")
        trip = self.trip()
        self.signup(trip, ann)
        self.call("POST", f"/trips/{trip}/signup", {"guest_name": "Pat"}, ann, status=409)
        self.assertEqual(self.show(trip)["places_taken"], 1)

    def test_reducing_places_throws_nobody_off(self):
        ann, bob, cat = self.member("Ann Lee"), self.member("Bob Ray"), self.member("Cat Fox")
        trip = self.trip(places=2)
        self.signup(trip, ann)
        self.signup(trip, bob)
        self.call("PATCH", f"/trips/{trip}", {"places": 1}, self.boss)
        self.assertEqual(self.signup(trip, cat)["status"], "waiting")
        self.dropout(trip, ann)
        self.assertEqual(self.going(trip), [bob["member_id"]])

    def test_late_window_offers_to_everyone_and_first_accept_wins(self):
        ann, bob, cat, dan = (self.member(n) for n in ("Ann Lee", "Bob Ray", "Cat Fox", "Dan Orr"))
        trip = self.trip()
        for who in (ann, bob, cat):
            self.signup(trip, who)
        self.clock("2027-05-09T12:00:00Z")
        self.dropout(trip, ann)
        self.assertEqual(self.going(trip), [])
        self.assertEqual(len(self.mails("place_free")), 2)
        self.assertEqual(len(self.mails("organiser_alert", "boss@club.test")), 1)
        self.assertEqual(self.signup(trip, dan)["status"], "waiting")
        self.call("POST", f"/trips/{trip}/accept", {}, cat)
        self.call("POST", f"/trips/{trip}/accept", {}, bob, status=409)
        self.assertEqual(self.going(trip), [cat["member_id"]])

    def test_nothing_changes_once_started(self):
        ann = self.member("Ann Lee")
        trip = self.trip()
        self.signup(trip, ann)
        self.clock(START)
        self.call("POST", f"/trips/{trip}/dropout", {}, ann, status=409)
        self.assertEqual(self.going(trip), [ann["member_id"]])
        self.assertEqual(self.call("GET", "/trips", who=ann)["trips"], [])

    def test_organiser_on_behalf_and_over_limit_are_logged(self):
        ann, bob = self.member("Ann Lee"), self.member("Bob Ray")
        trip = self.trip()
        self.call("POST", f"/trips/{trip}/signup", {"member_id": bob["member_id"]}, ann, status=403)
        self.signup(trip, self.boss, member_id=ann["member_id"])
        self.signup(trip, self.boss, member_id=bob["member_id"], over_limit=True)
        self.assertEqual(self.show(trip)["places_taken"], 2)
        self.assertIn("An organiser", self.mails("signed_up", bob["email"])[0]["body"])
        entry = self.call("GET", "/log", who=self.boss)["log"][-1]
        self.assertEqual((entry["by"], entry["member_id"]), (self.boss["member_id"], bob["member_id"]))

    def test_members_see_short_names_and_no_phone_numbers(self):
        ann, bob, cat = self.member("Ann Lee"), self.member("Mary Oakes"), self.member("Cat Fox")
        trip = self.trip(places=3)
        self.signup(trip, ann)
        self.signup(trip, bob, guest_name="Secret Guest")
        self.assertEqual(self.show(trip, ann)["going"], ["Mary O. + guest"])
        outsider = self.show(trip, cat)
        self.assertNotIn("going", outsider)
        self.assertNotIn("07700", json.dumps([self.show(trip, ann), outsider]))

    # -- reminders, changes and mail
    def test_reminder_is_sent_once_at_nine_club_time(self):
        ann, bob = self.member("Ann Lee"), self.member("Bob Ray")
        trip = self.trip(places=2)
        self.signup(trip, ann)
        self.clock("2027-05-08T07:59:59Z")
        self.app.run_due_work()
        self.assertEqual(self.mails("reminder"), [])
        self.clock("2027-05-08T08:00:00Z")  # 09:00 British Summer Time
        self.app.run_due_work()
        restarted = App(self.dir, "boss@club.test")
        self.addCleanup(restarted.close)
        restarted.run_due_work()
        self.assertEqual(len(self.mails("reminder")), 1)
        self.signup(trip, bob)  # late, so straight away
        self.assertEqual(len(self.mails("reminder", bob["email"])), 1)

    def test_new_time_sends_news_and_a_new_reminder(self):
        ann = self.member("Ann Lee")
        trip = self.trip()
        self.signup(trip, ann)
        self.clock("2027-05-08T09:00:00Z")
        self.app.run_due_work()
        self.call("PATCH", f"/trips/{trip}", {"starts_at": "2027-05-20T08:00:00Z"}, self.boss)
        self.assertIn("09:00", self.mails("changed")[0]["body"])
        self.clock("2027-05-18T09:00:00Z")
        self.app.run_due_work()
        self.assertEqual(len(self.mails("reminder")), 2)

    def test_cancelled_trip_stays_listed_and_replies_go_to_contacts(self):
        ann = self.member("Ann Lee")
        trip = self.trip()
        self.signup(trip, ann)
        self.call("POST", f"/trips/{trip}/cancel", {"reason": "Storm"}, self.boss)
        self.assertTrue(self.call("GET", "/trips", who=ann)["trips"][0]["cancelled"])
        mail = self.mails("cancelled", ann["email"])[0]
        self.assertIn("Storm", mail["body"])
        self.assertEqual(mail["reply_to"], ["boss@club.test"])

    def test_broken_mail_does_not_lose_the_signup(self):
        ann = self.member("Ann Lee")
        trip = self.trip()
        working, self.app.club.mailer.sender = self.app.club.mailer.sender, BrokenSender()
        self.assertEqual(self.signup(trip, ann)["status"], "going")
        failures = self.call("GET", "/mail/failures", who=self.boss)["failures"]
        self.assertEqual([f["to"] for f in failures], [ann["email"]])
        self.app.club.mailer.sender = working
        self.clock("2027-05-01T08:05:00Z")
        self.app.run_due_work()
        self.assertEqual(len(self.mails("signed_up", ann["email"])), 1)
        self.assertEqual(self.call("GET", "/mail/failures", who=self.boss)["failures"], [])

    # -- settings and startup
    def config(self, text):
        with open(os.path.join(self.dir, "config.json"), "w") as f:
            f.write(text)

    def test_every_email_has_a_reply_to(self):
        ann = self.member("Ann Lee")
        trip = self.trip()
        self.call("PATCH", f"/trips/{trip}", {"contacts": []}, self.boss)
        self.signup(trip, ann)
        self.assertTrue(all(m["reply_to"] for m in self.mails()))
        self.assertEqual(self.mails("signed_up")[0]["reply_to"], ["boss@club.test"])

    def test_bad_config_stops_the_start(self):
        for text in ('{"late_window_hours": "48"}', '{"late_window_hour": 48}', "{", "[]",
                     '{"club_contact": ""}', '{"timezone": "Mars/Base"}',
                     '{"reminder_hour": 24}', '{"site_url": "club"}',
                     '{"reminder_days": 1, "reminder_days": 2}'):
            with self.subTest(text):
                self.config(text)
                with self.assertRaises(ConfigError) as caught:
                    App(self.dir, "boss@club.test")
                self.assertNotIn("\n", str(caught.exception))

    def test_config_broken_while_running_keeps_the_last_good_settings(self):
        self.config('{"late_window_hours": 48}')
        self.assertEqual(self.app.club.settings().late_window_hours, 48)
        self.config('{"late_window_hours": "12"}')
        with self.assertLogs("club", "ERROR"):
            self.assertEqual(self.app.club.settings().late_window_hours, 48)

    def test_failed_first_start_leaves_no_empty_club_contact(self):
        empty = os.path.join(self.dir, "fresh")
        with self.assertRaises(StartupError):
            App(empty)
        self.assertFalse(os.path.exists(os.path.join(empty, "config.json")))
        App(empty, "boss@club.test").close()
        with open(os.path.join(empty, "config.json")) as f:
            self.assertEqual(json.load(f)["club_contact"], "boss@club.test")

    def test_environment_is_checked(self):
        good = {"PORT": "8000", "DATA_DIR": "data", "ORGANISER_EMAIL": "a@b.test"}
        self.assertEqual(read_environment(good), (8000, "data", "a@b.test", ""))
        for bad in ({"PORT": "0"}, {"PORT": "70000"}, {"PORT": "x"}, {"DATA_DIR": ""},
                    {"ORGANISER_EMAIL": "nobody"}):
            with self.subTest(bad), self.assertRaises(StartupError):
                read_environment(dict(good, **bad))

    def test_long_lists_are_paged(self):
        self.member("Ann Lee")
        self.assertEqual(len(self.call("GET", "/members?limit=1", who=self.boss)["members"]), 1)
        newest = self.call("GET", "/log?limit=1", who=self.boss)["log"]
        self.assertEqual([e["action"] for e in newest], ["member_added"])
        self.call("GET", "/members?limit=x", who=self.boss, status=400)

    # -- the HTTP layer
    def http(self, raw):
        class Socket:
            def __init__(self):
                self.sent = b""

            def makefile(self, *args):
                return io.BytesIO(raw)

            def sendall(self, data):
                self.sent += bytes(data)

            def settimeout(self, value):
                pass

        sock = Socket()
        make_handler(self.app)(sock, ("127.0.0.1", 1), None)
        head, _, body = sock.sent.partition(b"\r\n\r\n")
        return int(head.split()[1]), json.loads(body)

    def test_http(self):
        self.assertEqual(self.http(b"GET /health HTTP/1.1\r\n\r\n"), (200, {"ok": True}))
        self.assertEqual(self.http(b"GET /trips HTTP/1.1\r\n\r\n")[0], 401)
        self.assertEqual(self.http(b"PUT /trips HTTP/1.1\r\n\r\n")[0], 501)
        bad = b"POST /login HTTP/1.1\r\nContent-Length: 2\r\n\r\n[]"
        status, reply = self.http(bad)
        self.assertEqual(status, 400)
        self.assertIn("request_id", reply)


if __name__ == "__main__":
    unittest.main()
