"""Runs the real server in a temporary folder and talks to it over HTTP."""
import json, os, re, shutil, socket, subprocess, sys, tempfile, time, unittest, urllib.error, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BOSS = "boss@example.com"
# Saturday 1 May 2027. London is on summer time, one hour ahead of UTC.
NOW = "2027-05-01T08:00:00Z"
TRIP_AT = "2027-05-15T09:00:00Z"          # 10:00 in London
LATE = "2027-05-14T12:00:00Z"             # 21 hours before the trip


def can_listen():
    try:
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
        return True
    except PermissionError:
        return False


# Some sandboxes forbid opening any port. There the tests call the same request handler directly,
# inside this process: everything is exercised except the thin HTTP layer in server.py.
OVER_HTTP = can_listen()
if not OVER_HTTP:
    print("NOTE: cannot open a port here, so tests call the application directly, not over HTTP.",
          file=sys.stderr)


class ServerCase(unittest.TestCase):
    config = None          # dict written to config.json before the first start
    extra_env = {}

    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.data = self.dir / "data"
        self.data.mkdir()
        self.clock(NOW)
        if self.config is not None:
            (self.data / "config.json").write_text(json.dumps(self.config))
        self.proc = None
        self.start()
        self.addCleanup(self.stop)
        self.boss = self.login(BOSS)

    # server
    def env(self):
        self.port = 1
        if OVER_HTTP:
            with socket.socket() as s:
                s.bind(("127.0.0.1", 0))
                self.port = s.getsockname()[1]
        return dict(os.environ, PORT=str(self.port), DATA_DIR=str(self.data),
                    ORGANISER_EMAIL=BOSS, **self.extra_env)

    def start(self):
        if not OVER_HTTP:
            return self.start_inside()
        self.proc = subprocess.Popen([sys.executable, "server.py"], cwd=ROOT, env=self.env(),
                                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(200):
            try:
                if self.call("GET", "/health")[0] == 200:
                    return
            except OSError:
                time.sleep(0.05)
        self.fail("server did not start")

    def start_inside(self):
        from club.app import App
        env = self.env()
        extra = env.get("PYTHONPATH") if "PYTHONPATH" in self.extra_env else None
        if extra:
            sys.path.insert(0, extra)
            self.addCleanup(sys.path.remove, extra)
            sys.modules.pop(env.get("MAIL_SENDER"), None)
        saved = dict(os.environ)
        os.environ.update(env)          # the club's sender module may read the environment
        self.addCleanup(lambda: (os.environ.clear(), os.environ.update(saved)))
        self.app = App(env)
        self.app.start()
        self.proc = self.app

    def stop(self):
        if self.proc and not OVER_HTTP:
            self.app.stop()
            self.proc = None
        if self.proc:
            self.proc.terminate()
            self.proc.wait(10)
            self.proc = None

    def clock(self, when):
        tmp = self.data / "now.tmp"
        tmp.write_text(when)
        os.replace(tmp, self.data / "now.txt")

    # HTTP
    def call(self, method, path, body=None, session=None):
        if not OVER_HTTP:
            auth = "Bearer " + session if session else None
            raw = b"" if body is None else json.dumps(body).encode()
            status, reply = self.app.handle(method, path, auth, raw)
            return status, json.loads(json.dumps(reply))
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", method=method,
                                     data=None if body is None else json.dumps(body).encode())
        if session:
            req.add_header("Authorization", "Bearer " + session)
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                return r.status, json.load(r)
        except urllib.error.HTTPError as e:
            return e.code, json.load(e)

    def ok(self, method, path, body=None, session=None):
        status, reply = self.call(method, path, body, session)
        self.assertIn(status, (200, 201), reply)
        return reply

    def refused(self, code, method, path, body=None, session=None):
        status, reply = self.call(method, path, body, session)
        self.assertTrue(400 <= status < 500, (status, reply))
        self.assertEqual(reply["error"], code, reply)
        self.assertTrue(reply["message"])

    # mail
    def mail(self, to=None, kind=None):
        found = [json.loads(p.read_text()) for p in sorted((self.data / "outbox").glob("*.json"))]
        return [m for m in found if to in (None, m["to"]) and kind in (None, m["kind"])]

    def wait_mail(self, to=None, kind=None, count=1):
        end = time.time() + 3
        while time.time() < end and len(self.mail(to, kind)) < count:
            time.sleep(0.05)
        self.assertEqual(len(self.mail(to, kind)), count, (to, kind))
        return self.mail(to, kind)

    def pause(self):
        time.sleep(0.8)

    # shortcuts
    def token(self, email):
        body = self.wait_mail_any(email, "login")[-1]["body"]
        return re.search(r"https://club\.example/login\?token=([\w-]+)", body).group(1)

    def wait_mail_any(self, to, kind):
        end = time.time() + 3
        while time.time() < end and not self.mail(to, kind):
            time.sleep(0.05)
        return self.mail(to, kind)

    def login(self, email):
        self.ok("POST", "/login/request", {"email": email})
        return self.ok("POST", "/login", {"token": self.token(email)})["session"]

    def member(self, first, last="Smith", organiser=False):
        email = f"{first.lower()}@example.com"
        mid = self.ok("POST", "/members", {"email": email, "name": f"{first} {last}",
                      "phone": "07700 900000", "organiser": organiser}, self.boss)["id"]
        return Person(mid, email, self.login(email))

    def trip(self, places=1, starts_at=TRIP_AT, title="Ridge walk"):
        return self.ok("POST", "/trips", {"title": title, "starts_at": starts_at,
                       "places": places}, self.boss)["id"]

    def signup(self, t, p, **body):
        return self.ok("POST", f"/trips/{t}/signup", body, p.session)

    def dropout(self, t, p, **body):
        return self.ok("POST", f"/trips/{t}/dropout", body, p.session)

    def view(self, t, session):
        return self.ok("GET", f"/trips/{t}", session=session)


class Person:
    def __init__(self, mid, email, session):
        self.id, self.email, self.session = mid, email, session
