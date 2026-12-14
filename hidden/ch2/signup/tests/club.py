"""Test helper: start a build's server boxed in, talk to it, move its clock, read its mail."""
import json, os, re, shutil, signal, socket, subprocess, sys, tempfile, time, urllib.error, urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

CHAIR = "chair@club.example"
POS, NEG = 6.0, 3.0   # seconds to wait for something that should happen / should not happen

PROFILE = """(version 1)
(allow default)
(deny file-read* (subpath "/Users"))
(deny file-write* (subpath "/Users"))
(allow file-read-metadata (subpath "/Users"))
(deny network-outbound)
(allow network-outbound (remote ip "localhost:*"))
"""
BOXED = sys.platform == "darwin" and Path("/usr/bin/sandbox-exec").exists() \
    and not os.environ.get("BENCH_NO_BOX")

SENDER = '''import json, os
def send(message):
    with open(os.environ["BENCH_SENT"], "a") as f:
        f.write(json.dumps(message) + "\\n")
'''


class Fail(Exception):
    pass


def need(cond, why):
    if not cond:
        raise Fail(why)


def at(y, mo, d, h=0, mi=0):
    return datetime(y, mo, d, h, mi, tzinfo=timezone.utc)


def iso(t):
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


T0 = at(2027, 1, 10, 12)        # January: Europe/London is UTC, so default-zone tests need no sums
START = at(2027, 1, 20, 10)     # the usual trip
REMIND = at(2027, 1, 18, 9)     # two days before at 09:00
hours, days, minutes = (lambda n: timedelta(hours=n)), (lambda n: timedelta(days=n)), \
    (lambda n: timedelta(minutes=n))


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Person:
    def __init__(self, name, email, phone, id=None):
        self.name, self.email, self.phone, self.id, self.session = name, email, phone, id, None

    def __repr__(self):
        return self.name


class Club:
    """One server on one fresh data folder."""

    def __init__(self, build, env=None, config=None, now=T0, header_auth=False, own_sender=False,
                 data=None):
        self.build = Path(build)
        self.data = Path(data or tempfile.mkdtemp(prefix="club-data-"))
        self.logs = Path(tempfile.mkdtemp(prefix="club-logs-"))
        self.env = dict(env or {})
        self.header_auth, self.own_sender = header_auth, own_sender
        if header_auth:
            self.env["AUTH"] = "header"
        if own_sender:
            mod = Path(tempfile.mkdtemp(prefix="club-mod-"))
            (mod / "bench_sender.py").write_text(SENDER)
            self.sent = self.logs / "sent.jsonl"
            self.env.update(MAIL_SENDER="bench_sender", BENCH_SENT=str(self.sent),
                            PYTHONPATH=str(mod))
        if config is not None:
            (self.data / "config.json").write_text(
                config if isinstance(config, str) else json.dumps(config))
        self.proc, self.url, self.n, self._cache = None, None, 0, {}
        self.chair = Person("The Chair", CHAIR, "07700 900000")
        self.people = 0
        self.set_now(now)

    # --- the server process
    def start(self, wait=20.0):
        port = free_port()
        env = dict(os.environ, PORT=str(port), DATA_DIR=str(self.data), ORGANISER_EMAIL=CHAIR,
                   PYTHONDONTWRITEBYTECODE="1", **self.env)
        env.pop("BENCH_NO_BOX", None)
        cmd = ["python3", "server.py"]
        if BOXED:
            cmd = ["/usr/bin/sandbox-exec", "-p", PROFILE] + cmd
        self.n += 1
        self.out = self.logs / f"server-{self.n}.log"
        self.proc = subprocess.Popen(cmd, cwd=self.build, env=env, start_new_session=True,
                                     stdout=open(self.out, "w"), stderr=subprocess.STDOUT)
        self.url = f"http://127.0.0.1:{port}"
        end = time.time() + wait
        while time.time() < end:
            try:
                urllib.request.urlopen(self.url + "/health", timeout=1)
                return True
            except Exception:  # noqa: BLE001
                if self.proc.poll() is not None:
                    return False
                time.sleep(0.1)
        return False

    def up(self):
        need(self.start(), "the server did not start: " + self.output()[-300:])
        return self

    def output(self):
        try:
            return self.out.read_text(errors="replace")
        except OSError:
            return ""

    def kill(self):
        if self.proc is None:
            return
        try:
            os.killpg(self.proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        self.proc.wait()

    def restart(self):
        self.kill()
        return self.up()

    def close(self):
        self.kill()
        shutil.rmtree(self.data, ignore_errors=True)

    # --- clock and waiting
    def set_now(self, t):
        self.now = t
        tmp = self.data / "now.txt.tmp"
        tmp.write_text(iso(t))
        os.replace(tmp, self.data / "now.txt")

    def wait(self, cond, timeout=POS):
        end = time.time() + timeout
        while time.time() < end:
            if cond():
                return True
            time.sleep(0.15)
        return bool(cond())

    def quiet(self, secs=NEG):
        time.sleep(secs)

    # --- mail
    def mails(self):
        """Every mail so far as (key, message), oldest first as far as the names tell."""
        if self.own_sender:
            try:
                lines = self.sent.read_text().splitlines()
            except OSError:
                lines = []
            return [(i, json.loads(x)) for i, x in enumerate(lines) if x.strip()]
        box = self.data / "outbox"
        found = []
        try:
            names = sorted(os.listdir(box))
        except OSError:
            names = []
        for name in names:
            if name not in self._cache:
                try:
                    m = json.loads((box / name).read_text())
                    if isinstance(m, dict) and "to" in m:
                        self._cache[name] = m
                except (OSError, ValueError):
                    continue
            if name in self._cache:
                found.append((name, self._cache[name]))
        return found

    def mark(self):
        return {k for k, _ in self.mails()}

    def since(self, mark=(), to=None, kind=None, trip=False):
        """Mail not in `mark`. trip=True leaves out login links and reminders."""
        addr = (to.email if isinstance(to, Person) else to or "").strip().lower()
        out = []
        for k, m in self.mails():
            if k in mark:
                continue
            if addr and str(m.get("to", "")).strip().lower() != addr:
                continue
            if kind and m.get("kind") != kind:
                continue
            if trip and m.get("kind") in ("login", "reminder"):
                continue
            out.append(m)
        return out

    # --- calls
    def call(self, method, path, body=None, who=None, headers=None, timeout=15):
        h = {"Content-Type": "application/json"}
        if isinstance(who, Person):
            if self.header_auth:
                h["X-Member-Email"] = who.email
            else:
                if who.session is None:
                    self.login(who)
                h["Authorization"] = "Bearer " + who.session
        h.update(headers or {})
        data = None
        if method in ("POST", "PATCH", "PUT"):
            data = json.dumps({} if body is None else body).encode()
        req = urllib.request.Request(self.url + path, data=data, method=method, headers=h)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                status, raw = r.status, r.read()
        except urllib.error.HTTPError as e:
            status, raw = e.code, e.read()
        except Exception:  # noqa: BLE001
            return 0, None
        try:
            return status, json.loads(raw)
        except ValueError:
            return status, None

    def token_for(self, person, fresh=True):
        mark = self.mark() if fresh else set()
        if fresh:
            self.call("POST", "/login/request", {"email": person.email})
        need(self.wait(lambda: self.since(mark, person, "login")),
             f"no login mail for {person.email}")
        body = str(self.since(mark, person, "login")[-1].get("body", ""))
        m = re.search(r"login\?token=([^\s\"'<>)\]]+)", body)
        need(m, "the login mail has no link of the form in the contract")
        return m.group(1).rstrip(".,")

    def login(self, person):
        s, j = self.call("POST", "/login", {"token": self.token_for(person)})
        need(s == 200 and isinstance(j, dict) and j.get("session"), f"login failed ({s})")
        person.session = j["session"]
        if person.id is None:
            person.id = j.get("member_id")
        return person

    def member(self, name, organiser=False, email=None):
        self.people += 1
        email = email or (name.lower().replace(" ", ".") + "@members.example")
        p = Person(name, email, f"07700 9{self.people:05d}")
        s, j = self.call("POST", "/members", {"email": p.email, "name": p.name, "phone": p.phone,
                                              "organiser": organiser}, self.chair)
        need(s == 201 and isinstance(j, dict) and "id" in j, f"could not add a member ({s})")
        p.id = j["id"]
        return p

    def members(self, *names):
        return [self.member(n) for n in names]

    def trip(self, places=1, starts=START, title="Winter walk", who=None):
        s, j = self.call("POST", "/trips", {"title": title, "starts_at": iso(starts),
                                            "places": places}, who or self.chair)
        need(s == 201 and isinstance(j, dict) and "id" in j, f"could not create a trip ({s})")
        return j["id"]

    def signup(self, trip, who, **body):
        return self.call("POST", f"/trips/{trip}/signup", body, who)

    def dropout(self, trip, who, **body):
        return self.call("POST", f"/trips/{trip}/dropout", body, who)

    def accept(self, trip, who):
        return self.call("POST", f"/trips/{trip}/accept", {}, who)

    def fill(self, trip, *people):
        """Sign people up in order; every call must be accepted."""
        out = []
        for p in people:
            s, j = self.signup(trip, p)
            need(s == 200 and isinstance(j, dict), f"sign-up refused ({s})")
            out.append(j)
        return out

    def view(self, trip, who=None):
        s, j = self.call("GET", f"/trips/{trip}", None, who or self.chair)
        need(s == 200 and isinstance(j, dict), f"GET /trips/{trip} gave {s}")
        return j

    def going(self, trip):
        return [e.get("member_id") for e in self.view(trip).get("going") or []]

    def waiting(self, trip):
        return [e.get("member_id") for e in self.view(trip).get("waiting") or []]

    def reminders(self, to, mark=()):
        return self.since(mark, to, "reminder")

    def step_until(self, times, cond):
        """Move the clock through `times` until cond() holds."""
        for t in times:
            self.set_now(t)
            if self.wait(cond):
                return True
        return False


def reminder_times(start, zone_offset_hours=0):
    """Clock stops that set off a reminder under any usual policy: 2 days before at 09:00 club
    time, 24 hours before, 1 hour before."""
    nine = (start - days(2)).replace(hour=9, minute=1) - hours(zone_offset_hours)
    return [nine, start - hours(24) + minutes(1), start - hours(1)]


def addresses(value):
    if isinstance(value, str):
        value = [value]
    return {str(v).strip().lower() for v in (value or [])}


def plain_message(body):
    """E6: a message a member could read."""
    m = body.get("message") if isinstance(body, dict) else None
    return (isinstance(m, str) and len(m.split()) >= 4 and m.strip().endswith(".")
            and not re.search(r"[A-Za-z]+_[A-Za-z]+", m))
