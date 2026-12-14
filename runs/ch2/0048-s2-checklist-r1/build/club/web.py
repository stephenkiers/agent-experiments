"""HTTP, the timer for reminders, and start-up."""
import json
import os
import sys
import threading
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from . import api, bookings, config, mail, members
from .errors import Refused
from .store import Store

MAX_BODY = 64 * 1024
TICK_SECONDS = 0.5


class Handler(BaseHTTPRequestHandler):
    store: Store  # set by handler_for
    timeout = 30  # drop clients that stall

    def _handle(self):
        try:
            body = self._read_body()
            url = urlsplit(self.path)
            scheme, _, session = self.headers.get("Authorization", "").partition(" ")
            with self.store.operation() as ctx:
                status, reply = api.dispatch(
                    ctx, self.command, url.path.rstrip("/") or "/", parse_qs(url.query), body,
                    session.strip() if scheme.lower() == "bearer" else "")
        except Refused as refusal:
            status, reply = refusal.status, {"error": refusal.message}
        except Exception:
            traceback.print_exc()
            status, reply = 500, {"error": "Something went wrong on our side."}
        else:
            try:
                mail.deliver(self.store)
            except Exception:
                traceback.print_exc()  # the change is saved; the timer will retry the mail
        self._send(status, reply)

    do_GET = do_POST = do_PATCH = do_DELETE = do_PUT = _handle

    def _read_body(self) -> dict:
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = -1
        if not 0 <= length <= MAX_BODY:
            self.close_connection = True
            raise Refused(413 if length > MAX_BODY else 400, "Request body not accepted.")
        raw = self.rfile.read(length)
        if not raw.strip():
            return {}
        try:
            body = json.loads(raw)
        except (ValueError, RecursionError):
            raise Refused(400, "The body must be JSON.") from None
        if not isinstance(body, dict):
            raise Refused(400, "The body must be a JSON object.")
        return body

    def _send(self, status, reply):
        data = json.dumps(reply).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def send_error(self, code, message=None, explain=None):
        """The standard library's own refusals are JSON too."""
        self.close_connection = True
        self._send(code, {"error": message or "Request not accepted."})

    def log_message(self, format, *args):
        """No request log: it would record who did what, to no purpose."""


def tick(store):
    """Do whatever has become due."""
    with store.operation() as ctx:
        for trip in ctx.db.execute(
                "SELECT * FROM trips WHERE starts_at > ? AND NOT cancelled", (ctx.now,)).fetchall():
            bookings.send_reminders(ctx, trip)
    mail.deliver(store)


def run_timer(store, stop: threading.Event):
    while not stop.is_set():
        try:
            tick(store)
        except Exception:
            traceback.print_exc()  # keep the timer alive; try again next time
        stop.wait(TICK_SECONDS)


def open_store(data_dir: Path, organiser_email: str) -> Store:
    store = Store(data_dir, config.load(data_dir))
    with store.operation() as ctx:
        members.ensure_first_organiser(ctx, organiser_email)
    return store


def handler_for(store: Store):
    return type("ClubHandler", (Handler,), {"store": store})


def main():
    missing = [name for name in ("PORT", "DATA_DIR") if not os.environ.get(name)]
    if missing:
        sys.exit(f"Set the environment variable(s): {', '.join(missing)}")
    store = open_store(Path(os.environ["DATA_DIR"]), os.environ.get("ORGANISER_EMAIL", ""))
    server = ThreadingHTTPServer(("127.0.0.1", int(os.environ["PORT"])), handler_for(store))
    stop = threading.Event()
    threading.Thread(target=run_timer, args=(store, stop), daemon=True).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        stop.set()
        server.server_close()
