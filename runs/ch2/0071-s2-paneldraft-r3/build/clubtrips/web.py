"""HTTP: routing, who may call what, and starting up."""
import json
import os
import re
import sys
import threading
import time
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from zoneinfo import ZoneInfo

from . import auth, bookings, config, fields, members, trips
from .app import App
from .clock import Clock, iso
from .db import Database
from .errors import Refused
from .mail import Mailer, load_sender

MAX_BODY = 64 * 1024
ROUTES = []  # (method, pattern, who, handler)


def route(method, path, who="member"):
    """who: "anyone", "member" (logged in) or "organiser"."""
    def register(handler):
        pattern = re.compile(path.replace("{id}", r"(\d{1,12})"))
        ROUTES.append((method, pattern, who, handler))
        return handler
    return register


class Request:
    def __init__(self, tx, user, session, body, query, args):
        self.tx, self.user, self.session = tx, user, session
        self.body, self.query, self.args = body, query, args

    @property
    def id(self):
        return int(self.args[0])

    def subject(self):
        """The member a booking call is about: the caller, or (organisers only) `member_id`."""
        member_id = self.body.get("member_id")
        if member_id is None or member_id == self.user["id"]:
            return self.user
        if not self.user["organiser"]:
            raise Refused("Only an organiser can do that for someone else.", 403)
        return members.get_active(self.tx, fields.whole(member_id, "member_id", 1, 10**12))


@route("GET", "/health", "anyone")
def health(r):
    return 200, {"ok": True}


@route("POST", "/login/request", "anyone")
def login_request(r):
    auth.request_link(r.tx, fields.text(r.body.get("email"), "Email", 254))
    return 200, {"message": "If that address belongs to a member, a login link is on its way."}


@route("POST", "/login", "anyone")
def login(r):
    return 200, auth.log_in(r.tx, fields.text(r.body.get("token"), "Token"))


@route("POST", "/logout")
def logout(r):
    auth.log_out(r.tx, r.session)
    return 200, {}


@route("POST", "/logout/all")
def logout_all(r):
    auth.log_out_everywhere(r.tx, r.user["id"])
    return 200, {}


@route("GET", "/members", "organiser")
def member_list(r):
    return 200, {"members": members.listing(r.tx)}


@route("POST", "/members", "organiser")
def member_add(r):
    return 201, {"id": members.add(r.tx, r.user, r.body)}


@route("PATCH", "/members/{id}", "organiser")
def member_edit(r):
    members.edit(r.tx, r.user, r.id, r.body)
    return 200, {}


@route("DELETE", "/members/{id}", "organiser")
def member_remove(r):
    members.remove(r.tx, r.user, r.id)
    return 200, {}


@route("GET", "/trips")
def trip_list(r):
    past = r.query.get("past", [""])[0] in ("1", "true")
    return 200, {"trips": trips.listing(r.tx, r.user, past)}


@route("POST", "/trips", "organiser")
def trip_create(r):
    return 201, {"id": trips.create(r.tx, r.user, r.body)}


@route("GET", "/trips/{id}")
def trip_show(r):
    return 200, trips.view(r.tx, trips.get(r.tx, r.id), r.user, detail=True)


@route("PATCH", "/trips/{id}", "organiser")
def trip_edit(r):
    trips.edit(r.tx, r.user, r.id, r.body)
    return 200, {}


@route("POST", "/trips/{id}/cancel", "organiser")
def trip_cancel(r):
    trips.cancel(r.tx, r.user, r.id, r.body)
    return 200, {}


@route("POST", "/trips/{id}/signup")
def signup(r):
    guest = r.body.get("guest_name")
    if guest is not None:
        guest = fields.text(guest, "Guest name", 100)
    return 200, bookings.sign_up(r.tx, r.user, r.subject(), trips.get(r.tx, r.id), guest)


@route("POST", "/trips/{id}/dropout")
def dropout(r):
    """With {"guest_only": true}, only the guest comes off."""
    action = bookings.remove_guest if fields.flag(r.body.get("guest_only", False), "guest_only") \
        else bookings.drop_out
    action(r.tx, r.user, r.subject(), trips.get(r.tx, r.id))
    return 200, {}


@route("POST", "/trips/{id}/accept")
def accept(r):
    return 200, bookings.accept(r.tx, r.user, r.subject(), trips.get(r.tx, r.id))


@route("GET", "/log", "organiser")
def read_log(r):
    rows = r.tx.all(
        "SELECT l.*, a.name AS actor_name, m.name AS member_name, t.title AS trip_title FROM log l"
        " LEFT JOIN members a ON a.id = l.actor_id LEFT JOIN members m ON m.id = l.member_id"
        " LEFT JOIN trips t ON t.id = l.trip_id ORDER BY l.id")
    return 200, {"log": [dict(row, at=iso(row["at"]), at_local=r.tx.clock.short(row["at"]),
                              actor_name=row["actor_name"] or "automatic") for row in rows]}


@route("GET", "/mail/failures", "organiser")
def mail_failures(r):
    # No bodies: a login email holds a link that would let the reader in as that member.
    rows = r.tx.all("SELECT * FROM mail WHERE sent_at IS NULL AND attempts > 0 ORDER BY id")
    return 200, {"failures": [
        {"to": row["recipient"], "subject": row["subject"], "kind": row["kind"],
         "attempts": row["attempts"], "error": row["error"], "created_at": iso(row["created_at"]),
         "created_at_local": r.tx.clock.short(row["created_at"]), "retrying": not row["gave_up"]}
        for row in rows]}


class Handler(BaseHTTPRequestHandler):
    timeout = 30
    server_version = "clubtrips"

    def _reply(self, status, data):
        payload = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(payload)

    def send_error(self, code, message=None, explain=None):
        """Errors raised by the standard library (e.g. unknown methods) are JSON too."""
        self.close_connection = True
        self._reply(405 if code == 501 else code, {"error": message or "Bad request."})

    def log_message(self, format, *args):
        pass

    def _read_body(self):
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            raise Refused("Bad Content-Length.", 400)
        if not 0 <= length <= MAX_BODY:
            raise Refused("The request is too large.", 413)
        raw = self.rfile.read(length)
        if not raw.strip():
            return {}
        try:
            body = json.loads(raw)
            json.dumps(body, ensure_ascii=False).encode()  # rejects unpaired surrogates
        except (ValueError, RecursionError):
            raise Refused("The request body isn't valid JSON.", 400)
        if not isinstance(body, dict):
            raise Refused("The request body must be a JSON object.", 400)
        return body

    def _handle(self):
        started = time.monotonic()
        url = urlsplit(self.path)
        try:
            body = self._read_body()
            matches = [(m, p.fullmatch(url.path), who, h) for m, p, who, h in ROUTES]
            found = next((x for x in matches if x[1] and x[0] == self.command), None)
            if not found:
                wrong_method = any(x[1] for x in matches)
                raise Refused("That isn't something you can do here.", 405 if wrong_method else 404)
            _, match, who, handler = found
            app = self.server.app
            with app.tx() as tx:
                user = session = None
                if who != "anyone":
                    scheme, _, session = (self.headers.get("Authorization") or "").partition(" ")
                    if scheme.lower() != "bearer":
                        raise Refused("Please log in.", 401)
                    user = auth.member_for_session(tx, session.strip())
                    session = session.strip()
                    if who == "organiser" and not user["organiser"]:
                        raise Refused("Only organisers can do that.", 403)
                status, data = handler(Request(tx, user, session, body, parse_qs(url.query), match.groups()))
                if self.command != "GET":
                    bookings.send_due_reminders(tx)  # someone may just have got a place
            if self.command != "GET":
                app.mailer.flush(timeout=0.25 if handler is login_request else 2)
            if handler is login_request:
                # Take the same time whether or not the address is a member's.
                time.sleep(max(0, 0.25 - (time.monotonic() - started)))
        except Refused as refusal:
            status, data = refusal.status, {"error": str(refusal)}
        except Exception:
            traceback.print_exc()
            status, data = 500, {"error": "Something went wrong on our side."}
        self._reply(status, data)

    do_GET = do_POST = do_PATCH = do_DELETE = _handle


class Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 128  # everyone signs up the minute a popular trip opens


def run_timer(app):
    while True:
        try:
            with app.tx() as tx:
                bookings.tick(tx)
        except Exception:
            traceback.print_exc()
        time.sleep(0.5)


def build_app(data_dir, organiser_email, mail_sender=""):
    data_dir.mkdir(parents=True, exist_ok=True)
    settings = config.load(data_dir, organiser_email)
    clock = Clock(data_dir, ZoneInfo(settings["timezone"]))
    database = Database(data_dir / "club.db")
    app = App(settings, clock, database, Mailer(database, clock, load_sender(mail_sender, data_dir)))
    with app.tx() as tx:
        if not tx.one("SELECT 1 FROM members"):
            if not organiser_email:
                raise config.ConfigError("Set ORGANISER_EMAIL to create the first organiser.")
            members.create_first_organiser(tx, organiser_email)
    return app


def main():
    try:
        port = int(os.environ["PORT"])
        data_dir = Path(os.environ["DATA_DIR"])
    except (KeyError, ValueError):
        sys.exit("Set PORT (a number) and DATA_DIR (a folder).")
    try:
        app = build_app(data_dir, os.environ.get("ORGANISER_EMAIL", "").strip(),
                        os.environ.get("MAIL_SENDER", "").strip())
    except (config.ConfigError, Refused, ImportError, AttributeError) as error:
        sys.exit(f"Cannot start: {error}")
    server = Server(("127.0.0.1", port), Handler)
    server.app = app
    threading.Thread(target=app.mailer.run_forever, daemon=True).start()
    threading.Thread(target=run_timer, args=(app,), daemon=True).start()
    print(f"Listening on http://127.0.0.1:{port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
