"""A club in a temporary folder, driven through App.handle (the same calls HTTP makes)."""
import json
import os
import shutil
import tempfile
import unittest

from club.app import App

BOSS = "boss@club.example"


class ClubTest(unittest.TestCase):
    config = None

    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir, True)
        if self.config is not None:
            with open(os.path.join(self.dir, "config.json"), "w") as f:
                json.dump(self.config, f)
        self.clock("2027-04-01T08:00:00Z")
        self.start()
        self.boss = self.login(BOSS)

    def start(self):
        self.app = App(self.dir, BOSS)
        self.addCleanup(self.app.close)

    def restart(self):
        self.app.close()
        self.start()

    def clock(self, now):
        with open(os.path.join(self.dir, "now.txt"), "w") as f:
            f.write(now)

    def at(self, now):
        """Move the clock and let the timed work run."""
        self.clock(now)
        self.app.tick()

    def call(self, method, path, body=None, who=None, expect=200):
        raw = b"" if body is None else json.dumps(body).encode()
        auth = "Bearer " + who["session"] if who else None
        status, reply = self.app.handle(method, path, auth, raw)
        self.assertEqual(status, expect, f"{method} {path} -> {status} {reply}")
        return reply

    def mail(self, kind=None, to=None):
        folder = os.path.join(self.dir, "outbox")
        out = []
        for name in sorted(os.listdir(folder)) if os.path.isdir(folder) else []:
            with open(os.path.join(folder, name), encoding="utf-8") as f:
                message = json.load(f)
            if kind in (None, message["kind"]) and to in (None, message["to"]):
                out.append(message)
        return out

    def login(self, email):
        self.call("POST", "/login/request", {"email": email})
        body = self.mail("login", email)[-1]["body"]
        token = body.split("https://club.example/login?token=")[1].split()[0]
        return self.call("POST", "/login", {"token": token})

    def member(self, name, organiser=False, phone="07700 900000"):
        email = name.split()[0].lower() + "@example.org"
        self.call("POST", "/members", {"email": email, "name": name, "phone": phone,
                                       "organiser": organiser}, self.boss, 201)
        who = self.login(email)
        who["email"] = email
        return who

    def trip(self, places=2, starts_at="2027-05-01T08:00:00Z", title="Hill walk"):
        return self.call("POST", "/trips", {"title": title, "starts_at": starts_at,
                                            "places": places}, self.boss, 201)["id"]

    def signup(self, trip, who, expect=200, **body):
        return self.call("POST", f"/trips/{trip}/signup", body, who, expect)

    def dropout(self, trip, who, expect=200, **body):
        return self.call("POST", f"/trips/{trip}/dropout", body, who, expect)

    def view(self, trip, who=None):
        return self.call("GET", f"/trips/{trip}", who=who or self.boss)
