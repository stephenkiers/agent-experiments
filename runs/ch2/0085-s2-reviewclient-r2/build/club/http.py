"""Checking the environment, and the HTTP server."""

from __future__ import annotations

import json
import os
import signal
import sqlite3
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from socketserver import BaseRequestHandler
from typing import Any, Mapping, NoReturn, Optional, Tuple, Type

from .app import App, Reply
from .errors import ClubError, StartupError
from .fields import normalise_email
from .logs import log, log_unexpected, request_id, request_scope, setup_logging
from .models import Json

MAX_BODY_BYTES = 64 * 1024
MAX_WORKERS = 32
SOCKET_TIMEOUT_SECONDS = 30
MAX_PORT = 65535
MAX_PATH_LENGTH = 1024
HOST = "127.0.0.1"


def make_handler(app: App) -> Type[BaseHTTPRequestHandler]:
    """The request handler class serving `app`."""
    class RequestHandler(BaseHTTPRequestHandler):
        timeout = SOCKET_TIMEOUT_SECONDS

        def _serve(self) -> None:
            with request_scope():
                reply: Reply = (500, {"error": "Something went wrong. Please try again.",
                                      "request_id": request_id()})
                with log_unexpected(f"handling {self.command} {self.path.split('?')[0]}"):
                    reply = self._answer()
                try:
                    self._write(*reply)
                except OSError as error:
                    log.warning("could not send the reply: %s", error)

        def _answer(self) -> Reply:
            def refuse(status: int, message: str) -> Reply:
                return status, {"error": message, "request_id": request_id()}

            try:
                length = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                return refuse(400, "Bad Content-Length.")
            if not 0 <= length <= MAX_BODY_BYTES:
                return refuse(413, "The request is too large.")
            try:
                body = json.loads(self.rfile.read(length) or b"{}")
            except (ValueError, RecursionError):
                body = None
            if not isinstance(body, dict):
                return refuse(400, "The request body must be a JSON object.")
            return app.handle(self.command, self.path, body, self.headers.get("Authorization"))

        def _write(self, status: int, reply: Json) -> None:
            data = json.dumps(reply).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(data)

        def send_error(self, code: int, message: Optional[str] = None,
                       explain: Optional[str] = None) -> None:
            """Errors raised by the standard library are JSON too."""
            self.close_connection = True
            with request_scope():
                self._write(code, {"error": message or "The request was not understood.",
                                   "request_id": request_id()})

        def log_message(self, format: str, *args: Any) -> None:
            """Silence the standard request lines."""
            pass  # Request lines are noise; errors are logged separately.

        do_GET = do_POST = do_PATCH = do_DELETE = _serve

    return RequestHandler


class Server(ThreadingHTTPServer):
    """Answers at most MAX_WORKERS requests at once; others wait to be accepted."""

    daemon_threads = False  # so server_close() waits for requests in progress

    def __init__(self, address: Tuple[str, int], handler: Type[BaseRequestHandler]) -> None:
        """Raises OSError if the port cannot be used."""
        self._slots = threading.BoundedSemaphore(MAX_WORKERS)
        super().__init__(address, handler)

    def process_request(self, request: Any, client_address: Any) -> None:
        """Wait for a free worker, then handle the connection. Raises RuntimeError if no thread
        can start.
        """
        self._slots.acquire()
        try:
            super().process_request(request, client_address)
        except BaseException:
            self._slots.release()
            raise

    def process_request_thread(self, request: Any, client_address: Any) -> None:
        """Handle one connection, then free its worker."""
        try:
            super().process_request_thread(request, client_address)
        finally:
            self._slots.release()


def read_environment(environ: Mapping[str, str]) -> Tuple[int, str, str, str]:
    """PORT, DATA_DIR, ORGANISER_EMAIL and MAIL_SENDER, checked. Raises StartupError."""
    port = environ.get("PORT", "")
    if not (port.isascii() and port.isdigit() and len(port) <= len(str(MAX_PORT))
            and 1 <= int(port) <= MAX_PORT):
        raise StartupError(f"PORT must be a number from 1 to {MAX_PORT}, not {port!r}")
    data_dir = environ.get("DATA_DIR", "")
    if not data_dir.strip() or len(data_dir) > MAX_PATH_LENGTH:
        raise StartupError("DATA_DIR must be set to a folder for the club's data")
    organiser = environ.get("ORGANISER_EMAIL", "")
    if organiser.strip():
        try:
            organiser = normalise_email(organiser)
        except ValueError:
            raise StartupError(f"ORGANISER_EMAIL is not an email address: {organiser!r}") from None
    else:
        organiser = ""
    return int(port), data_dir, organiser, environ.get("MAIL_SENDER", "").strip()


def _cannot_start(error: Exception) -> NoReturn:
    """Exit with one plain line."""
    sys.exit("Cannot start: " + " ".join(str(error).split()))


def main() -> None:
    """Start the service from the environment; exits with one line if it cannot."""
    try:
        port, data_dir, organiser, sender = read_environment(os.environ)
        os.makedirs(data_dir, exist_ok=True)
        setup_logging(data_dir)
        app = App(data_dir, organiser, sender)
    except (ClubError, OSError, sqlite3.Error) as error:
        _cannot_start(error)
    try:
        try:
            server = Server((HOST, port), make_handler(app))
        except OSError as error:
            _cannot_start(OSError(f"cannot listen on port {port}: {error}"))
        signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
        try:
            app.start_timer()
            print(f"Listening on http://{HOST}:{port}", flush=True)
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            server.server_close()
    finally:
        app.close()
