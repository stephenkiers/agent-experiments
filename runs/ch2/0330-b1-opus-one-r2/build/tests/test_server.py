"""End-to-end tests of the service, from request to saved state and outbox.

Run with:  python3 -m unittest discover -s tests -v
"""

import glob
import json
import os
import shutil
import sys
import tempfile
import threading
import time
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))  # for failing_sender

import server  # noqa: E402
from club.api import Api  # noqa: E402
from club.errors import ApiError  # noqa: E402
BOSS = "boss@club.example"


class Server:
    """The real service, run in-process: requests go through the same Api.handle that
    the HTTP layer uses, and the timed-work thread runs as it does in production.
    (In-process so the tests also run where opening a port isn't allowed.)
    "Stopping" abandons the instance without any shutdown, like a killed process."""

    def __init__(self, data_dir, **env):
        self.data_dir = data_dir
        full_env = dict(os.environ, PORT="8000", DATA_DIR=data_dir, ORGANISER_EMAIL=BOSS, **env)
        for key in ("MAIL_SENDER", "AUTH", "IMPORT_FILE"):
            if key not in env:
                full_env.pop(key, None)
        try:
            _settings, self.club, self.mailer = server.build(full_env)
        except server.ConfigError as e:
            raise RuntimeError(str(e)) from e
        self.api = Api(self.club, self.mailer)
        self.stopped = threading.Event()
        threading.Thread(target=server.run_timed_work, args=(self.club, self.mailer, self.stopped),
                         daemon=True).start()

    def call(self, method, path, body=None, session=None, headers=None):
        all_headers = dict(headers or {})
        if session:
            all_headers["Authorization"] = f"Bearer {session}"
        raw = json.dumps(body) if body is not None else ""
        try:
            return self.api.handle(method, path, all_headers, raw)
        except ApiError as e:
            return e.status, {"error": e.code, "message": e.message}

    def stop(self):
        self.stopped.set()


class ClubTestCase(unittest.TestCase):
    def setUp(self):
        self.data_dir = tempfile.mkdtemp()
        self.set_now("2027-04-01T10:00:00Z")
        self.server = Server(self.data_dir)
        self.boss = self.login(BOSS)

    def tearDown(self):
        self.server.stop()
        shutil.rmtree(self.data_dir)

    # helpers

    def set_now(self, when):
        with open(os.path.join(self.data_dir, "now.txt"), "w") as f:
            f.write(when)

    def outbox(self, to=None, kind=None):
        mails = []
        for path in sorted(glob.glob(os.path.join(self.data_dir, "outbox", "*.json"))):
            with open(path) as f:
                mail = json.load(f)
            if (to is None or mail["to"] == to) and (kind is None or mail["kind"] == kind):
                mails.append(mail)
        return mails

    def wait_for_mail(self, to, kind, count=1, seconds=3):
        deadline = time.time() + seconds
        while time.time() < deadline:
            if len(self.outbox(to, kind)) >= count:
                return self.outbox(to, kind)
            time.sleep(0.1)
        self.fail(f"no {kind} mail for {to}")

    def login(self, email):
        self.assertEqual(self.server.call("POST", "/login/request", {"email": email})[0], 200)
        body = self.outbox(email.lower(), "login")[-1]["body"]
        token = body.split("login?token=")[1].split()[0]
        status, reply = self.server.call("POST", "/login", {"token": token})
        self.assertEqual(status, 200, reply)
        return reply["session"]

    def add_member(self, email, name="Mary Oliver", phone="0123", organiser=False):
        status, reply = self.server.call("POST", "/members", {
            "email": email, "name": name, "phone": phone, "organiser": organiser},
            session=self.boss)
        self.assertEqual(status, 201, reply)
        return reply["id"], self.login(email)

    def new_trip(self, places=2, starts_at="2027-05-01T08:00:00Z"):
        status, reply = self.server.call("POST", "/trips", {
            "title": "Ridge walk", "starts_at": starts_at, "places": places}, session=self.boss)
        self.assertEqual(status, 201, reply)
        return reply["id"]

    def signup(self, trip, session, **body):
        return self.server.call("POST", f"/trips/{trip}/signup", body, session=session)

    def trip(self, trip, session):
        return self.server.call("GET", f"/trips/{trip}", session=session)[1]


class LoginTests(ClubTestCase):
    def test_unknown_address_gets_same_reply_and_no_mail(self):
        status, _ = self.server.call("POST", "/login/request", {"email": "nobody@x.org"})
        self.assertEqual(status, 200)
        self.assertEqual(self.outbox("nobody@x.org"), [])

    def test_rate_limit_three_per_hour(self):
        self.add_member("m@x.org")  # uses one link
        for _ in range(4):
            self.assertEqual(self.server.call("POST", "/login/request", {"email": "M@x.org "})[0], 200)
        self.assertEqual(len(self.outbox("m@x.org", "login")), 3)

    def test_needs_session(self):
        status, reply = self.server.call("GET", "/trips")
        self.assertEqual((status, reply["error"]), (401, "not_logged_in"))

    def test_duplicate_address_refused(self):
        self.add_member("dup@x.org")
        status, reply = self.server.call("POST", "/members", {
            "email": " DUP@x.org", "name": "Other"}, session=self.boss)
        self.assertEqual((status, reply["error"]), (409, "email_taken"))


class PlacesTests(ClubTestCase):
    def test_full_trip_waiting_list_and_promotion(self):
        trip = self.new_trip(places=1)
        a_id, a = self.add_member("a@x.org", "Ann Archer")
        b_id, b = self.add_member("b@x.org", "Bob Baker")
        self.assertEqual(self.signup(trip, a)[1], {"status": "going"})
        self.assertEqual(self.signup(trip, b)[1], {"status": "waiting", "position": 1})
        self.assertEqual(self.signup(trip, b)[1], {"status": "waiting", "position": 1})
        self.assertEqual(self.server.call("POST", f"/trips/{trip}/dropout", {}, session=a)[1],
                         {"status": "none"})
        self.assertEqual(self.trip(trip, b)["me"]["status"], "going")
        self.assertTrue(self.outbox("b@x.org", "promoted"))
        # dropping out twice is fine
        self.assertEqual(self.server.call("POST", f"/trips/{trip}/dropout", {}, session=a)[0], 200)

    def test_guest_waiter_is_passed_over_for_single_place(self):
        trip = self.new_trip(places=2)
        _, a = self.add_member("a@x.org", "Ann Archer")
        _, b = self.add_member("b@x.org", "Bob Baker")
        _, c = self.add_member("c@x.org", "Cat Cole")
        _, d = self.add_member("d@x.org", "Dan Dale")
        self.signup(trip, a)
        self.signup(trip, b)
        self.assertEqual(self.signup(trip, c, guest_name="Partner")[1]["status"], "waiting")
        self.signup(trip, d)
        self.server.call("POST", f"/trips/{trip}/dropout", {}, session=a)
        self.assertEqual(self.trip(trip, d)["me"]["status"], "going")
        self.assertEqual(self.trip(trip, c)["me"], {"status": "waiting", "position": 1,
                                                    "guest_name": "Partner"})

    def test_adding_guest_to_full_trip_is_refused(self):
        trip = self.new_trip(places=1)
        _, a = self.add_member("a@x.org")
        self.signup(trip, a)
        status, reply = self.signup(trip, a, guest_name="Pat")
        self.assertEqual((status, reply["error"]), (409, "trip_full"))
        self.assertEqual(self.trip(trip, a)["me"]["guest_name"], None)

    def test_views_hide_phones_and_waiting_from_members(self):
        trip = self.new_trip(places=1)
        _, a = self.add_member("a@x.org", "Mary Jane Oliver")
        _, b = self.add_member("b@x.org", "Bob Baker")
        self.signup(trip, a, guest_name="Pat")  # needs 2, only 1 place -> waits
        self.signup(trip, b)
        seen_by_b = self.trip(trip, b)
        self.assertEqual(seen_by_b["going"], [{"name": "Bob B."}])
        self.assertNotIn("waiting_count", seen_by_b)
        seen_by_a = self.trip(trip, a)
        self.assertNotIn("going", seen_by_a)
        boss_view = self.trip(trip, self.boss)
        self.assertEqual(boss_view["waiting"][0]["phone"], "0123")
        self.assertEqual(boss_view["waiting_count"], 2)

    def test_last_place_rush_gives_exactly_one_place(self):
        import concurrent.futures
        trip = self.new_trip(places=1)
        sessions = [self.add_member(f"r{i}@x.org", f"Runner {i}")[1] for i in range(8)]
        with concurrent.futures.ThreadPoolExecutor(8) as pool:
            results = list(pool.map(lambda s: self.signup(trip, s)[1]["status"], sessions))
        self.assertEqual(results.count("going"), 1)
        boss_view = self.trip(trip, self.boss)
        self.assertEqual(len(boss_view["going"]), 1)
        self.assertEqual(len(boss_view["waiting"]), 7)


class LateWindowTests(ClubTestCase):
    def test_late_place_is_offered_and_first_to_accept_gets_it(self):
        trip = self.new_trip(places=1)
        _, a = self.add_member("a@x.org")
        _, b = self.add_member("b@x.org")
        _, c = self.add_member("c@x.org")
        self.signup(trip, a)
        self.signup(trip, b)
        self.signup(trip, c)
        self.set_now("2027-04-30T12:00:00Z")
        self.server.call("POST", f"/trips/{trip}/dropout", {}, session=a)
        self.assertEqual(self.trip(trip, b)["me"]["status"], "offered")
        self.assertTrue(self.outbox("b@x.org", "offer"))
        self.assertTrue(self.outbox("c@x.org", "offer"))
        self.assertTrue(self.outbox(BOSS, "contact_notice"))
        self.assertEqual(self.server.call("POST", f"/trips/{trip}/accept", {}, session=c)[1],
                         {"status": "going"})
        status, reply = self.server.call("POST", f"/trips/{trip}/accept", {}, session=b)
        self.assertEqual((status, reply["error"]), (409, "place_gone"))
        self.assertEqual(self.trip(trip, b)["me"]["status"], "waiting")


class ReminderTests(ClubTestCase):
    def test_reminder_sent_on_time_once(self):
        trip = self.new_trip(places=2, starts_at="2027-05-01T08:00:00Z")  # 09:00 London
        _, a = self.add_member("a@x.org")
        self.signup(trip, a)
        self.set_now("2027-04-29T07:59:00Z")  # 08:59 London, two days before
        time.sleep(1)
        self.assertEqual(self.outbox("a@x.org", "reminder"), [])
        self.set_now("2027-04-29T08:00:00Z")
        mail = self.wait_for_mail("a@x.org", "reminder", seconds=2)
        self.assertIn("09:00", mail[0]["body"])
        self.assertEqual(mail[0]["reply_to"], [BOSS])
        # drop out and rejoin: no second reminder for the same start time
        self.server.call("POST", f"/trips/{trip}/dropout", {}, session=a)
        self.signup(trip, a)
        time.sleep(1)
        self.assertEqual(len(self.outbox("a@x.org", "reminder")), 1)

    def test_late_signup_gets_reminder_at_once_and_time_change_resends(self):
        trip = self.new_trip(places=2, starts_at="2027-04-02T08:00:00Z")
        _, a = self.add_member("a@x.org")
        self.signup(trip, a)
        self.assertEqual(len(self.outbox("a@x.org", "reminder")), 1)
        self.server.call("PATCH", f"/trips/{trip}", {"starts_at": "2027-04-02T09:00:00Z"},
                         session=self.boss)
        self.assertEqual(len(self.outbox("a@x.org", "time_changed")), 1)
        self.assertEqual(len(self.outbox("a@x.org", "reminder")), 2)

    def test_started_trip_refuses_changes(self):
        trip = self.new_trip(places=2, starts_at="2027-04-02T08:00:00Z")
        _, a = self.add_member("a@x.org")
        self.signup(trip, a)
        self.set_now("2027-04-02T08:00:00Z")
        status, reply = self.server.call("POST", f"/trips/{trip}/dropout", {}, session=a)
        self.assertEqual((status, reply["error"]), (409, "trip_started"))
        self.assertEqual(self.trip(trip, a)["me"]["status"], "going")


class MemberTests(ClubTestCase):
    def test_switch_off_frees_place_and_logs_out(self):
        trip = self.new_trip(places=1)
        a_id, a = self.add_member("a@x.org")
        _, b = self.add_member("b@x.org")
        self.signup(trip, a)
        self.signup(trip, b)
        self.assertEqual(self.server.call("DELETE", f"/members/{a_id}", session=self.boss)[0], 200)
        self.assertEqual(self.server.call("GET", "/trips", session=a)[0], 401)
        self.assertEqual(self.trip(trip, b)["me"]["status"], "going")
        log = self.server.call("GET", "/log", session=self.boss)[1]["log"]
        self.assertIn({"at": "2027-04-01T10:00:00Z", "by": BOSS, "action": "member_switched_off",
                       "member": "a@x.org", "trip_id": None, "details": {}}, log)

    def test_last_organiser_cannot_be_switched_off(self):
        status, reply = self.server.call("DELETE", "/members/1", session=self.boss)
        self.assertEqual((status, reply["error"]), (409, "last_organiser"))

    def test_member_cannot_do_organiser_things(self):
        _, a = self.add_member("a@x.org")
        status, reply = self.server.call("POST", "/trips", {"title": "x", "starts_at":
                                         "2027-05-01T08:00:00Z", "places": 3}, session=a)
        self.assertEqual((status, reply["error"]), (403, "not_allowed"))


class PersistenceTests(ClubTestCase):
    def test_signup_survives_kill_and_export_import_round_trip(self):
        trip = self.new_trip(places=1)
        _, a = self.add_member("a@x.org")
        _, b = self.add_member("b@x.org")
        self.signup(trip, a, guest_name=None)
        self.signup(trip, b)
        self.server.stop()
        self.server = Server(self.data_dir)
        self.assertEqual(self.trip(trip, a)["me"]["status"], "going")

        exported = self.server.call("GET", "/export", session=self.boss)[1]
        export_path = os.path.join(self.data_dir, "export.json")
        with open(export_path, "w") as f:
            json.dump(exported, f)
        new_dir = tempfile.mkdtemp()
        try:
            shutil.copy(os.path.join(self.data_dir, "now.txt"), new_dir)
            second = Server(new_dir, IMPORT_FILE=export_path)
            try:
                again = second.call("GET", "/export", session=None, headers={})
                self.assertEqual(again[0], 401)
                self.assertEqual(glob.glob(os.path.join(new_dir, "outbox", "*.json")), [])
                copy = second.club.export(1)
                for key in ("members", "trips", "log", "mail_failures"):
                    self.assertEqual(copy[key], exported[key], key)
            finally:
                second.stop()
        finally:
            shutil.rmtree(new_dir)

    def test_bad_config_refuses_to_start(self):
        self.server.stop()
        with open(os.path.join(self.data_dir, "config.json"), "w") as f:
            json.dump({"reminder_hour": 25}, f)
        with self.assertRaises(RuntimeError) as caught:
            Server(self.data_dir)
        self.assertIn("reminder_hour", str(caught.exception))
        os.remove(os.path.join(self.data_dir, "config.json"))
        self.server = Server(self.data_dir)


class PluggableTests(unittest.TestCase):
    def setUp(self):
        self.data_dir = tempfile.mkdtemp()
        with open(os.path.join(self.data_dir, "now.txt"), "w") as f:
            f.write("2027-04-01T10:00:00Z")

    def tearDown(self):
        shutil.rmtree(self.data_dir)

    def test_header_login_trusts_member_header_only(self):
        srv = Server(self.data_dir, AUTH="header")
        try:
            boss = {"X-Member-Email": BOSS.upper()}
            status, reply = srv.call("POST", "/trips", {"title": "Hill", "starts_at":
                                     "2027-05-01T08:00:00Z", "places": 3}, headers=boss)
            self.assertEqual(status, 201, reply)
            status, _ = srv.call("GET", "/trips", headers={"X-Member-Email": "stranger@x.org"})
            self.assertEqual(status, 401)
            srv.call("POST", "/login/request", {"email": BOSS})
            self.assertEqual(glob.glob(os.path.join(self.data_dir, "outbox", "*.json")), [])
        finally:
            srv.stop()

    def test_failed_mail_does_not_lose_the_action(self):
        srv = Server(self.data_dir, AUTH="header", MAIL_SENDER="failing_sender")
        try:
            boss = {"X-Member-Email": BOSS}
            _, trip = srv.call("POST", "/trips", {"title": "Hill", "starts_at":
                               "2027-05-01T08:00:00Z", "places": 3}, headers=boss)
            status, reply = srv.call("POST", f"/trips/{trip['id']}/signup", {}, headers=boss)
            self.assertEqual((status, reply), (200, {"status": "going"}))
            failures = srv.call("GET", "/mail/failures", headers=boss)[1]["failures"]
            self.assertEqual(len(failures), 1)
            self.assertEqual(failures[0]["kind"], "signup")
            self.assertFalse(failures[0]["gave_up"])
            self.assertNotIn("body", failures[0])
            with open(os.path.join(self.data_dir, "now.txt"), "w") as f:
                f.write("2027-04-02T11:00:00Z")  # past the 24 hours of retrying
            time.sleep(1.2)
            failures = srv.call("GET", "/mail/failures", headers=boss)[1]["failures"]
            self.assertTrue(failures[0]["gave_up"])
        finally:
            srv.stop()


if __name__ == "__main__":
    unittest.main()
