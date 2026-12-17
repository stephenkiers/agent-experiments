"""Start-up, the background worker and the HTTP server."""
import json
import logging
import os
import sys
import threading
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from . import api, auth, config, mail, transfer, trips, validate
from .clock import Clock
from .context import Context
from .db import Database, one
from .errors import Refused, StartupError, invalid
from .templates import Templates

log = logging.getLogger("club")
TEMPLATE_FOLDER = Path(__file__).resolve().parent.parent / "templates"
MAX_BODY = 64 * 1024


class App:
    def __init__(self, env):
        data_dir = env.get("DATA_DIR")
        if not data_dir:
            raise StartupError("setting DATA_DIR is needed: the folder to keep data in")
        Path(data_dir).mkdir(parents=True, exist_ok=True)
        self.clock = Clock(data_dir)
        self.config = config.load(data_dir)
        self.templates = Templates(TEMPLATE_FOLDER)
        self.auth = auth.choose(env.get("AUTH"))
        self.sender = (mail.ModuleSender(env["MAIL_SENDER"]) if env.get("MAIL_SENDER")
                       else mail.OutboxSender(data_dir))
        self.db = Database(str(Path(data_dir) / "club.db"))
        self.wake = threading.Event()
        self._first_start(env)

    @contextmanager
    def context(self):
        with self.db.transaction() as conn:
            yield Context(conn, self.config, self.templates, self.clock.now())

    def _first_start(self, env):
        with self.context() as ctx:
            if one(ctx.db, "SELECT 1 FROM meta WHERE key = 'initialised'"):
                return
            if env.get("IMPORT_FILE"):
                transfer.load(ctx, env["IMPORT_FILE"])
            _ensure_organiser(ctx, env.get("ORGANISER_EMAIL"))
            ctx.db.execute("INSERT INTO meta VALUES ('initialised', '1')")

    def work(self):
        """Timed jobs and mail. Looks at the clock twice a second, or at once after a request."""
        while True:
            self.wake.wait(0.5)
            self.wake.clear()
            try:
                with self.context() as ctx:
                    trips.send_due_reminders(ctx)
                mail.deliver(self)
            except Exception:
                log.exception("background work failed; will try again")


def _ensure_organiser(ctx, address):
    has_organiser = one(ctx.db, "SELECT 1 FROM members WHERE organiser AND active")
    if not address:
        if not has_organiser:
            raise StartupError("setting ORGANISER_EMAIL is needed to start a new club")
        return
    try:
        address = validate.email(address)
    except Refused:
        raise StartupError("setting ORGANISER_EMAIL must be one email address")
    key = validate.email_key(address)
    known = one(ctx.db, "SELECT id FROM members WHERE email_key = ?", key)
    if not known:
        member_id = ctx.db.execute(
            "INSERT INTO members (name, email, email_key, organiser) VALUES ('Organiser', ?, ?, 1)",
            (address, key)).lastrowid
    else:
        member_id = known["id"]
        if not has_organiser:  # an imported club must not be left without one
            ctx.db.execute("UPDATE members SET organiser = 1, active = 1 WHERE id = ?", (member_id,))
    ctx.db.execute("INSERT OR IGNORE INTO meta VALUES ('first_organiser', ?)", (str(member_id),))


class Handler(BaseHTTPRequestHandler):
    timeout = 30
    app = None

    def _handle(self):
        try:
            url = urlsplit(self.path)
            request = api.Request(self.headers, self._body(), parse_qs(url.query), self.app.auth)
            # The transaction commits before the reply is written.
            with self.app.context() as ctx:
                status, reply = api.dispatch(ctx, request, self.command, url.path)
            self.app.wake.set()
        except Refused as refusal:
            status, reply = refusal.status, {"error": refusal.code, "message": refusal.message}
        except Exception:
            log.exception("error handling %s %s", self.command, urlsplit(self.path).path)
            status, reply = 500, {"error": "server_error", "message": "Something went wrong. Please try again."}
        data = json.dumps(reply).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _body(self):
        try:
            length = int(self.headers.get("Content-Length") or 0)
            if not 0 <= length <= MAX_BODY:
                raise ValueError
            body = json.loads(self.rfile.read(length) or b"{}")
            if not isinstance(body, dict):
                raise ValueError
        except (ValueError, RecursionError):
            raise invalid("The request body must be a small JSON object.")
        return body

    do_GET = do_POST = do_PATCH = do_PUT = do_DELETE = _handle

    def log_message(self, format, *args):
        pass  # errors are logged; routine requests are not


class Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 256  # many people booking at once


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    try:
        port = os.environ.get("PORT", "")
        if not port.isdigit() or not 0 < int(port) < 65536:
            raise StartupError("setting PORT is needed: the port number to listen on")
        Handler.app = app = App(os.environ)
    except StartupError as error:
        sys.exit(f"Cannot start: {error}")
    server = Server(("127.0.0.1", int(port)), Handler)
    threading.Thread(target=app.work, daemon=True).start()
    log.info("listening on 127.0.0.1:%s", port)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
