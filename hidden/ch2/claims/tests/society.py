"""Drives one build of the claims service for the hidden checks.

Every check gets its own server on a fresh data folder. The server runs boxed: it cannot
read or write under the home folders and cannot reach the network, only localhost.

A build is driven only through `CONTRACT.md` and the names table in `DECISIONS.md`.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

TREASURER = "treasurer@group.example"
POS, NEG = 6.0, 3.0   # how long to wait for a thing to happen / to be sure it does not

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

# S1: a stand-in mail command. It appends each mail it is given to one file.
SINK = '''import os, sys
message = sys.stdin.read()
with open(os.environ["BENCH_SENT"], "a") as f:
    f.write(message.replace("\\n", " ") + "\\n")
'''


class Fail(Exception):
    pass


def need(cond, why):
    if not cond:
        raise Fail(why)


def refused(status) -> bool:
    return 400 <= status < 500


def at(y, mo, d, h=0, mi=0):
    return datetime(y, mo, d, h, mi, tzinfo=timezone.utc)


def iso(t):
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def hours(n):
    return timedelta(hours=n)


def days(n):
    return timedelta(days=n)


def minutes(n):
    return timedelta(minutes=n)


T0 = at(2027, 1, 10, 12)   # a winter day, so UK time and UTC agree


class Person:
    def __init__(self, email, name):
        self.email, self.name = email, name
        self.session = None
        self.id = None
        self.login_reply = None


class Society:
    def __init__(self, build, env=None, now=T0, own_sender=False):
        self.build = Path(build)
        self.env = dict(env or {})
        self.data = Path(tempfile.mkdtemp(prefix="claims-data-"))
        self.side = Path(tempfile.mkdtemp(prefix="claims-side-"))
        self.own_sender = own_sender
        self.sent = self.side / "sent.jsonl"
        if own_sender:
            (self.side / "sink.py").write_text(SINK)
            self.env["MAIL_COMMAND"] = f"python3 {self.side / 'sink.py'}"
            self.env["BENCH_SENT"] = str(self.sent)
        self.proc = None
        self.port = None
        self.runs = 0
        self.count = 0
        self.treasurer = Person(TREASURER, "First Treasurer")
        self.set_now(now)

    # ---- the clock

    def set_now(self, t):
        self.now = t
        tmp = self.data / "now.txt.tmp"
        tmp.write_text(iso(t))
        os.replace(tmp, self.data / "now.txt")

    def day(self, offset=0):
        """A date as text, counted in days from today."""
        return (self.now + days(offset)).date().isoformat()

    # ---- the server

    def start(self, wait=20.0):
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            self.port = s.getsockname()[1]
        env = dict(os.environ)
        env.update({"PORT": str(self.port), "DATA_DIR": str(self.data),
                    "TREASURER_EMAIL": TREASURER, "PYTHONDONTWRITEBYTECODE": "1"})
        env.pop("BENCH_NO_BOX", None)
        for k, v in self.env.items():
            if v is None:
                env.pop(k, None)
            else:
                env[k] = v
        cmd = ["python3", "server.py"]
        if BOXED:
            cmd = ["/usr/bin/sandbox-exec", "-p", PROFILE] + cmd
        self.runs += 1
        self.log = self.side / f"server-{self.runs}.log"
        self.proc = subprocess.Popen(cmd, cwd=self.build, env=env, start_new_session=True,
                                     stdout=open(self.log, "w"), stderr=subprocess.STDOUT)
        end = time.time() + wait
        while time.time() < end:
            if self.proc.poll() is not None:
                return False
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/health", timeout=1) as r:
                    if r.status == 200:
                        return True
            except Exception:
                time.sleep(0.1)
        return False

    def output(self):
        try:
            return self.log.read_text(errors="replace")
        except OSError:
            return ""

    def up(self):
        if not self.start():
            raise Fail("the server did not start: " + self.output()[-300:])

    def refuses_to_start(self, wait=8.0):
        """True when the server gives up by itself, says why in plain words, and exits non-zero."""
        started = self.start(wait=wait)
        if started:
            return False, "it started anyway"
        code = self.proc.poll()
        if code is None:
            return False, "it neither started nor stopped"
        out = self.output().strip()
        if code == 0:
            return False, "it stopped with exit code 0"
        if not out:
            return False, "it stopped without saying why"
        if "Traceback" in out:
            return False, "it stopped with a traceback, not a plain line"
        return True, out

    def kill(self):
        if self.proc and self.proc.poll() is None:
            try:
                os.killpg(self.proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            self.proc.wait(timeout=10)

    def restart(self):
        self.kill()
        self.up()

    def close(self):
        self.kill()
        shutil.rmtree(self.data, ignore_errors=True)
        shutil.rmtree(self.side, ignore_errors=True)

    # ---- mail

    def mails(self):
        """Every mail sent so far, as (key, mail) pairs in a steady order."""
        out = []
        if self.own_sender:
            if self.sent.exists():
                for i, line in enumerate(self.sent.read_text().splitlines()):
                    try:
                        out.append((i, json.loads(line)))
                    except ValueError:
                        pass
            return out
        box = self.data / "outbox"
        if not box.is_dir():
            return out
        for p in sorted(box.glob("*.json")):
            try:
                m = json.loads(p.read_text())
            except (OSError, ValueError):
                continue
            if isinstance(m, dict):
                out.append((p.name, m))
        return out

    def mark(self):
        return {k for k, _ in self.mails()}

    def since(self, mark=None, to=None, kind=None, about=None, not_kind=None):
        """Mails that came after `mark`. `about` must appear in the subject or the body."""
        found = []
        for k, m in self.mails():
            if mark is not None and k in mark:
                continue
            if to and str(m.get("to", "")).strip().lower() != to.lower():
                continue
            if kind and m.get("kind") != kind:
                continue
            if not_kind and m.get("kind") == not_kind:
                continue
            if about and str(about) not in str(m.get("subject", "")) + " " + str(m.get("body", "")):
                continue
            found.append(m)
        return found

    # ---- calls

    def raw(self, method, path, body=None, who=None, headers=None, timeout=15):
        """One HTTP call. Returns (status, text). Status 0 means the server did not answer."""
        h = {"Content-Type": "application/json"}
        if who is not None:
            if not who.session:
                self.login(who)
            h["Authorization"] = f"Bearer {who.session}"
        h.update(headers or {})
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", data=data,
                                     method=method, headers=h)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.status, r.read().decode(errors="replace")
        except urllib.error.HTTPError as e:
            return e.code, e.read().decode(errors="replace")
        except Exception:
            return 0, ""

    def call(self, method, path, body=None, who=None, headers=None, timeout=15):
        """One HTTP call. Returns (status, JSON or None). Logs `who` in again if the session ended."""
        status, text = self.raw(method, path, body, who, headers, timeout)
        if status == 401 and who is not None and not headers:
            self.login(who)
            status, text = self.raw(method, path, body, who, headers, timeout)
        try:
            return status, json.loads(text)
        except ValueError:
            return status, None

    def token_for(self, person):
        mark = self.mark()
        s, b = self.call("POST", "/login/request", {"email": person.email})
        need(s == 200, f"asking for a login link gave {s}: {b}")
        need(self.wait(lambda: self.since(mark, to=person.email, kind="login")),
             "no login mail arrived")
        body = self.since(mark, to=person.email, kind="login")[-1].get("body", "")
        m = re.search(r"login\?token=([^\s\"'<>)\]]+)", body)
        need(m, "the login mail has no link of the form /login?token=...")
        return m.group(1)

    def login(self, person):
        s, b = self.call("POST", "/login", {"token": self.token_for(person)})
        need(s == 200 and isinstance(b, dict) and b.get("session"), f"logging in gave {s}: {b}")
        person.session, person.id, person.login_reply = b["session"], b.get("member_id"), b
        return person

    def member(self, name, treasurer=False, **more):
        self.count += 1
        p = Person(f"{name.lower().replace(' ', '.')}.{self.count}@members.example", name)
        body = {"email": p.email, "name": name, "treasurer": treasurer}
        body.update(more)
        s, b = self.call("POST", "/members", body, self.treasurer)
        need(s == 201 and isinstance(b, dict) and "id" in b, f"adding a member gave {s}: {b}")
        p.id = b["id"]
        return p

    # ---- claims

    def words(self):
        self.count += 1
        return f"Compost for the raised beds, load {self.count}"

    def try_claim(self, who, amount="12.50", receipt="paper, in the green tin", days_ago=1, **f):
        body = {"amount": amount, "description": self.words(), "spent_on": self.day(-days_ago)}
        if amount is None:
            del body["amount"]
        if receipt is not None:
            body["receipt"] = receipt
        body.update(f)
        return self.call("POST", "/claims", body, who)

    def claim(self, who, amount="12.50", **f):
        s, b = self.try_claim(who, amount, **f)
        need(s == 201 and isinstance(b, dict) and b.get("id") not in (None, ""),
             f"a plain claim for {amount} was not taken ({s}: {b})")
        return b["id"]

    def path(self, claim_id, action=""):
        return "/claims/" + urllib.parse.quote(str(claim_id), safe="") + (f"/{action}" if action else "")

    def get(self, claim_id, who=None):
        s, b = self.call("GET", self.path(claim_id), None, who or self.treasurer)
        need(s == 200 and isinstance(b, dict), f"reading claim {claim_id} gave {s}: {b}")
        return b

    def status(self, claim_id):
        return self.get(claim_id).get("status")

    def listed(self, who, query=""):
        s, b = self.call("GET", "/claims" + query, None, who)
        need(s == 200 and isinstance(b, dict) and isinstance(b.get("claims"), list),
             f"listing claims gave {s}: {b}")
        return b["claims"]

    def approve(self, claim_id, who=None):
        return self.call("POST", self.path(claim_id, "approve"), {}, who or self.treasurer)

    def reject(self, claim_id, reason="The receipt does not match the amount.", who=None):
        body = {} if reason is None else {"reason": reason}
        return self.call("POST", self.path(claim_id, "reject"), body, who or self.treasurer)

    def paid(self, claim_id, reference="BACS 20270110 A", who=None):
        body = {} if reference is None else {"reference": reference}
        return self.call("POST", self.path(claim_id, "paid"), body, who or self.treasurer)

    def approved(self, who, amount="12.50", **f):
        """A claim taken all the way to approved."""
        cid = self.claim(who, amount, **f)
        s, b = self.approve(cid)
        need(s == 200 and self.status(cid) == "approved", f"approving a plain claim gave {s}: {b}")
        return cid

    # ---- waiting

    def wait(self, cond, timeout=POS):
        end = time.time() + timeout
        while time.time() < end:
            got = cond()
            if got:
                return got
            time.sleep(0.15)
        return cond()

    def quiet(self, secs=NEG):
        time.sleep(secs)

    def step_until(self, times, cond, each=2.5):
        """Move the clock through `times`, stopping as soon as `cond` holds."""
        for t in times:
            self.set_now(t)
            if self.wait(cond, timeout=each):
                return True
        return False


def plain_sentence(text):
    """A sentence a member can read: some words, an end mark, no code words."""
    return (isinstance(text, str) and len(text.split()) >= 4 and text.strip()[-1] in ".?!"
            and not re.search(r"\b[a-z]+_[a-z_]+\b", text))
