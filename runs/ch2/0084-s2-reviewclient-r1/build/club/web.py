"""HTTP transport: reading requests, running routes, writing replies, starting up."""

from __future__ import annotations

import contextlib
import json
import logging
import os
import secrets
import signal
import socket
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from types import FrameType
from urllib.parse import parse_qs, urlsplit

from . import auth, bookings, limits, mail, members, routes, validate
from .app import App, Unit
from .errors import ClockError, ConfigError, Refused, StartupError
from .worker import Worker


class Server(ThreadingHTTPServer):
    """Answers at most MAX_REQUEST_THREADS requests at once; the rest wait their turn."""

    daemon_threads = False      # closing the server waits for requests in progress
    request_queue_size = limits.CONNECTION_BACKLOG

    def __init__(self, port: int, app: App, worker: Worker) -> None:
        self.app = app
        self.worker = worker
        self._slots = threading.BoundedSemaphore(limits.MAX_REQUEST_THREADS)
        super().__init__(("127.0.0.1", port), RequestHandler)

    def process_request(self, request: socket.socket | tuple[bytes, socket.socket],
                        client_address: object) -> None:
        """Wait for a free slot, then handle on a new thread.

        Raises RuntimeError if a thread cannot be started.
        """
        self._slots.acquire()
        started = False
        try:
            super().process_request(request, client_address)
            started = True
        finally:
            if not started:
                self._slots.release()

    def process_request_thread(self, request: socket.socket | tuple[bytes, socket.socket],
                               client_address: object) -> None:
        """Handle one connection and free its slot."""
        try:
            super().process_request_thread(request, client_address)
        finally:
            self._slots.release()


class RequestHandler(BaseHTTPRequestHandler):
    server: Server
    timeout = limits.SOCKET_TIMEOUT_SECONDS
    request_id = "-"

    def do_GET(self) -> None:
        """Handle any method: always sends a JSON reply. Raises OSError if the caller has gone."""
        self.request_id = secrets.token_hex(limits.REQUEST_ID_BYTES)
        try:
            status, reply = self._dispatch()
        except Refused as refusal:
            status, reply = refusal.status, {"error": str(refusal)}
            logging.info("request=%s refused %s %r: %d %s", self.request_id, self.command,
                         urlsplit(self.path).path, status, refusal)
        except (ConfigError, ClockError) as error:
            status, reply = 503, {"error": "The server is not set up correctly just now."}
            logging.error("request=%s not done: %s", self.request_id, error)
        except Exception:
            # The last stop for a request: the caller must still get an answer.
            logging.exception("request=%s error handling %s %r", self.request_id,
                              self.command, urlsplit(self.path).path)
            status, reply = 500, {"error": "Something went wrong on the server."}
        if status >= 400:
            reply["request_id"] = self.request_id
        self._send(status, reply)

    do_POST = do_PATCH = do_DELETE = do_GET

    def _send(self, status: int, reply: dict[str, object]) -> None:
        data = json.dumps(reply).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Request-ID", self.request_id)
        self.end_headers()
        self.wfile.write(data)

    def _read_body(self) -> dict[str, object]:
        given = self.headers.get("Content-Length") or "0"
        if not validate.DIGITS.fullmatch(given):
            raise validate.bad("Content-Length is not a number.")
        too_long = len(given) > len(str(limits.MAX_BODY_BYTES))
        if too_long or int(given) > limits.MAX_BODY_BYTES:
            raise Refused("The request body is too large.", 413)
        raw = self.rfile.read(int(given))
        if not raw.strip():
            return {}
        try:
            body = json.loads(raw)
        except (ValueError, RecursionError):
            raise validate.bad("The request body is not valid JSON.") from None
        if not isinstance(body, dict):
            raise validate.bad("The request body must be a JSON object.")
        return body

    def _dispatch(self) -> routes.Reply:
        url = urlsplit(self.path)
        path = url.path.rstrip("/") or "/"
        # Read first: closing with a body unread can lose the reply.
        body = self._read_body()
        if (self.command, path) == ("GET", "/health"):
            return self._health()
        route, ids = routes.match(self.command, path)
        query = {name: values[0] for name, values in
                 parse_qs(url.query, keep_blank_values=True).items()}
        changes = self.command != "GET"
        with self.server.app.unit(self.request_id) as unit:
            reply = route.handler(self._authorise(unit, route.access, body, query), *ids)
            if changes:
                # So that, say, a late sign-up gets its reminder at once.
                bookings.do_timed_work(unit)
        if changes and not self.server.worker.flush():
            logging.warning("request=%s replied before its mail had gone", self.request_id)
        return reply

    def _authorise(self, unit: Unit, access: routes.Access, body: dict[str, object],
                   query: dict[str, str]) -> routes.Request:
        """Raises Refused: 401 if a login is needed, 403 if an organiser is."""
        scheme, _, session = self.headers.get("Authorization", "").partition(" ")
        session = session.strip() if scheme.lower() == "bearer" else ""
        member = None
        if access is not routes.Access.ANYONE:
            member = auth.member_for(unit, session)
            if access is routes.Access.ORGANISER and not member.organiser:
                raise Refused("Only an organiser can do that.", 403)
        return routes.Request(unit, body, query, session, member)

    def _health(self) -> routes.Reply:
        if self.server.worker.healthy:
            return 200, {"ok": True}
        return 503, {"ok": False, "error": "Timed work or mail is failing; see the server log."}

    def log_message(self, format: str, *args: object) -> None:
        """Log with the request id, without query strings."""
        # The query string is left out; the rest of the request line is enough.
        line = format % args
        if "?" in line:
            line = line.split("?")[0] + " ..."
        logging.info("request=%s %s %s", self.request_id, self.address_string(), line)


def _stop_on_signal(signum: int, frame: FrameType | None) -> None:
    raise SystemExit(0)  # unwinds serve_forever, so everything is closed on the way out


def run() -> None:
    """Start from the environment and serve until stopped. Raises StartupError."""
    missing = [n for n in ("PORT", "DATA_DIR", "ORGANISER_EMAIL") if not os.environ.get(n)]
    if missing:
        raise StartupError("Please set " + ", ".join(missing))
    port = validate.port(os.environ["PORT"])
    data_dir = validate.data_dir(os.environ["DATA_DIR"])
    organiser = validate.organiser_email(os.environ["ORGANISER_EMAIL"])
    sender_name = validate.sender_name(os.environ.get("MAIL_SENDER", ""))

    signal.signal(signal.SIGTERM, _stop_on_signal)
    with contextlib.closing(App(data_dir, organiser)) as app:
        worker = Worker(app, mail.make_sender(sender_name, data_dir))
        try:
            with app.unit("startup") as unit:
                members.ensure_first_organiser(unit, organiser)
        except ClockError as error:
            raise StartupError(str(error)) from None
        try:
            server = Server(port, app, worker)
        except OSError as error:
            raise StartupError(f"cannot listen on port {port}: {error.strerror}") from None
        with server:
            worker.start()
            logging.info("listening on 127.0.0.1:%d", port)
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                pass
            finally:
                worker.stop()


def main() -> None:
    """Run the server; a StartupError becomes one line on stderr and exit status 1."""
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    try:
        run()
    except StartupError as error:
        print(error, file=sys.stderr)
        sys.exit(1)
