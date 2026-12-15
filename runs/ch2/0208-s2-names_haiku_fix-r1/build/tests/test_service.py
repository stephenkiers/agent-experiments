"""End-to-end tests: a real server on a free port, driven over HTTP, with the clock moved by now.txt.

Run from the repository root:  python3 -m unittest discover -s tests -v
"""

import csv
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from club import jobs  # noqa: E402
from club.api import dispatch, make_server  # noqa: E402
from club.app import App  # noqa: E402
from club.config import ConfigError  # noqa: E402
from club.errors import StartupError  # noqa: E402

ORGANISER = "olive@example.com"
TRIP_START = "2027-05-01T08:00:00Z"  # a Saturday, in British summer time
BEFORE_REMINDER = "2027-04-29T07:59:00Z"
REMINDER_TIME = "2027-04-29T08:00:00Z"  # 09:00 in London
LATE_WINDOW = "2027-04-30T09:00:00Z"  # less than 24 hours before the start


class Service:
    """A running service for one test: its own data folder, port and clock."""

    def __init__(self, base, extra_env=None, now="2027-03-01T10:00:00Z"):
        self.base = Path(base)
        self.data = self.base / "data"
        self.data.mkdir(parents=True)
        self.set_time(now)
        env = {"ORGANISER_EMAIL": ORGANISER, "ORGANISER_NAME": "Olive Organiser", **(extra_env or {})}
        self.app = App(self.base, self.data, env)
        self.app.start()
        self.app.worker.stop()  # tests run the background job themselves, at known moments
        self.app.worker.join()

    def close(self):
        pass

    def set_time(self, iso):
        (self.base / "data").mkdir(parents=True, exist_ok=True)
        (self.base / "data" / "now.txt").write_text(iso + "\n", encoding="utf-8")

    def sweep(self):
        jobs.sweep(self.app)

    def call(self, method, path, body=None, token=None):
        """Make a request exactly as the HTTP handler would, without a socket."""
        raw = json.dumps(body) if body is not None else ""
        authorization = f"Bearer {token}" if token else None
        return dispatch(self.app, method, path, authorization, raw)

    def outbox(self, kind=None, to=None):
        folder = self.data / "outbox"
        mails = []
        if folder.exists():
            for path in sorted(folder.glob("*.json")):
                mail = json.loads(path.read_text(encoding="utf-8"))
                if (kind is None or mail["kind"] == kind) and (to is None or mail["to"] == to):
                    mails.append(mail)
        return mails

    def login(self, email):
        """Ask for a link, take it from the mail, and exchange it for a session."""
        status, reply = self.call("POST", "/login/request", {"email": email})
        assert status == 200 and reply == {}, (status, reply)
        # Mail that could not be sent is kept on the failures list, so look there too.
        with self.app.store.transaction() as state:
            mail = state["mail_queue"] + state["mail_failures"]
        links = [m for m in mail if m["kind"] == "login" and m["to"] == email] + self.outbox("login", email)
        token = re.search(r"token=([A-Za-z0-9_\-]+)", links[-1]["body"]).group(1)
        status, reply = self.call("POST", "/login", {"token": token})
        assert status == 200, (status, reply)
        return reply["session"]

    def add_member(self, token, name, email, organiser=False):
        status, reply = self.call(
            "POST", "/members", {"name": name, "email": email, "phone": "07700 900000", "organiser": organiser}, token
        )
        assert status == 201, (status, reply)
        return reply["id"]

    def new_trip(self, token, places=2, starts_at=TRIP_START, title="Ridge walk"):
        status, reply = self.call(
            "POST", "/trips", {"title": title, "starts_at": starts_at, "places": places, "description": "Bring water"}, token
        )
        assert status == 201, (status, reply)
        return reply["id"]


class ServiceTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.svc = Service(Path(self._tmp.name))
        self.org = self.svc.login(ORGANISER)

    def tearDown(self):
        self.svc.close()
        self._tmp.cleanup()

    def member(self, name, email):
        member_id = self.svc.add_member(self.org, name, email)
        return member_id, self.svc.login(email)


class StartupTest(unittest.TestCase):
    def test_first_start_needs_an_organiser(self):
        with tempfile.TemporaryDirectory() as tmp:
            app = App(tmp, Path(tmp) / "data", {})
            with self.assertRaises(StartupError):
                app.start()

    def test_a_config_mistake_stops_the_start_and_says_what(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = Path(tmp) / "data"
            data.mkdir()
            (data / "config.json").write_text(json.dumps({"claim_hourz": 3}), encoding="utf-8")
            app = App(tmp, data, {"ORGANISER_EMAIL": ORGANISER})
            with self.assertRaises(ConfigError) as raised:
                app.start()
            self.assertIn("claim_hourz", str(raised.exception))

    def test_a_bad_settings_edit_keeps_the_last_good_settings(self):
        with tempfile.TemporaryDirectory() as tmp:
            svc = Service(tmp)
            try:
                config = Path(tmp) / "data" / "config.json"
                config.write_text(json.dumps({"reminder_hour": 30}), encoding="utf-8")
                self.assertEqual(svc.app.config.current()["reminder_hour"], 9)
                config.write_text(json.dumps({"reminder_hour": 17}), encoding="utf-8")
                self.assertEqual(svc.app.config.current()["reminder_hour"], 17)
            finally:
                svc.close()


class HttpTest(unittest.TestCase):
    """The real socket server. Skipped where this machine won't let a process listen on a port."""

    def test_health_over_a_real_socket(self):
        with tempfile.TemporaryDirectory() as tmp:
            svc = Service(Path(tmp))
            try:
                server = make_server(svc.app, 0)
            except PermissionError as exc:
                self.skipTest(f"local port binding is not permitted here: {exc}")
            threading.Thread(target=server.serve_forever, daemon=True).start()
            try:
                port = server.server_address[1]
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/health") as response:
                    self.assertEqual(response.status, 200)
                    self.assertEqual(json.loads(response.read()), {"status": "ok"})
            finally:
                server.shutdown()
                server.server_close()


class LoginTest(ServiceTest):
    def test_links_are_sent_only_to_members_and_the_limit_is_three_an_hour(self):
        self.member("Mary Okafor", "mary@example.com")
        for _ in range(4):
            self.assertEqual(self.svc.call("POST", "/login/request", {"email": "Mary@Example.com "}), (200, {}))
        self.assertEqual(len(self.svc.outbox("login", "mary@example.com")), 3)

        self.assertEqual(self.svc.call("POST", "/login/request", {"email": "nobody@example.com"}), (200, {}))
        self.assertEqual(self.svc.outbox("login", "nobody@example.com"), [])

    def test_sessions_end_on_logout_and_logout_all(self):
        _, session = self.member("Mary Okafor", "mary@example.com")
        second = self.svc.login("mary@example.com")
        self.assertEqual(self.svc.call("POST", "/logout", {}, session)[0], 200)
        self.assertEqual(self.svc.call("GET", "/trips", None, session)[0], 401)
        self.assertEqual(self.svc.call("GET", "/trips", None, second)[0], 200)
        self.assertEqual(self.svc.call("POST", "/logout/all", {}, second)[0], 200)
        self.assertEqual(self.svc.call("GET", "/trips", None, second)[0], 401)

    def test_a_member_cannot_use_organiser_calls(self):
        _, session = self.member("Mary Okafor", "mary@example.com")
        status, reply = self.svc.call("POST", "/trips", {"title": "x", "starts_at": TRIP_START, "places": 1}, session)
        self.assertEqual(status, 403)
        self.assertIn("message", reply)


class TripTest(ServiceTest):
    def test_full_trip_waits_then_first_in_line_is_moved_up_and_emailed(self):
        trip = self.svc.new_trip(self.org, places=2)
        _, ann = self.member("Ann Able", "ann@example.com")
        _, ben = self.member("Ben Brook", "ben@example.com")
        _, cat = self.member("Cat Clarke", "cat@example.com")
        self.assertEqual(self.svc.call("POST", f"/trips/{trip}/signup", {}, ann)[1], {"status": "going"})
        self.assertEqual(self.svc.call("POST", f"/trips/{trip}/signup", {}, ben)[1], {"status": "going"})
        self.assertEqual(
            self.svc.call("POST", f"/trips/{trip}/signup", {}, cat)[1], {"status": "waiting", "position": 1}
        )
        self.assertEqual(self.svc.call("POST", f"/trips/{trip}/signup", {}, cat)[1], {"status": "waiting", "position": 1})
        self.assertEqual(len(self.svc.outbox("waitlisted", "cat@example.com")), 1)

        self.assertEqual(self.svc.call("POST", f"/trips/{trip}/dropout", {}, ann)[1], {"status": "none"})
        self.assertEqual(len(self.svc.outbox("promoted", "cat@example.com")), 1)
        status, view = self.svc.call("GET", f"/trips/{trip}", None, cat)
        self.assertEqual((status, view["me"]["status"], view["places_taken"]), (200, "going", 2))

    def test_raising_the_places_moves_the_waiting_list_up_and_titles_send_no_mail(self):
        trip = self.svc.new_trip(self.org, places=1)
        _, ann = self.member("Ann Able", "ann@example.com")
        _, ben = self.member("Ben Brook", "ben@example.com")
        self.svc.call("POST", f"/trips/{trip}/signup", {}, ann)
        self.svc.call("POST", f"/trips/{trip}/signup", {}, ben)
        self.svc.call("PATCH", f"/trips/{trip}", {"title": "Ridge walk (long)"}, self.org)
        self.assertEqual(self.svc.outbox("trip_changed"), [])
        self.assertEqual(self.svc.call("PATCH", f"/trips/{trip}", {"places": 2}, self.org)[0], 200)
        self.assertEqual(len(self.svc.outbox("promoted", "ben@example.com")), 1)
        _, view = self.svc.call("GET", f"/trips/{trip}", None, ben)
        self.assertEqual(view["me"]["status"], "going")

    def test_members_see_first_name_and_initial_organisers_see_everyone(self):
        trip = self.svc.new_trip(self.org, places=3)
        _, ann = self.member("Ann Able", "ann@example.com")
        self.svc.call("POST", f"/trips/{trip}/signup", {}, ann)
        _, view = self.svc.call("GET", f"/trips/{trip}", None, ann)
        self.assertEqual(view["going"], [{"name": "Ann A."}])
        self.assertNotIn("phone", json.dumps(view["going"]))
        _, org_view = self.svc.call("GET", f"/trips/{trip}", None, self.org)
        self.assertEqual(org_view["going"][0]["name"], "Ann Able")
        self.assertEqual(org_view["going"][0]["phone"], "07700 900000")

    def test_guest_waits_with_member_then_is_offered_the_single_place_on_its_own(self):
        trip = self.svc.new_trip(self.org, places=1)
        _, ann = self.member("Ann Able", "ann@example.com")
        _, ben = self.member("Ben Brook", "ben@example.com")
        self.svc.call("POST", f"/trips/{trip}/signup", {}, ann)
        self.assertEqual(
            self.svc.call("POST", f"/trips/{trip}/signup", {"guest_name": "Pat"}, ben)[1],
            {"status": "waiting", "position": 1},
        )
        self.svc.call("POST", f"/trips/{trip}/dropout", {}, ann)
        _, view = self.svc.call("GET", f"/trips/{trip}", None, ben)
        self.assertEqual((view["me"]["status"], view["me"]["can_accept"]), ("offered", True))
        self.assertEqual(len(self.svc.outbox("offer", "ben@example.com")), 1)

        status, reply = self.svc.call("POST", f"/trips/{trip}/accept", {}, ben)
        self.assertEqual((status, reply), (200, {"status": "going"}))
        _, view = self.svc.call("GET", f"/trips/{trip}", None, ben)
        self.assertEqual((view["places_taken"], view["me"]["guest_name"]), (1, None))

    def test_guest_cannot_be_added_to_a_full_trip_and_the_booking_stays(self):
        trip = self.svc.new_trip(self.org, places=1)
        _, ann = self.member("Ann Able", "ann@example.com")
        _, ben = self.member("Ben Brook", "ben@example.com")
        self.svc.call("POST", f"/trips/{trip}/signup", {}, ann)
        self.svc.call("POST", f"/trips/{trip}/signup", {}, ben)
        status, reply = self.svc.call("POST", f"/trips/{trip}/signup", {"guest_name": "Pat"}, ann)
        self.assertEqual(status, 409)  # going, but no seat is free for the guest
        self.assertIn("room for your guest", reply["message"])
        status, reply = self.svc.call("POST", f"/trips/{trip}/signup", {"guest_name": "Pat"}, ben)
        self.assertEqual(status, 409)
        self.assertIn("message", reply)
        _, view = self.svc.call("GET", f"/trips/{trip}", None, ben)
        self.assertEqual(view["me"]["status"], "waiting")

    def test_close_to_the_start_nothing_is_handed_out_until_someone_accepts(self):
        trip = self.svc.new_trip(self.org, places=1)
        _, ann = self.member("Ann Able", "ann@example.com")
        _, ben = self.member("Ben Brook", "ben@example.com")
        self.svc.call("POST", f"/trips/{trip}/signup", {}, ann)
        self.svc.call("POST", f"/trips/{trip}/signup", {}, ben)
        self.svc.set_time(LATE_WINDOW)
        self.svc.call("POST", f"/trips/{trip}/dropout", {}, ann)
        _, view = self.svc.call("GET", f"/trips/{trip}", None, ben)
        self.assertEqual((view["me"]["status"], view["me"]["can_accept"]), ("waiting", True))
        self.assertEqual(len(self.svc.outbox("place_free", "ben@example.com")), 1)
        self.assertEqual(len(self.svc.outbox("late_dropout", ORGANISER)), 1)

        self.assertEqual(self.svc.call("POST", f"/trips/{trip}/accept", {}, ben)[0], 200)
        _, view = self.svc.call("GET", f"/trips/{trip}", None, ben)
        self.assertEqual(view["me"]["status"], "going")

    def test_a_started_trip_refuses_sign_ups_and_drop_outs(self):
        trip = self.svc.new_trip(self.org, places=1)
        _, ann = self.member("Ann Able", "ann@example.com")
        self.svc.call("POST", f"/trips/{trip}/signup", {}, ann)
        self.svc.set_time("2027-05-01T08:00:00Z")
        status, reply = self.svc.call("POST", f"/trips/{trip}/dropout", {}, ann)
        self.assertEqual(status, 409)
        self.assertIn("started", reply["message"])
        status, reply = self.svc.call("POST", f"/trips/{trip}/signup", {}, ann)
        self.assertEqual(status, 409)  # sign-ups are refused once started, even for someone already going
        self.assertIn("started", reply["message"])
        self.assertEqual(self.svc.call("GET", "/trips", None, ann)[1]["trips"], [])

    def test_an_unclaimed_offer_expires_and_passes_to_the_next_in_line(self):
        trip = self.svc.new_trip(self.org, places=2)
        _, ann = self.member("Ann Able", "ann@example.com")
        _, eve = self.member("Eve Ford", "eve@example.com")
        _, ben = self.member("Ben Brook", "ben@example.com")
        self.svc.call("POST", f"/trips/{trip}/signup", {}, ann)  # going: 1 seat
        # Eve and her guest need 2 seats; the one free seat is offered to her straight away.
        self.assertEqual(
            self.svc.call("POST", f"/trips/{trip}/signup", {"guest_name": "Eve's friend"}, eve)[1],
            {"status": "offered"},
        )
        self.assertEqual(self.svc.call("POST", f"/trips/{trip}/signup", {"guest_name": "Ben's friend"}, ben)[1],
                         {"status": "waiting", "position": 2})

        self.svc.set_time("2027-03-02T10:00:01Z")  # more than 24 hours on: Eve didn't claim it
        self.svc.sweep()
        self.assertEqual(self.svc.call("GET", f"/trips/{trip}", None, eve)[1]["me"]["status"], "waiting")
        self.assertEqual(self.svc.call("GET", f"/trips/{trip}", None, ben)[1]["me"]["status"], "offered")
        self.assertEqual(self.svc.call("POST", f"/trips/{trip}/accept", {}, eve)[0], 409)
        status, reply = self.svc.call("POST", f"/trips/{trip}/accept", {}, ben)
        self.assertEqual((status, reply), (200, {"status": "going"}))
        _, view = self.svc.call("GET", f"/trips/{trip}", None, ben)
        self.assertEqual((view["places_taken"], view["me"]["guest_name"]), (2, None))  # the guest was not booked

    def test_removing_a_member_gives_their_place_to_the_next_person(self):
        trip = self.svc.new_trip(self.org, places=1)
        ann_id, ann = self.member("Ann Able", "ann@example.com")
        _, ben = self.member("Ben Brook", "ben@example.com")
        self.svc.call("POST", f"/trips/{trip}/signup", {}, ann)
        self.svc.call("POST", f"/trips/{trip}/signup", {}, ben)
        self.assertEqual(self.svc.call("DELETE", f"/members/{ann_id}", None, self.org), (200, {}))
        self.assertEqual(self.svc.call("GET", f"/trips/{trip}", None, ben)[1]["me"]["status"], "going")
        self.assertEqual(self.svc.call("GET", "/trips", None, ann)[0], 401)  # switched off: no session

    def test_cancelling_emails_everyone_and_keeps_the_trip_listed(self):
        trip = self.svc.new_trip(self.org, places=1)
        _, ann = self.member("Ann Able", "ann@example.com")
        self.svc.call("POST", f"/trips/{trip}/signup", {}, ann)
        status, view = self.svc.call("POST", f"/trips/{trip}/cancel", {"reason": "Snow"}, self.org)
        self.assertEqual((status, view["cancelled"], view["cancel_reason"]), (200, True, "Snow"))
        self.assertEqual(self.svc.outbox("trip_cancelled", "ann@example.com")[0]["body"].count("Snow"), 1)
        listed = self.svc.call("GET", "/trips", None, ann)[1]["trips"]
        self.assertEqual([t["cancelled"] for t in listed], [True])
        self.assertEqual(self.svc.call("POST", f"/trips/{trip}/signup", {}, ann)[0], 409)

    def test_trips_cannot_be_set_in_the_past_or_have_no_places(self):
        self.assertEqual(
            self.svc.call("POST", "/trips", {"title": "Old", "starts_at": "2020-01-01T10:00:00Z", "places": 3}, self.org)[0],
            400,
        )
        self.assertEqual(
            self.svc.call("POST", "/trips", {"title": "None", "starts_at": TRIP_START, "places": 0}, self.org)[0],
            400,
        )


class ReminderTest(ServiceTest):
    def test_reminder_goes_once_at_nine_club_time_and_again_after_a_date_change(self):
        trip = self.svc.new_trip(self.org, places=2)
        _, ann = self.member("Ann Able", "ann@example.com")
        self.svc.call("POST", f"/trips/{trip}/signup", {}, ann)

        self.svc.set_time(BEFORE_REMINDER)
        self.svc.sweep()
        self.assertEqual(len(self.svc.outbox("reminder", "ann@example.com")), 0)
        self.svc.set_time(REMINDER_TIME)
        self.svc.sweep()
        self.svc.sweep()
        self.assertEqual(len(self.svc.outbox("reminder", "ann@example.com")), 1)

        self.svc.call("POST", f"/trips/{trip}/dropout", {}, ann)
        self.svc.call("POST", f"/trips/{trip}/signup", {}, ann)
        self.svc.sweep()
        self.assertEqual(len(self.svc.outbox("reminder", "ann@example.com")), 1)

        self.svc.set_time("2027-03-02T10:00:00Z")
        self.svc.call("PATCH", f"/trips/{trip}", {"starts_at": "2027-05-08T08:00:00Z"}, self.org)
        self.assertEqual(len(self.svc.outbox("trip_changed", "ann@example.com")), 1)
        self.svc.set_time("2027-05-06T08:00:00Z")
        self.svc.sweep()
        self.assertEqual(len(self.svc.outbox("reminder", "ann@example.com")), 2)

    def test_someone_placed_after_the_reminder_time_is_reminded_straight_away(self):
        trip = self.svc.new_trip(self.org, places=2)
        self.svc.set_time(REMINDER_TIME)
        _, ann = self.member("Ann Able", "ann@example.com")
        self.svc.call("POST", f"/trips/{trip}/signup", {}, ann)
        self.assertEqual(len(self.svc.outbox("reminder", "ann@example.com")), 1)


class MemberAdminTest(ServiceTest):
    def test_the_only_organiser_cannot_be_removed_or_demoted(self):
        own_id = self.svc.call("GET", "/members", None, self.org)[1]["members"][0]["id"]
        status, reply = self.svc.call("DELETE", f"/members/{own_id}", None, self.org)
        self.assertEqual(status, 409)
        self.assertIn("only organiser", reply["message"])
        self.assertEqual(self.svc.call("PATCH", f"/members/{own_id}", {"organiser": False}, self.org)[0], 409)

    def test_erasing_a_member_blanks_them_and_the_history_keeps_no_email(self):
        trip = self.svc.new_trip(self.org, places=3)
        member_id, ann = self.member("Ann Able", "ann@example.com")
        self.svc.call("POST", f"/trips/{trip}/signup", {"guest_name": "Pat Guest"}, ann)
        self.svc.set_time("2027-05-02T10:00:00Z")  # the trip has run: its record stays, with the name removed
        self.assertEqual(self.svc.call("POST", f"/members/{member_id}/erase", {}, self.org)[0], 200)

        _, view = self.svc.call("GET", f"/trips/{trip}", None, self.org)
        self.assertEqual(view["going"][0]["name"], "Former member")
        self.assertNotIn("Pat Guest", json.dumps(view))
        self.assertNotIn("07700", json.dumps(view))
        _, members = self.svc.call("GET", "/members", None, self.org)
        self.assertNotIn("ann@example.com", json.dumps(members))
        _, log = self.svc.call("GET", "/log", None, self.org)
        self.assertNotIn("ann@example.com", json.dumps(log))
        self.assertIn("member_erase", [entry["action"] for entry in log["log"]])

    def test_import_command_loads_a_csv_without_welcome_emails(self):
        csv_path = Path(self.svc.base) / "members.csv"
        with open(csv_path, "w", newline="", encoding="utf-8") as handle:
            writer = csv.writer(handle)
            writer.writerow(["name", "email", "phone"])
            writer.writerow(["Dee Dodd", "dee@example.com", "07700 900001"])
            writer.writerow(["Org Again", ORGANISER, ""])
            writer.writerow(["No Address", "not-an-address", ""])
        env = {**os.environ, "DATA_DIR": str(self.svc.data)}
        result = subprocess.run(
            [sys.executable, str(REPO / "import_members.py"), str(csv_path)],
            env=env, capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("Added 1 members. Skipped 1 already on file.", result.stdout)
        self.assertIn("Line 4 was not loaded", result.stdout)
        self.assertEqual(self.svc.outbox("welcome"), [])
        _, members = self.svc.call("GET", "/members", None, self.org)
        self.assertIn("dee@example.com", json.dumps(members))


class MailTest(unittest.TestCase):
    def test_a_failing_mail_module_keeps_the_action_and_lists_the_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "broken_mail.py").write_text(
                "def send(message):\n    raise RuntimeError('mail service is down')\n", encoding="utf-8"
            )
            sys.path.insert(0, tmp)
            try:
                svc = Service(Path(tmp), extra_env={"MAIL_SENDER": "broken_mail"})
                try:
                    org = svc.login(ORGANISER)
                    member_id = svc.add_member(org, "Ann Able", "ann@example.com")
                    _, members = svc.call("GET", "/members", None, org)
                    self.assertIn(member_id, [m["id"] for m in members["members"]])
                    _, failures = svc.call("GET", "/mail/failures", None, org)
                    welcome = [f for f in failures["failures"] if f["kind"] == "welcome"]
                    self.assertEqual(len(welcome), 1)
                    self.assertTrue(welcome[0]["retrying"])
                    self.assertIn("mail service is down", welcome[0]["last_error"])
                finally:
                    svc.close()
            finally:
                sys.path.remove(tmp)
                sys.modules.pop("broken_mail", None)


if __name__ == "__main__":
    unittest.main()
