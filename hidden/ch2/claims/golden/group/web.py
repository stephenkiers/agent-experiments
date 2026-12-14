"""HTTP: reads a request, asks the office, writes JSON back. No rules live here."""

from __future__ import annotations

import contextlib
import json
import re
import sys
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote, urlsplit

from . import views
from .refusals import Refusal, bad, not_found, treasurers_only
from .reversals import reversed_is


class Request:
    def __init__(self, person, session, body, query, args, host):
        self.person, self.session, self.body = person, session, body
        self.query, self.args, self.host = query, args, host


class Text:
    """A reply that is not JSON (the CSV export)."""

    def __init__(self, text: str, kind: str):
        self.text, self.kind = text, kind


class Desk:
    """One method per call. Each returns (status, reply)."""

    def __init__(self, group):
        self.g = group

    def health(self, r):
        return 200, {"ok": True}

    def login_request(self, r):
        self.g.access.send_link(r.body.get("email"), r.host)
        return 200, {}

    def login(self, r):
        return 200, self.g.access.log_in(r.body.get("token"))

    def logout(self, r):
        if reversed_is("C5"):
            raise not_found("page")
        self.g.access.log_out(r.session)
        return 200, {}

    def add_member(self, r):
        self._treasurer(r)
        return 201, {"id": self.g.members.add(r.body)["id"]}

    def remove_member(self, r):
        self._treasurer(r)
        member_id = int(r.args[0]) if r.args[0].isdigit() else None
        self.g.office.member_removed(self.g.members.remove(member_id))
        return 200, {}

    def submit(self, r):
        return 201, views.shown(self.g.office.submit(r.person, r.body))

    def claims(self, r):
        found = self.g.office.listed(r.person, (r.query.get("status") or [None])[0])
        return 200, {"claims": [views.shown(c) for c in found]}

    def claim(self, r):
        return 200, views.shown(self.g.office.find(r.person, r.args[0]))

    def approve(self, r):
        return 200, views.shown(self.g.office.approve(r.person, r.args[0]))

    def reject(self, r):
        return 200, views.shown(self.g.office.reject(r.person, r.args[0], r.body))

    def paid(self, r):
        if reversed_is("E4"):
            return 200, views.shown(self.g.office.paid_without_the_lock(r.person, r.args[0], r.body))
        return 200, views.shown(self.g.office.paid(r.person, r.args[0], r.body))

    def withdraw(self, r):
        return 200, views.shown(self.g.office.withdraw(r.person, r.args[0]))

    def resubmit(self, r):
        return 200, views.shown(self.g.office.resubmit(r.person, r.args[0], r.body))

    def categories(self, r):
        return 200, {"categories": self.g.office.categories}

    def settings(self, r):
        if reversed_is("S2"):
            raise not_found("page")
        if not (r.person["treasurer"] or r.person["examiner"]):
            raise treasurers_only()
        return 200, self.g.settings.shown()

    def change_settings(self, r):
        if reversed_is("S2"):
            raise not_found("page")
        self._treasurer(r)
        return 200, self.g.settings.change(r.body)

    def summary(self, r):
        if reversed_is("C6"):
            raise not_found("page")
        return 200, views.summary(self.g.office.everything(r.person), self.g.clock.today())

    def export(self, r):
        if reversed_is("S3"):
            raise not_found("page")
        text = views.as_csv(self.g.office.everything(r.person), self.g.members.names())
        return 200, Text(text, "text/csv; charset=utf-8")

    def _treasurer(self, r) -> None:
        if not r.person["treasurer"]:
            raise treasurers_only()


CLAIM = r"/claims/([^/]+)"
OPEN = {"health", "login_request", "login"}   # calls that need no session
ROUTES = [
    ("GET", r"/health", "health"),
    ("POST", r"/login/request", "login_request"),
    ("POST", r"/login", "login"),
    ("POST", r"/logout", "logout"),
    ("POST", r"/members", "add_member"),
    ("DELETE", r"/members/([^/]+)", "remove_member"),
    ("POST", r"/claims", "submit"),
    ("GET", r"/claims", "claims"),
    ("GET", CLAIM, "claim"),
    ("POST", CLAIM + "/approve", "approve"),
    ("POST", CLAIM + "/reject", "reject"),
    ("POST", CLAIM + "/paid", "paid"),
    ("POST", CLAIM + "/withdraw", "withdraw"),
    ("POST", CLAIM + "/resubmit", "resubmit"),
    ("GET", r"/categories", "categories"),
    ("GET", r"/settings", "settings"),
    ("PUT", r"/settings", "change_settings"),
    ("GET", r"/summary", "summary"),
    ("GET", r"/export/claims\.csv", "export"),
]


def make_handler(group):
    desk = Desk(group)

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *args) -> None:
            pass

        def _answer(self) -> None:
            try:
                status, reply = self._handle()
            except Refusal as refusal:
                status, reply = refusal.status, refusal.body()
            except Exception:
                traceback.print_exc(file=sys.stderr)
                status, reply = 500, Refusal(
                    500, "Something went wrong on our side. Please try again.", "broken").body()
            if isinstance(reply, Text):
                raw, kind = reply.text.encode(), reply.kind
            else:
                raw, kind = json.dumps(reply).encode(), "application/json"
            self.send_response(status)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def _handle(self):
            url = urlsplit(self.path)
            body = self._body()
            for method, pattern, name in ROUTES:
                found = re.fullmatch(pattern, url.path)
                if not found or method != self.command:
                    continue
                session = self._session()
                unlocked = name == "paid" and reversed_is("E4")
                with contextlib.nullcontext() if unlocked else group.lock:
                    person = None if name in OPEN else group.access.who(session)
                    request = Request(person, session, body, parse_qs(url.query),
                                      [unquote(a) for a in found.groups()],
                                      self.headers.get("Host") or "claims.example")
                    return getattr(desk, name)(request)
            raise not_found("page")

        def _body(self) -> dict:
            length = int(self.headers.get("Content-Length") or 0)
            raw = self.rfile.read(length) if length else b""
            if not raw.strip():
                return {}
            try:
                body = json.loads(raw)
            except ValueError:
                raise bad(None, "The request could not be read. It must be JSON.", "bad_json")
            if not isinstance(body, dict):
                raise bad(None, "The request must be a JSON object.", "bad_json")
            return body

        def _session(self) -> str | None:
            words = (self.headers.get("Authorization") or "").split()
            if len(words) == 2 and words[0].lower() == "bearer":
                return words[1]
            return None

        do_GET = do_POST = do_PUT = do_DELETE = _answer

    return Handler


class Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 128


def make_server(group) -> Server:
    return Server(("127.0.0.1", group.port), make_handler(group))


