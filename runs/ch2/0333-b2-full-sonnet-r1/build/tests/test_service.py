"""End-to-end tests against a real server. Run: python3 -m unittest discover tests"""
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ORG = "org@example.org"


class Server:
    def __init__(self, data, config=None, **env):
        self.data = data
        self.clock("2027-05-01T08:00:00Z")
        if config:
            with open(os.path.join(data, "config.json"), "w") as f:
                json.dump(config, f)
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            self.port = s.getsockname()[1]
        self.env = {**os.environ, "PORT": str(self.port), "DATA_DIR": data,
                    "ORGANISER_EMAIL": ORG, **env}
        self.start()
        self.sessions = {}

    def start(self):
        self.process = subprocess.Popen([sys.executable, "server.py"], cwd=ROOT, env=self.env,
                                        stderr=subprocess.DEVNULL)
        for _ in range(100):
            try:
                if self.call(None, "GET", "/health")[0] == 200:
                    return
            except OSError:
                time.sleep(0.05)
        raise RuntimeError("server did not start")

    def stop(self):
        self.process.kill()
        self.process.wait()

    def clock(self, moment):
        with open(os.path.join(self.data, "now.txt"), "w") as f:
            f.write(moment)

    def call(self, who, method, path, body=None):
        headers = {}
        if who:
            headers["Authorization"] = "Bearer " + self.session(who)
        request = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}", method=method, headers=headers,
            data=None if body is None else json.dumps(body).encode())
        try:
            with urllib.request.urlopen(request, timeout=10) as reply:
                return reply.status, json.load(reply)
        except urllib.error.HTTPError as e:
            return e.code, json.load(e)

    def mail(self, kind=None, to=None):
        folder = os.path.join(self.data, "outbox")
        found = []
        for name in sorted(os.listdir(folder)):
            if name.endswith(".json"):
                with open(os.path.join(folder, name)) as f:
                    message = json.load(f)
                if kind in (None, message["kind"]) and to in (None, message["to"]):
                    found.append(message)
        return found

    def session(self, email):
        if email not in self.sessions:
            self.call(None, "POST", "/login/request", {"email": email})
            token = self.mail("login", email)[-1]["body"].split("token=")[1].split()[0]
            self.sessions[email] = self.call(None, "POST", "/login", {"token": token})[1]["session"]
        return self.sessions[email]

    def add(self, name, organiser=False):
        email = name.split()[0].lower() + "@example.org"
        status, reply = self.call(ORG, "POST", "/members", {
            "email": email, "name": name, "phone": "0123", "organiser": organiser})
        assert status == 201, reply
        return email, reply["id"]

    def trip(self, places, starts_at="2027-05-10T08:00:00Z"):
        return "/trips/%d" % self.call(ORG, "POST", "/trips", {
            "title": "Hill walk", "starts_at": starts_at, "places": places})[1]["id"]


class Base(unittest.TestCase):
    config = None

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = folder.name
        self.s = Server(os.path.join(self.mkdir("data")), self.config)
        self.addCleanup(lambda: self.s.stop())

    def mkdir(self, name):
        path = os.path.join(self.folder, name)
        os.makedirs(path)
        return path

    def post(self, who, path, body=None):
        return self.s.call(who, "POST", path, body or {})

    def view(self, who, trip):
        return self.s.call(who, "GET", trip)[1]


class Bookings(Base):
    def setUp(self):
        super().setUp()
        (self.a, _), (self.b, self.b_id), (self.c, _), (self.d, _) = [
            self.s.add(n) for n in ("Ann Ash", "Bob Birch", "Cat Cole", "Dan Dee")]

    def test_guest_pair_is_passed_over_but_keeps_its_spot(self):
        trip = self.s.trip(2)
        self.post(self.a, trip + "/signup")
        self.post(self.b, trip + "/signup")
        self.post(self.c, trip + "/signup", {"guest_name": "Gil"})
        self.post(self.d, trip + "/signup")
        self.post(self.a, trip + "/dropout")
        self.assertEqual(self.view(self.d, trip)["me"], {"status": "going"})
        self.assertEqual(self.view(self.c, trip)["me"], {"status": "waiting", "position": 1})
        self.assertEqual(self.view(self.d, trip)["going"], [{"name": "Bob B."}])
        self.assertNotIn("waiting_count", self.view(self.c, trip))
        self.assertNotIn("going", self.view(self.c, trip))
        self.assertEqual(self.view(ORG, trip)["waiting_count"], 2)
        self.assertEqual(self.post(self.a, trip + "/dropout"), (200, {"status": "none"}))

    def test_late_window_offers_and_first_to_accept_wins(self):
        trip = self.s.trip(1)
        for who in (self.a, self.b, self.c):
            self.post(who, trip + "/signup")
        self.s.clock("2027-05-09T12:00:00Z")
        self.post(self.a, trip + "/dropout")
        self.assertEqual(self.view(self.c, trip)["me"], {"status": "offered"})
        self.assertEqual(len(self.s.mail("offer")), 2)
        self.assertEqual(len(self.s.mail("contact_notice", ORG)), 1)
        self.assertEqual(self.post(self.d, trip + "/signup")[1]["status"], "waiting")
        self.assertEqual(self.post(self.c, trip + "/accept"), (200, {"status": "going"}))
        self.assertEqual(self.post(self.b, trip + "/accept")[1]["error"], "place_gone")

    def test_reminders_once_each_across_restart_and_again_after_a_move(self):
        trip = self.s.trip(3)
        self.post(self.a, trip + "/signup")
        self.s.stop()
        self.s.clock("2027-05-08T08:00:00Z")  # 09:00 in London
        self.s.start()
        time.sleep(1.5)
        self.assertEqual(len(self.s.mail("reminder")), 1)
        self.post(self.b, trip + "/signup")  # late: reminded at once
        self.assertEqual(len(self.s.mail("reminder", self.b)), 1)
        self.s.stop()
        self.s.start()
        time.sleep(1.5)
        self.assertEqual(len(self.s.mail("reminder")), 2)
        self.s.call(ORG, "PATCH", trip, {"starts_at": "2027-05-09T08:00:00Z"})
        time.sleep(1.5)
        self.assertEqual(len(self.s.mail("reminder")), 4)
        self.assertIn("at 09:00", self.s.mail("reminder")[-1]["body"])
        self.assertEqual(self.s.mail("reminder")[-1]["reply_to"], [ORG])

    def test_guest_refused_when_full_and_fewer_places_removes_nobody(self):
        trip = self.s.trip(2)
        self.post(self.a, trip + "/signup")
        self.post(self.b, trip + "/signup")
        status, reply = self.post(self.a, trip + "/signup", {"guest_name": "Gil"})
        self.assertEqual((status, reply["error"]), (409, "trip_full"))
        self.s.call(ORG, "PATCH", trip, {"places": 1})
        self.assertEqual(self.view(ORG, trip)["places_taken"], 2)

    def test_log_switch_off_erase_and_import(self):
        trip = self.s.trip(1)
        self.post(self.a, trip + "/signup")
        self.post(ORG, trip + "/signup", {"member_id": self.b_id})
        entry = self.s.call(ORG, "GET", "/log")[1]["log"][-1]
        self.assertEqual((entry["by"], entry["member"], entry["action"]), (ORG, self.b, "signup"))
        self.assertEqual(self.post(ORG, f"/members/{self.b_id}/erase")[0], 200)
        self.assertEqual(self.s.call(ORG, "DELETE", "/members/1")[1]["error"], "last_organiser")
        exported = self.s.call(ORG, "GET", "/export")[1]
        path = os.path.join(self.folder, "export.json")
        with open(path, "w") as f:
            json.dump(exported, f)
        second = Server(self.mkdir("second"), IMPORT_FILE=path)
        self.addCleanup(second.stop)
        self.assertEqual(second.mail(), [])
        self.assertEqual(second.call(ORG, "GET", "/export")[1], exported)


class LoginAndMail(Base):
    def test_link_limit_and_same_reply_for_strangers(self):
        for address in [" ORG@Example.org "] * 5 + ["stranger@example.org"]:
            self.assertEqual(self.post(None, "/login/request", {"email": address}), (200, {}))
        self.assertEqual(len(self.s.mail()), 3)

    def test_failed_mail_does_not_lose_the_sign_up(self):
        trip = self.s.trip(1)
        self.s.stop()
        with open(os.path.join(self.folder, "broken_sender.py"), "w") as f:
            f.write("def send(message):\n    raise OSError('mail is down')\n")
        self.s.env.update(MAIL_SENDER="broken_sender", PYTHONPATH=self.folder)
        self.s.start()
        self.assertEqual(self.post(ORG, trip + "/signup")[1], {"status": "going"})
        time.sleep(1.5)
        failures = self.s.call(ORG, "GET", "/mail/failures")[1]["failures"]
        self.assertEqual([f["kind"] for f in failures], ["signup"])

    def test_a_rush_for_the_last_place(self):
        from concurrent.futures import ThreadPoolExecutor
        people = [self.s.add(f"P{i} Q")[0] for i in range(12)]
        for who in people:
            self.s.session(who)
        trip = self.s.trip(1)
        with ThreadPoolExecutor(12) as pool:
            replies = list(pool.map(lambda who: self.post(who, trip + "/signup")[1], people))
        self.assertEqual(sum(r["status"] == "going" for r in replies), 1)
        self.assertEqual(sorted(r["position"] for r in replies if "position" in r),
                         list(range(1, 12)))


if __name__ == "__main__":
    unittest.main()
