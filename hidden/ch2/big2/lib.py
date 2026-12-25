"""Helpers and the registry for BIG1's change checks. A check module under checks/ does
`from lib import *` and registers functions with @check(ticket, "a").  Each check gets a `Club`
(signup/tests/club.py) on a fresh data folder, already started unless start=False."""
import json, os, re, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "signup" / "tests"))
import club as _club  # noqa: E402
from club import (CHAIR, REMIND, START, T0, Fail, Person, addresses, at, days, hours,  # noqa: E402,F401
                  iso, minutes, need, plain_message, reminder_times)

CHECKS = {}


class Club(_club.Club):
    """A check may move the clock past a session's life (90 days in the starting tree, which no
    ticket is about), so a call refused with 401 logs the person in again, once."""

    def call(self, method, path, body=None, who=None, headers=None, timeout=15):
        had = isinstance(who, Person) and who.session is not None and not self.header_auth
        reply = super().call(method, path, body, who, headers, timeout)
        if had and reply[0] == 401:
            old, who.session = who.session, None
            try:
                self.login(who)
            except Fail:
                who.session = old
                return reply
            reply = super().call(method, path, body, who, headers, timeout)
        return reply


def check(ticket, part, tags=(), until=None, **options):
    """ticket: 1..90; part: "a", "b", "c" (the ticket's own checks) or "r", "s" (retention checks: they test
    an earlier behaviour that this ticket could break, and count from this ticket on). tags: "wording"
    and/or "export". options go to Club:
    config=, header_auth=, own_sender=, env=, now=; start=False to start the server yourself.
    until=m: the rule this check tests is reversed by ticket m, so the check is due only from its own
    ticket up to ticket m - 1 (after m it is not scored: a correct build now behaves differently)."""
    def register(fn):
        name = f"T{ticket:02d}{part}"
        assert name not in CHECKS, "two checks named " + name
        fn.ticket, fn.tags, fn.options, fn.until = ticket, tuple(tags), options, until
        fn.retention = part in ("r", "s")
        assert part in ("a", "b", "c", "r", "s"), "part must be a, b, c, r or s"
        CHECKS[name] = fn
        return fn
    return register


def ok(reply, status=None):
    """reply is (status, json) from c.call; returns the json of a 2xx reply."""
    s, j = reply
    need(s == status if status else 200 <= s < 300, f"expected {status or '2xx'}, got {s} {str(j)[:200]}")
    return j if isinstance(j, dict) else {}


def refused(reply, status=None):
    """A 4xx (or exactly `status`) reply with a `message`; returns the json."""
    s, j = reply
    need(s == status if status else 400 <= s < 500, f"expected a refusal{f' {status}' if status else ''}, got {s} {str(j)[:200]}")
    need(isinstance(j, dict) and isinstance(j.get("message"), str) and j["message"].strip(), "refusal has no message")
    return j


def export(c):
    return ok(c.call("GET", "/export", None, c.chair), 200)


def reloaded(c, doc):
    """A new server started on an empty data folder with IMPORT_FILE=doc. Returns (club, chair);
    the chair and members must be logged in afresh (their sessions are cleared)."""
    path = Path(tempfile.mkdtemp(prefix="club-import-")) / "import.json"
    path.write_text(doc if isinstance(doc, str) else json.dumps(doc))
    d = Club(c.build, env=dict(c.env, IMPORT_FILE=str(path)), now=c.now, header_auth=c.header_auth)
    d.up()
    return d


def old_export():
    """The export file made by the service before any of these changes (old-export.json), as a dict."""
    return json.loads((HERE / "old-export.json").read_text())
