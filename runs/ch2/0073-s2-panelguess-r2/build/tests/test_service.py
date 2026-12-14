"""End-to-end tests: a real server on a spare port, driven over HTTP with a moved clock.

    python3 -m unittest discover tests
"""
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BOSS = "boss@club.example"


class Service(unittest.TestCase):
    start_clock = "2027-04-01T12:00:00Z"
    config = None

    def setUp(self):
        self.data = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.data)
        self.clock(self.start_clock)
        if self.config:
            self.write("config.json", json.dumps(self.config))
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            self.port = sock.getsockname()[1]
        self.start()
        self.addCleanup(self.stop)
        self.boss = self.login(BOSS)

    # ---- helpers

    def start(self):
        env = {**os.environ, "PORT": str(self.port), "DATA_DIR": self.data,
               "ORGANISER_EMAIL": BOSS}
        self.process = subprocess.Popen(
            [sys.executable, "server.py"], cwd=ROOT, env=env,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(100):
            try:
                if self.call("GET", "/health")[0] == 200:
                    return
            except OSError:
                time.sleep(0.05)
        self.fail("server did not start")

    def stop(self):
        self.process.terminate()
        self.process.wait(10)

    def write(self, name, content):
        with open(os.path.join(self.data, name), "w") as file:
            file.write(content)

    def clock(self, when):
        self.write("now.txt", when)

    def call(self, method, path, body=None, who=None):
        request = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}", method=method,
            data=None if body is None else json.dumps(body).encode())
        if who:
            request.add_header("Authorization", f"Bearer {who}")
        try:
            with urllib.request.urlopen(request, timeout=10) as reply:
                return reply.status, json.load(reply)
        except urllib.error.HTTPError as error:
            return error.code, json.load(error)

    def ok(self, method, path, body=None, who=None):
        status, reply = self.call(method, path, body, who or getattr(self, "boss", None))
        self.assertIn(status, (200, 201), reply)
        return reply

    def mail(self, kind=None, to=None):
        folder = os.path.join(self.data, "outbox")
        names = sorted(os.listdir(folder)) if os.path.isdir(folder) else []
        found = []
        for name in names:
            if name.endswith(".json"):
                with open(os.path.join(folder, name)) as file:
                    message = json.load(file)
                if kind in (None, message["kind"]) and to in (None, message["to"]):
                    found.append(message)
        return found

    def eventually(self, check):
        deadline = time.time() + 2
        while not check() and time.time() < deadline:
            time.sleep(0.05)
        self.assertTrue(check())

    def login(self, email):
        self.ok("POST", "/login/request", {"email": email})
        token = self.mail("login", email)[-1]["body"].split("login?token=")[1].split()[0]
        return self.call("POST", "/login", {"token": token})[1]["session"]

    def member(self, name):
        email = f"{name.split()[0].lower()}@example.org"
        member_id = self.ok("POST", "/members",
                            {"email": email, "name": name, "phone": "0700"})["id"]
        return {"id": member_id, "email": email, "session": self.login(email)}

    def trip(self, places=1, starts="2027-05-01T08:00:00Z"):
        return self.ok("POST", "/trips",
                       {"title": "Ridge walk", "starts_at": starts, "places": places})["id"]

    def act(self, action, trip, person, **body):
        return self.call("POST", f"/trips/{trip}/{action}", body, person["session"])

    def show(self, trip, session=None):
        return self.ok("GET", f"/trips/{trip}", who=session)


class Booking(Service):
    def test_waiting_list_passes_over_a_pair_who_do_not_fit(self):
        ann, bob, cat = (self.member(n) for n in ("Ann A", "Bob B", "Cat C"))
        trip = self.trip(places=1)
        self.assertEqual(self.act("signup", trip, ann)[1]["status"], "going")
        self.assertEqual(self.act("signup", trip, bob, guest_name="Gus")[1]["position"], 1)
        self.assertEqual(self.act("signup", trip, cat)[1]["position"], 2)
        self.assertEqual(self.act("dropout", trip, ann)[0], 200)
        view = self.show(trip)
        self.assertEqual([p["member_id"] for p in view["going"]], [cat["id"]])
        self.assertEqual([p["member_id"] for p in view["waiting"]], [bob["id"]])
        self.assertTrue(self.mail("promoted", cat["email"]))
        self.assertEqual(self.act("dropout", trip, ann), (200, {"status": "not_signed_up"}))

    def test_guest_needs_room_and_reduced_places_remove_nobody(self):
        ann, bob = self.member("Ann A"), self.member("Bob B")
        trip = self.trip(places=2)
        self.act("signup", trip, ann)
        self.act("signup", trip, bob)
        self.assertEqual(self.act("signup", trip, ann, guest_name="Gus")[0], 409)
        self.ok("PATCH", f"/trips/{trip}", {"places": 1})
        self.assertEqual(self.show(trip)["places_taken"], 2)

    def test_what_members_see(self):
        ann, mary = self.member("Ann A"), self.member("Mary Olwen")
        outsider = self.member("Zed Z")
        trip = self.trip(places=4)
        self.act("signup", trip, ann)
        self.act("signup", trip, mary, guest_name="Gus")
        self.assertEqual(self.show(trip, ann["session"])["going"], ["Mary O. + guest"])
        self.assertNotIn("going", self.show(trip, outsider["session"]))
        self.ok("PATCH", f"/members/{mary['id']}", {"hidden": True})
        self.assertEqual(self.show(trip, ann["session"])["going"], [])

    def test_refusals(self):
        ann = self.member("Ann A")
        trip = self.trip()
        self.assertEqual(self.call("POST", "/trips", {}, ann["session"])[0], 403)
        self.assertEqual(self.call("GET", "/trips")[0], 401)
        duplicate = {"email": " ANN@example.org ", "name": "Other", "phone": ""}
        self.assertEqual(self.call("POST", "/members", duplicate, self.boss)[0], 409)
        self.assertEqual(self.act("signup", trip, ann, member_id=1)[0], 403)
        self.assertEqual(self.call("DELETE", "/members/1", who=self.boss)[0], 409)
        self.clock("2027-05-01T08:00:00Z")
        status, reply = self.act("signup", trip, ann)
        self.assertEqual(status, 409)
        self.assertIn("started", reply["error"])


class LateWindow(Service):
    def test_free_place_is_offered_and_first_to_accept_gets_it(self):
        ann, bob, cat, dee = (self.member(n) for n in ("Ann A", "Bob B", "Cat C", "Dee D"))
        trip = self.trip(places=1)
        for person in (ann, bob, cat):
            self.act("signup", trip, person)
        self.clock("2027-04-30T12:00:00Z")
        self.act("dropout", trip, ann)
        self.assertEqual(len(self.mail("place_free")), 2)
        self.assertEqual(len(self.mail("late_dropout", BOSS)), 1)
        self.assertEqual(self.act("signup", trip, dee)[1],
                         {"status": "waiting", "position": 3, "can_accept": True})
        self.clock("2027-05-01T02:30:00Z")
        self.eventually(lambda: self.mail("place_still_empty", BOSS))
        self.assertEqual(self.act("accept", trip, cat)[1], {"status": "going"})
        self.assertEqual({m["to"] for m in self.mail("place_gone")},
                         {bob["email"], dee["email"]})
        self.assertEqual(self.act("accept", trip, bob)[0], 409)
        self.assertEqual(len(self.mail("place_still_empty")), 1)


class Reminders(Service):
    def test_sent_once_at_nine_club_time_and_again_after_a_move(self):
        ann, bob = self.member("Ann A"), self.member("Bob B")
        trip = self.trip(places=5)
        self.act("signup", trip, ann)
        self.clock("2027-04-29T07:59:00Z")  # 08:59 British Summer Time
        time.sleep(0.6)
        self.assertFalse(self.mail("reminder"))
        self.clock("2027-04-29T08:00:00Z")
        self.eventually(lambda: len(self.mail("reminder", ann["email"])) == 1)
        self.act("signup", trip, bob)  # late: straight away
        self.assertEqual(len(self.mail("reminder", bob["email"])), 1)
        self.stop()
        self.start()
        time.sleep(0.6)
        self.assertEqual(len(self.mail("reminder")), 2)
        self.ok("PATCH", f"/trips/{trip}", {"starts_at": "2027-05-01T10:00:00Z"})
        self.assertEqual(len(self.mail("reminder")), 4)
        self.assertIn("11:00", self.mail("time_changed")[0]["body"])


class Accounts(Service):
    def test_three_links_an_hour_and_same_reply_for_strangers(self):
        replies = [self.call("POST", "/login/request", {"email": e})
                   for e in [BOSS] * 4 + ["nobody@example.org"]]
        self.assertEqual(len({json.dumps(r) for r in replies}), 1)
        self.assertEqual(len(self.mail("login")), 3)  # one of them was used by setUp

    def test_removal_and_erasure(self):
        ann, bob = self.member("Ann A"), self.member("Bob B")
        trip = self.trip(places=1)
        self.act("signup", trip, ann)
        self.act("signup", trip, bob)
        self.ok("DELETE", f"/members/{ann['id']}")
        self.assertEqual(self.call("GET", "/trips", who=ann["session"])[0], 401)
        self.assertEqual([p["member_id"] for p in self.show(trip)["going"]], [bob["id"]])
        self.assertFalse(self.mail("dropped_out", ann["email"]))
        self.ok("POST", f"/members/{ann['id']}/erase")
        self.assertNotIn("Ann A", json.dumps(self.ok("GET", "/log")))


class MailDown(Service):
    def test_action_goes_through_and_mail_is_retried(self):
        ann = self.member("Ann A")
        trip = self.trip()
        outbox = os.path.join(self.data, "outbox")
        os.rename(outbox, outbox + ".aside")
        self.write("outbox", "in the way")
        self.assertEqual(self.act("signup", trip, ann)[1], {"status": "going"})
        failed = self.ok("GET", "/mail/failures")["failures"]
        self.assertEqual([f["to"] for f in failed], [ann["email"]])
        os.remove(outbox)
        self.clock("2027-04-01T12:05:00Z")
        self.eventually(lambda: self.mail("signed_up", ann["email"]))
        self.assertEqual(self.ok("GET", "/mail/failures")["failures"], [])


class Settings(Service):
    config = {"reminder_days": 1, "club_contact": "hello@club.example"}

    def test_config_and_wording(self):
        ann = self.member("Ann A")
        trip = self.trip()
        self.ok("PATCH", f"/trips/{trip}", {"contacts": []})
        self.act("signup", trip, ann)
        self.assertEqual(self.mail("signed_up")[0]["reply_to"], ["hello@club.example"])

    def test_bad_setting_stops_start(self):
        self.stop()
        self.write("config.json", '{"reminder_hour": 25}')
        env = {**os.environ, "PORT": str(self.port), "DATA_DIR": self.data}
        result = subprocess.run([sys.executable, "server.py"], cwd=ROOT, env=env,
                                capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 1)
        self.assertIn("reminder_hour", result.stderr)


if __name__ == "__main__":
    unittest.main()
