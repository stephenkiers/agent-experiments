"""End-to-end tests: each one starts server.py and talks to it over HTTP.

Run from the repository root with: python3 -m unittest discover tests
"""

import json
import os
import re
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BOSS = "boss@club.example"
SOON = "2027-05-01T08:00:00Z"


class ServiceTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.data = Path(temporary.name) / "data"
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            self.port = probe.getsockname()[1]
        self.start()
        self.clock("2027-04-01T12:00:00Z")
        self.boss = self.log_in(BOSS)

    # Helpers

    def start(self):
        env = dict(os.environ, PORT=str(self.port), DATA_DIR=str(self.data), ORGANISER_EMAIL=BOSS)
        self.server = subprocess.Popen(
            [sys.executable, str(ROOT / "server.py")], env=env, stderr=subprocess.DEVNULL
        )
        self.addCleanup(self.stop, self.server)
        for _ in range(100):
            try:
                if self.call("GET", "/health")[0] == 200:
                    return
            except OSError:
                time.sleep(0.05)
        self.fail("server did not start")

    @staticmethod
    def stop(server):
        server.kill()
        server.wait()

    def call(self, method, path, body=None, session=None, raw=None):
        request = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}",
            method=method,
            data=raw if body is None else json.dumps(body).encode(),
        )
        if session:
            request.add_header("Authorization", f"Bearer {session}")
        try:
            with urllib.request.urlopen(request, timeout=10) as response:
                return response.status, json.load(response)
        except urllib.error.HTTPError as error:
            with error:
                return error.code, json.load(error)

    def ok(self, *args, **kwargs):
        status, reply = self.call(*args, **kwargs)
        self.assertLess(status, 300, reply)
        return reply

    def clock(self, moment):
        (self.data / "now.txt").write_text(moment)

    def mail(self, kind=None, to=None):
        messages = [json.loads(p.read_text()) for p in sorted((self.data / "outbox").glob("*.json"))]
        return [
            m for m in messages
            if kind in (None, m["kind"]) and to in (None, m["to"])
        ]

    def link_token(self, email):
        self.ok("POST", "/login/request", {"email": email})
        return self.tokens(email)[-1]

    def tokens(self, email):
        pattern = r"https://club\.example/login\?token=(\S+)"
        return [re.search(pattern, m["body"]).group(1) for m in self.mail("login", email)]

    def log_in(self, email):
        return self.ok("POST", "/login", {"token": self.link_token(email)})["session"]

    def member(self, name):
        email = f"{name}@club.example"
        new = self.ok("POST", "/members", {"email": email, "name": name, "phone": "1"}, self.boss)
        return new["id"], self.log_in(email)

    def trip(self, places=1, starts_at=SOON):
        body = {"title": "Ridge walk", "starts_at": starts_at, "places": places}
        return self.ok("POST", "/trips", body, self.boss)["id"]

    def sign_up(self, trip, session):
        return self.ok("POST", f"/trips/{trip}/signup", {}, session)

    def roster(self, trip):
        reply = self.ok("GET", f"/trips/{trip}", session=self.boss)
        return [[p["name"] for p in reply[key]] for key in ("going", "waiting")]

    def wait_for_mail(self, kind, count):
        deadline = time.monotonic() + 2
        while len(self.mail(kind)) < count and time.monotonic() < deadline:
            time.sleep(0.05)
        time.sleep(0.6)  # long enough for any duplicate to show up
        self.assertEqual(len(self.mail(kind)), count)

    # Tests

    def test_waiting_list_is_served_in_order(self):
        trip = self.trip(places=1)
        (_, ann), (_, bob), (_, cat) = map(self.member, ("ann", "bob", "cat"))
        self.assertEqual(self.sign_up(trip, ann), {"status": "going"})
        self.assertEqual(self.sign_up(trip, bob), {"status": "waiting", "position": 1})
        self.assertEqual(self.sign_up(trip, cat), {"status": "waiting", "position": 2})
        self.assertEqual(self.sign_up(trip, cat), {"status": "waiting", "position": 2})
        self.assertEqual(len(self.mail("waiting")), 2)
        self.ok("POST", f"/trips/{trip}/dropout", {}, ann)
        self.assertEqual(self.roster(trip), [["bob"], ["cat"]])
        self.assertEqual([m["to"] for m in self.mail("promoted")], ["bob@club.example"])
        self.assertEqual(self.call("POST", f"/trips/{trip}/dropout", {}, ann)[0], 409)
        self.assertEqual(self.sign_up(trip, ann), {"status": "waiting", "position": 2})

    def test_changing_places_moves_people_and_tells_them(self):
        trip = self.trip(places=2)
        for name in ("ann", "bob", "cat"):
            self.sign_up(trip, self.member(name)[1])
        self.ok("PATCH", f"/trips/{trip}", {"places": 1}, self.boss)
        self.assertEqual(self.roster(trip), [["ann"], ["bob", "cat"]])
        self.assertEqual([m["to"] for m in self.mail("demoted")], ["bob@club.example"])
        self.ok("PATCH", f"/trips/{trip}", {"places": 3}, self.boss)
        self.assertEqual(self.roster(trip), [["ann", "bob", "cat"], []])
        self.assertEqual(len(self.mail("promoted")), 2)
        self.assertEqual(self.mail("trip-changed"), [])

    def test_removing_a_member_frees_their_place_and_ends_their_session(self):
        trip = self.trip(places=1)
        ann_id, ann = self.member("ann")
        _, bob = self.member("bob")
        self.sign_up(trip, ann)
        self.sign_up(trip, bob)
        self.ok("DELETE", f"/members/{ann_id}", session=self.boss)
        self.assertEqual(self.roster(trip), [["bob"], []])
        self.assertEqual(self.call("GET", "/trips", session=ann)[0], 401)
        self.member("ann")  # the address can be used again

    def test_reminder_is_two_days_before_at_nine_club_time(self):
        trip = self.trip(places=1)  # 1 May at 09:00 British Summer Time
        (_, ann), (_, bob) = self.member("ann"), self.member("bob")
        self.sign_up(trip, ann)
        self.sign_up(trip, bob)
        self.clock("2027-04-29T07:59:59Z")
        self.wait_for_mail("reminder", 0)
        self.clock("2027-04-29T08:00:00Z")
        self.wait_for_mail("reminder", 1)
        self.assertIn("09:00 BST", self.mail("reminder")[0]["body"])

    def test_late_booking_gets_one_email_that_is_also_the_reminder(self):
        trip = self.trip()
        _, ann = self.member("ann")
        self.clock("2027-04-30T12:00:00Z")
        before = len(self.mail())
        self.sign_up(trip, ann)
        self.wait_for_mail("reminder", 1)
        self.assertEqual(len(self.mail(to="ann@club.example")) , 3)  # welcome, login, this
        self.assertEqual(len(self.mail(to="ann@club.example", kind="reminder")), 1)
        self.assertEqual(len(self.mail()), before + 2)  # and one to the organiser

    def test_late_free_place_goes_to_whoever_accepts_first(self):
        trip = self.trip(places=1)
        (_, ann), (_, bob), (_, cat) = map(self.member, ("ann", "bob", "cat"))
        for session in (ann, bob, cat):
            self.sign_up(trip, session)
        self.clock("2027-04-30T08:00:00Z")  # exactly 24 hours before
        self.ok("POST", f"/trips/{trip}/dropout", {}, ann)
        self.assertEqual(self.roster(trip), [[], ["bob", "cat"]])
        self.assertEqual(len(self.mail("place-available")), 2)
        self.assertEqual(self.mail("organiser-notice", BOSS)[-1]["to"], BOSS)
        self.assertEqual(self.sign_up(trip, ann)["status"], "waiting")
        self.assertEqual(self.ok("POST", f"/trips/{trip}/accept", {}, cat), {"status": "going"})
        self.assertEqual(self.call("POST", f"/trips/{trip}/accept", {}, bob)[0], 409)
        self.assertEqual(self.roster(trip), [["cat"], ["bob", "ann"]])

    def test_organiser_can_act_for_a_member_and_undo_a_drop_out(self):
        trip = self.trip(places=1)
        (ann, _), (bob, _) = self.member("ann"), self.member("bob")
        for member in (ann, bob):
            self.ok("POST", f"/trips/{trip}/members/{member}", {}, self.boss)
        self.ok("DELETE", f"/trips/{trip}/members/{ann}", session=self.boss)
        self.assertEqual(self.roster(trip), [["bob"], []])
        self.ok("PATCH", f"/trips/{trip}", {"places": 1}, self.boss)
        self.ok("POST", f"/trips/{trip}/members/{ann}", {"restore": True}, self.boss)
        self.assertEqual(self.roster(trip), [["bob"], ["ann"]])
        history = self.ok("GET", f"/history?trip_id={trip}", session=self.boss)["history"]
        self.assertIn(("left", "ann", "Organiser"),
                      [(e["action"], e["member_name"], e["actor_name"]) for e in history])

    def test_cancel_and_reinstate_keep_the_queue_and_carry_messages(self):
        trip = self.trip(places=1)
        for name in ("ann", "bob"):
            self.sign_up(trip, self.member(name)[1])
        self.ok("POST", f"/trips/{trip}/cancel", {"message": "Storm forecast"}, self.boss)
        self.assertIn("Storm forecast", self.mail("trip-cancelled")[0]["body"])
        self.assertEqual(self.ok("GET", "/trips", session=self.boss)["trips"], [])
        self.ok("POST", f"/trips/{trip}/reinstate", {}, self.boss)
        self.assertEqual(self.roster(trip), [["ann"], ["bob"]])
        self.assertEqual(len(self.mail("trip-reinstated")), 2)

    def test_only_changes_that_matter_are_announced(self):
        trip = self.trip()
        self.sign_up(trip, self.boss)
        self.ok("PATCH", f"/trips/{trip}", {"title": "Ridge Walk"}, self.boss)
        self.assertEqual(self.mail("trip-changed"), [])
        self.ok("PATCH", f"/trips/{trip}", {"meeting_point": "Car park"}, self.boss)
        self.assertIn("Meet at: Car park", self.mail("trip-changed")[0]["body"])

    def test_trip_list_shows_upcoming_and_past_separately(self):
        first, later = self.trip(), self.trip(starts_at="2027-06-01T08:00:00Z")
        self.clock("2027-05-02T00:00:00Z")
        listed = lambda query: [
            t["id"] for t in self.ok("GET", f"/trips{query}", session=self.boss)["trips"]
        ]
        self.assertEqual(listed(""), [later])
        self.assertEqual(listed("?when=past"), [first])

    def test_editing_members(self):
        trip = self.trip()
        ann_id, ann = self.member("ann")
        self.sign_up(trip, ann)
        old_token = self.tokens("ann@club.example")[0]
        self.ok("PATCH", f"/members/{ann_id}", {"phone": "2"}, ann)
        self.assertEqual(self.call("PATCH", f"/members/{ann_id}", {"name": "x"}, ann)[0], 403)
        self.ok("PATCH", f"/members/{ann_id}", {"organiser": True}, self.boss)
        self.ok("GET", "/members", session=ann)
        self.ok("PATCH", f"/members/{ann_id}", {"organiser": False}, self.boss)
        self.assertEqual(self.call("GET", "/members", session=ann)[0], 403)
        self.ok("PATCH", f"/members/{ann_id}", {"email": "new@club.example"}, self.boss)
        self.assertEqual(self.call("GET", "/trips", session=ann)[0], 401)
        self.assertEqual(self.call("POST", "/login", {"token": old_token})[0], 401)
        self.assertEqual(self.roster(trip), [["ann"], []])
        self.assertEqual(self.call("PATCH", "/members/1", {"organiser": False}, self.boss)[0], 409)

    def test_import_welcomes_the_good_entries_and_reports_the_bad(self):
        entries = [{"email": "a@club.example", "name": "A"}, {"email": "bad", "name": "B"},
                   {"email": "A@club.example", "name": "A again"}, "nonsense"]
        reply = self.ok("POST", "/members/import", {"members": entries}, self.boss)
        self.assertEqual([e["index"] for e in reply["added"]], [0])
        self.assertEqual([e["index"] for e in reply["failed"]], [1, 2, 3])
        self.assertEqual(len(self.mail("welcome")), 1)

    def test_files_are_private(self):
        self.member("ann")
        for path in [self.data, *self.data.rglob("*")]:
            if path.name != "now.txt":  # written by this test
                self.assertEqual(path.stat().st_mode & 0o077, 0, path)

    def test_settings_come_from_config_json(self):
        self.stop(self.server)
        (self.data / "config.json").write_text(json.dumps({
            "timezone": "Nowhere/Nothing", "club_name": "Hill Club",
            "contact_email": "hello@club.example",
            "emails": {"booked": {"subject": "{club}: {title}"}},
        }))
        self.start()
        self.sign_up(self.trip(), self.boss)
        message = self.mail("booked")[0]
        self.assertEqual(message["subject"], "Hill Club: Ridge walk")
        self.assertEqual(message["reply_to"], "hello@club.example")
        self.assertIn("09:00 BST", message["body"])

    def test_restoring_a_backup_sends_nothing_again(self):
        trip = self.trip()
        self.sign_up(trip, self.boss)
        backups = self.data / "backups"
        self.clock("2027-04-29T09:00:00Z")  # a day's backup and the reminder are due
        self.wait_for_mail("reminder", 1)
        backup = max(backups.glob("club-*.sqlite3"))
        self.ok("DELETE", f"/trips/{trip}/members/1", session=self.boss)
        self.stop(self.server)
        sent = len(self.mail())
        subprocess.run(
            [sys.executable, str(ROOT / "restore.py"), str(backup)], check=True,
            env=dict(os.environ, DATA_DIR=str(self.data)), stdout=subprocess.DEVNULL,
        )
        self.start()
        time.sleep(0.6)
        self.assertEqual(len(self.mail()), sent)
        self.assertEqual(self.call("GET", "/trips", session=self.boss)[0], 401)
        self.boss = self.log_in(BOSS)
        self.assertEqual(self.roster(trip), [["Organiser"], []])

    def test_started_and_cancelled_trips_are_closed(self):
        started, cancelled = self.trip(), self.trip(starts_at="2027-06-01T08:00:00Z")
        self.sign_up(cancelled, self.boss)
        self.ok("POST", f"/trips/{cancelled}/cancel", session=self.boss)
        self.assertEqual(len(self.mail("trip-cancelled")), 1)
        self.clock(SOON)
        for trip in (started, cancelled):
            for action in ("signup", "dropout", "cancel"):
                self.assertEqual(self.call("POST", f"/trips/{trip}/{action}", {}, self.boss)[0], 409)

    def test_members_cannot_do_organisers_work_or_see_phone_numbers(self):
        trip = self.trip()
        _, ann = self.member("ann")
        self.assertNotIn("going", self.ok("GET", f"/trips/{trip}", session=ann))
        self.assertEqual(self.call("POST", "/trips", {}, ann)[0], 403)
        self.assertEqual(self.call("GET", "/members", session=ann)[0], 403)
        self.assertEqual(self.call("GET", "/trips")[0], 401)

    def test_login_links_last_a_week_and_can_be_reused(self):
        token = self.link_token(BOSS)
        self.ok("POST", "/login", {"token": token})
        self.ok("POST", "/login", {"token": token})
        self.clock("2027-04-08T11:59:59Z")
        session = self.ok("POST", "/login", {"token": token})["session"]
        self.ok("POST", "/logout/everywhere", {}, session)
        self.assertEqual(self.call("POST", "/login", {"token": token})[0], 401)

    def test_three_login_links_an_hour_for_each_address(self):
        for _ in range(5):  # setUp already asked once
            self.assertEqual(self.call("POST", "/login/request", {"email": BOSS}), (200, {}))
        self.assertEqual(len(self.mail("login", BOSS)), 3)
        for _ in range(3):
            self.ok("POST", "/login/request", {"email": "late@club.example"})
        self.ok("POST", "/members", {"email": "late@club.example", "name": "L"}, self.boss)
        self.ok("POST", "/login/request", {"email": "LATE@club.example"})
        self.assertEqual(self.mail("login", "late@club.example"), [])
        self.clock("2027-04-01T13:00:00Z")
        self.ok("POST", "/login/request", {"email": BOSS})
        self.assertEqual(len(self.mail("login", BOSS)), 4)

    def test_email_addresses_match_whatever_their_case(self):
        new = {"email": "Ann@Club.example", "name": "Ann"}
        self.ok("POST", "/members", new, self.boss)
        again = {"email": "ann@club.example", "name": "Ann"}
        self.assertEqual(self.call("POST", "/members", again, self.boss)[0], 409)
        self.ok("POST", "/login/request", {"email": "ANN@club.example"})
        self.assertEqual(self.mail("login")[-1]["to"], "Ann@Club.example")

    def test_bad_requests_are_refused_with_json(self):
        good = {"title": "t", "starts_at": SOON, "places": 1}
        for wrong in ({"places": 0}, {"places": True}, {"title": "a\nb"},
                      {"starts_at": "2027-05-01T08:00:00"}, {"starts_at": "2020-01-01T00:00:00Z"}):
            self.assertEqual(self.call("POST", "/trips", good | wrong, self.boss)[0], 400, wrong)
        self.assertEqual(self.call("POST", "/trips", raw=b"{", session=self.boss)[0], 400)
        two = {"email": "a@b.example,c@d.example", "name": "x"}
        self.assertEqual(self.call("POST", "/members", two, self.boss)[0], 400)
        self.assertEqual(self.call("GET", "/trips/99", session=self.boss)[0], 404)
        self.assertEqual(self.call("PUT", "/trips")[0], 405)

    def test_simultaneous_signups_never_overfill(self):
        trip = self.trip(places=3)
        sessions = [self.member(f"m{n}")[1] for n in range(12)]
        with ThreadPoolExecutor(12) as pool:
            replies = list(pool.map(lambda s: self.sign_up(trip, s), sessions))
        self.assertEqual(sum(r["status"] == "going" for r in replies), 3)
        self.assertEqual(sorted(r["position"] for r in replies if "position" in r), list(range(1, 10)))

    def test_everything_survives_a_restart(self):
        trip = self.trip()
        self.sign_up(trip, self.boss)
        self.stop(self.server)
        self.start()
        self.assertEqual(self.roster(trip), [["Organiser"], []])
        self.assertEqual(self.call("DELETE", "/members/1", session=self.boss)[0], 409)


if __name__ == "__main__":
    unittest.main()
