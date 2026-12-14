"""HTTP: routing, reading and writing JSON, and starting the server."""

import json
import logging
import os
import re
import threading
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from . import auth, claims, members, store
from .clock import Clock
from .errors import Refused
from .mail import Outbox

MAX_BODY = 64 * 1024

# Who may make a call.
ANYONE, MEMBER, TREASURER = "anyone", "member", "treasurer"

ID = r"([0-9]{1,18})"  # 18 digits always fits in the database
ROUTES = [
    ("GET", r"/health", ANYONE, lambda app, request: (200, {"status": "ok"})),
    ("POST", r"/login/request", ANYONE, auth.request_link),
    ("POST", r"/login", ANYONE, auth.log_in),
    ("POST", r"/logout", MEMBER, auth.log_out),
    ("GET", r"/members", TREASURER, members.list_all),
    ("POST", r"/members", TREASURER, members.add),
    ("DELETE", rf"/members/{ID}", TREASURER, members.remove),
    ("GET", r"/claims", MEMBER, claims.list_visible),
    ("POST", r"/claims", MEMBER, claims.submit),
    ("GET", rf"/claims/{ID}", MEMBER, claims.show),
    ("POST", rf"/claims/{ID}/approve", TREASURER, claims.approve),
    ("POST", rf"/claims/{ID}/reject", TREASURER, claims.reject),
    ("POST", rf"/claims/{ID}/paid", TREASURER, claims.mark_paid),
]


@dataclass
class Request:
    authorization: str
    body: dict
    member: object = None  # the logged-in member's database row


class App:
    def __init__(self, data_dir: Path, treasurer_email: str):
        data_dir.mkdir(parents=True, exist_ok=True)
        self.clock = Clock(data_dir)
        self.outbox = Outbox(data_dir)
        self.db = store.connect(data_dir)
        self.lock = threading.Lock()
        with self.db:
            members.ensure_first_treasurer(self.db, treasurer_email)

    def handle(self, method: str, path: str, authorization: str, raw_body: bytes):
        for route_method, pattern, access, action in ROUTES:
            match = re.fullmatch(pattern, path)
            if match and route_method == method:
                break
        else:
            raise Refused(404, "No such endpoint")

        # One request at a time, each in a transaction: two treasurers cannot both
        # act on a claim, and a failure (including in sending mail) changes nothing.
        with self.lock, self.db:
            request = Request(authorization, {})
            if access != ANYONE:
                request.member = auth.member_for(self, authorization)
                if access == TREASURER and not request.member["treasurer"]:
                    raise Refused(403, "Only a treasurer can do that")
            request.body = parse_body(raw_body)
            return action(self, request, *map(int, match.groups()))


def parse_body(raw: bytes) -> dict:
    if not raw.strip():
        return {}
    try:
        body = json.loads(raw)
    except (ValueError, RecursionError):
        raise Refused(400, "The request body is not valid JSON")
    if not isinstance(body, dict):
        raise Refused(400, "The request body must be a JSON object")
    return body


class Handler(BaseHTTPRequestHandler):
    timeout = 30  # seconds; drops clients that stall

    def respond(self) -> None:
        try:
            status, reply = self.server.app.handle(
                self.command,
                urlsplit(self.path).path,
                self.headers.get("Authorization", ""),
                self.read_body(),
            )
        except Refused as refusal:
            status, reply = refusal.status, {"error": refusal.message}
        except Exception:
            logging.exception("Error handling %s %s", self.command, self.path)
            status, reply = 500, {"error": "Something went wrong on the server"}
        self.send_json(status, reply)

    do_GET = do_POST = do_PUT = do_PATCH = do_DELETE = respond

    def read_body(self) -> bytes:
        if self.headers.get("Transfer-Encoding"):
            raise Refused(411, "Send a Content-Length, not a chunked body")
        length = self.headers.get("Content-Length", "0")
        if not re.fullmatch(r"[0-9]+", length):
            raise Refused(400, "Bad Content-Length")
        if len(length) > 9 or int(length) > MAX_BODY:
            raise Refused(413, "The request body is too large")
        return self.rfile.read(int(length))

    def send_json(self, status: int, reply: dict) -> None:
        data = json.dumps(reply).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def send_error(self, code, message=None, explain=None) -> None:
        # The base class uses this for malformed requests; keep those JSON too.
        self.send_json(code, {"error": message or "Bad request"})


class Server(ThreadingHTTPServer):
    request_queue_size = 64

    def __init__(self, port: int, app: App):
        self.app = app
        super().__init__(("127.0.0.1", port), Handler)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    # The data includes live login links and people's claims: owner access only.
    os.umask(0o077)
    try:
        port = int(os.environ["PORT"])
        data_dir = Path(os.environ["DATA_DIR"])
    except (KeyError, ValueError):
        raise SystemExit("Set PORT (a number) and DATA_DIR (a folder)")
    app = App(data_dir, os.environ.get("TREASURER_EMAIL", ""))
    with Server(port, app) as server:
        logging.info("Listening on http://127.0.0.1:%s", port)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
