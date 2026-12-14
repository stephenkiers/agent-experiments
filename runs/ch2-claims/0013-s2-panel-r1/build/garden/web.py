"""HTTP: routing, reading requests, writing replies, and starting up."""

import json
import logging
import os
import re
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qsl, urlsplit

from . import auth, claims, export, jobs, mail, members, settings, store
from .clock import Clock
from .errors import Refused

ROOT = Path(__file__).resolve().parent.parent
MAX_BODY = 64 * 1024
TICK_SECONDS = 0.25
ID = r"([0-9]{1,15})"

# (method, path, handler, needs a session)
ROUTES = [(method, re.compile(path), handler, private) for method, path, handler, private in [
    ("POST", "/login/request", auth.request_link, False),
    ("POST", "/login", auth.log_in, False),
    ("POST", "/logout", auth.log_out, True),
    ("GET", "/members", members.listing, True),
    ("POST", "/members", members.add, True),
    ("PATCH", f"/members/{ID}", members.change, True),
    ("DELETE", f"/members/{ID}", members.remove, True),
    ("GET", "/claims", claims.listing, True),
    ("POST", "/claims", claims.submit, True),
    ("GET", f"/claims/{ID}", claims.show, True),
    ("POST", f"/claims/{ID}/approve", claims.approve, True),
    ("POST", f"/claims/{ID}/reject", claims.reject, True),
    ("POST", f"/claims/{ID}/paid", claims.mark_paid, True),
    ("POST", f"/claims/{ID}/withdraw", claims.withdraw, True),
    ("POST", f"/claims/{ID}/resubmit", claims.resubmit, True),
    ("GET", "/settings", settings.get, True),
    ("PUT", "/settings", settings.put, True),
    ("GET", "/settings/history", settings.history, True),
    ("GET", "/categories", settings.categories, True),
    ("GET", "/export/claims.csv", export.claims_csv, True),
]]


class App:
    def __init__(self, data_dir, treasurer_email, mail_command=None,
                 site_url="https://garden.example"):
        self.lock = threading.RLock()  # one request or job at a time
        self.db = store.open_database(data_dir)
        self.clock = Clock(data_dir)
        self.categories = settings.load_categories(ROOT / "categories.txt")
        self.site_url = site_url.rstrip("/")
        with self.db:
            members.create_first_treasurer(self.db, treasurer_email)
        self.sender = mail.Sender(self.db, self.lock, data_dir, mail_command)

    def tick(self):
        with self.lock:
            with self.db:
                jobs.run_due(self)
            self.sender.flush()

    def run_jobs_forever(self):
        while True:
            try:
                self.tick()
            except Exception:
                logging.exception("timed work failed")
            time.sleep(TICK_SECONDS)


class Request:
    def __init__(self, body, query, session):
        self.body, self.query, self.session = body, query, session
        self.member = None

    @property
    def reads_all(self):
        return bool(self.member["treasurer"] or self.member["examiner"])

    def require_treasurer(self):
        if not self.member["treasurer"]:
            raise Refused(403, "only a treasurer can do that")

    def require_reader(self):
        if not self.reads_all:
            raise Refused(403, "only a treasurer or the examiner can see that")

    def require_claimant(self):
        if self.member["examiner"]:
            raise Refused(403, "the examiner's account can read but not change anything")


class Handler(BaseHTTPRequestHandler):
    timeout = 30
    app = None  # set by main()

    def _body(self):
        length = self.headers.get("Content-Length", "0")
        if not re.fullmatch(r"[0-9]{1,9}", length):
            raise Refused(400, "bad Content-Length")
        if int(length) > MAX_BODY:
            raise Refused(413, "request too large")
        raw = self.rfile.read(int(length))
        if not raw.strip():
            return {}
        try:
            body = json.loads(raw.decode("utf-8"))
        except (ValueError, RecursionError):
            raise Refused(400, "the body is not valid JSON") from None
        if not isinstance(body, dict):
            raise Refused(400, "the body must be a JSON object")
        return body

    def _answer(self):
        url = urlsplit(self.path)
        body = self._body()
        if self.command == "GET" and url.path == "/health":
            return 200, {"ok": True}

        matches = [(route, match) for route in ROUTES
                   if (match := route[1].fullmatch(url.path))]
        if not matches:
            raise Refused(404, "no such address")
        for (method, _, handler, private), match in matches:
            if method == self.command:
                break
        else:
            raise Refused(405, "method not allowed")

        scheme, _, session = self.headers.get("Authorization", "").partition(" ")
        request = Request(body, dict(parse_qsl(url.query)),
                          session.strip() if scheme.lower() == "bearer" else "")
        app = self.app
        app.tick()  # anything already due happens before this request
        with app.lock:
            with app.db:  # commits, or rolls back if the call is refused
                if private:
                    request.member = auth.member_for(app, request.session)
                reply = handler(app, request, *map(int, match.groups()))
            app.sender.flush()
        return reply

    def _handle(self):
        try:
            status, payload = self._answer()
        except Refused as refusal:
            status, payload = refusal.status, refusal.body
        except Exception:
            logging.exception("request failed")
            status, payload = 500, {"error": "something went wrong"}

        if isinstance(payload, str):  # the only text reply is the CSV export
            data, kind = payload.encode("utf-8"), "text/csv; charset=utf-8"
        else:
            data, kind = json.dumps(payload).encode("utf-8"), "application/json"
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    do_GET = do_POST = do_PUT = do_PATCH = do_DELETE = _handle


class Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 64


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    port = os.environ.get("PORT")
    data_dir = os.environ.get("DATA_DIR")
    if not port or not data_dir:
        raise SystemExit("Set PORT and DATA_DIR.")
    Handler.app = App(Path(data_dir), os.environ.get("TREASURER_EMAIL"),
                      os.environ.get("MAIL_COMMAND"),
                      os.environ.get("SITE_URL") or "https://garden.example")
    server = Server(("127.0.0.1", int(port)), Handler)
    threading.Thread(target=Handler.app.run_jobs_forever, daemon=True).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
