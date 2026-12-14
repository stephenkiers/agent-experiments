"""HTTP: routing, authentication, error replies, and starting and stopping the server."""
import itertools
import json
import logging
import os
import re
import signal
import socketserver
import sqlite3
import sys
import threading
from dataclasses import dataclass, replace
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Callable, Dict, Mapping, Optional, Tuple, Type
from urllib.parse import parse_qsl, urlsplit

from . import auth, handlers
from .app import App
from .errors import (ClockError, Conflict, Forbidden, Invalid, NotFound, NotLoggedIn, Refused,
                     StartupError)
from .handlers import Call, Reply
from .limits import LISTEN_BACKLOG, MAX_BODY_BYTES, MAX_REQUEST_THREADS, SOCKET_TIMEOUT_SECONDS
from .models import Role
from .settings import Environment
from .unit import Unit

log = logging.getLogger(__name__)

STATUS_OF: Dict[Type[Refused], HTTPStatus] = {
    Invalid: HTTPStatus.BAD_REQUEST, NotLoggedIn: HTTPStatus.UNAUTHORIZED,
    Forbidden: HTTPStatus.FORBIDDEN, NotFound: HTTPStatus.NOT_FOUND,
    Conflict: HTTPStatus.CONFLICT}


class HttpRefusal(Exception):
    """A request rejected before it reaches the club's rules."""

    def __init__(self, status: HTTPStatus, message: str) -> None:
        super().__init__(message)
        self.status = status


@dataclass(frozen=True)
class Route:
    method: str
    pattern: str
    role: Role
    handler: Callable[[Unit, Call], Reply]


ID = r"([0-9]{1,15})"
ROUTES = (
    Route("POST", r"/login/request", Role.ANYONE, handlers.request_link),
    Route("POST", r"/login", Role.ANYONE, handlers.log_in),
    Route("POST", r"/logout", Role.MEMBER, handlers.log_out),
    Route("GET", r"/members", Role.ORGANISER, handlers.list_members),
    Route("POST", r"/members", Role.ORGANISER, handlers.add_member),
    Route("PATCH", rf"/members/{ID}", Role.ORGANISER, handlers.change_member),
    Route("DELETE", rf"/members/{ID}", Role.ORGANISER, handlers.remove_member),
    Route("GET", r"/trips", Role.MEMBER, handlers.list_trips),
    Route("POST", r"/trips", Role.ORGANISER, handlers.create_trip),
    Route("GET", rf"/trips/{ID}", Role.MEMBER, handlers.show_trip),
    Route("PATCH", rf"/trips/{ID}", Role.ORGANISER, handlers.change_trip),
    Route("POST", rf"/trips/{ID}/cancel", Role.ORGANISER, handlers.cancel_trip),
    Route("POST", rf"/trips/{ID}/signup", Role.MEMBER, handlers.sign_up),
    Route("POST", rf"/trips/{ID}/accept", Role.MEMBER, handlers.accept_place),
    Route("POST", rf"/trips/{ID}/dropout", Role.MEMBER, handlers.drop_out),
    Route("GET", r"/log", Role.ORGANISER, handlers.read_log),
    Route("GET", r"/mail/failures", Role.ORGANISER, handlers.mail_failures),
    Route("GET", r"/status", Role.ORGANISER, handlers.status),
)


def match_route(method: str, path: str) -> Tuple[Route, Tuple[int, ...]]:
    """Raises HttpRefusal (404 or 405)."""
    path_found = False
    for route in ROUTES:
        match = re.fullmatch(route.pattern, path)
        if match and route.method == method:
            return route, tuple(int(group) for group in match.groups())
        path_found = path_found or match is not None
    if path_found:
        raise HttpRefusal(HTTPStatus.METHOD_NOT_ALLOWED, "Method not allowed.")
    raise HttpRefusal(HTTPStatus.NOT_FOUND, "Not found.")


def parse_body(raw: bytes) -> Mapping[str, object]:
    """Raises Invalid."""
    try:
        value = json.loads(raw) if raw.strip() else {}
    except (ValueError, RecursionError):
        raise Invalid("The request body is not valid JSON.") from None
    if not isinstance(value, dict):
        raise Invalid("The request body must be a JSON object.")
    return value


def _run_route(app: App, route: Route, call: Call, authorization: str) -> Reply:
    """Authenticate and run the handler in one transaction. Raises Refused."""
    with app.transaction() as unit:
        if route.role is not Role.ANYONE:
            if not call.session or authorization.split()[0].lower() != "bearer":
                raise NotLoggedIn("Please log in.")
            member = auth.member_for_session(unit, call.session)
            if route.role is Role.ORGANISER and not member.organiser:
                raise Forbidden("Only organisers can do that.")
            unit = replace(unit, actor=member)
        return route.handler(unit, call)


def handle(app: App, method: str, target: str, authorization: str, raw: bytes,
           label: str) -> Reply:
    """Answer one request. Raises Refused, HttpRefusal, ClockError or sqlite3.Error."""
    try:
        url = urlsplit(target)
    except ValueError:
        raise HttpRefusal(HTTPStatus.NOT_FOUND, "Not found.") from None
    if method == "GET" and url.path == "/health":
        stopped = app.stopped_workers()
        status = HTTPStatus.SERVICE_UNAVAILABLE if stopped else HTTPStatus.OK
        return status, {"ok": not stopped, "degraded": app.degraded()}
    route, ids = match_route(method, url.path)
    words = authorization.split()
    call = Call(ids, parse_body(raw) if method != "GET" else {}, dict(parse_qsl(url.query)),
                words[1] if len(words) == 2 else "", app.status_report)
    reply = _run_route(app, route, call, authorization)
    if method != "GET":
        app.after_change(label)
    return reply


def make_handler(app: App) -> Type[BaseHTTPRequestHandler]:
    request_ids = itertools.count(1)

    class Handler(BaseHTTPRequestHandler):
        timeout = SOCKET_TIMEOUT_SECONDS

        def _read_body(self) -> bytes:
            try:
                length = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                raise Invalid("Bad Content-Length.") from None
            if not 0 <= length <= MAX_BODY_BYTES:
                raise HttpRefusal(HTTPStatus.REQUEST_ENTITY_TOO_LARGE,
                                  "The request is too large.")
            return self.rfile.read(length)

        def _answer(self, label: str) -> Reply:
            try:
                raw = self._read_body()  # read before taking the database lock
                return handle(app, self.command, self.path,
                              self.headers.get("Authorization", ""), raw, label)
            except Refused as refusal:
                status = STATUS_OF.get(type(refusal), HTTPStatus.BAD_REQUEST)
                return status, {"error": str(refusal)}
            except HttpRefusal as refusal:
                return refusal.status, {"error": str(refusal)}
            except (ClockError, sqlite3.Error) as error:
                log.error("%s: %s: %s", label, type(error).__name__, error)
                app.health.failed("requests", error)
                return HTTPStatus.SERVICE_UNAVAILABLE, {"error": "Please try again shortly."}
            except Exception as error:
                # The one catch-all: the caller is owed a reply. It is logged in full.
                log.exception("%s: unexpected error", label)
                app.health.failed("requests", error)
                return HTTPStatus.INTERNAL_SERVER_ERROR, {"error": "Something went wrong."}

        def _serve(self) -> None:
            label = f"request={next(request_ids)} {self.command} {self.path.partition('?')[0]!r}"
            status, reply = self._answer(label)
            data = json.dumps(reply).encode()
            try:
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(data)
            except OSError as error:
                log.warning("%s: the caller went away: %s", label, error)

        do_GET = do_POST = do_PATCH = do_PUT = do_DELETE = _serve

        def log_request(self, code: object = "-", size: object = "-") -> None:
            """Successful requests are not logged."""

        def log_message(self, format: str, *args: Any) -> None:
            log.warning("client=%s %s", self.client_address[0], format % args)

    return Handler


class Server(ThreadingHTTPServer):
    """Serves at most MAX_REQUEST_THREADS requests at once; more wait to be accepted."""

    request_queue_size = LISTEN_BACKLOG  # many members may click an emailed link at once
    daemon_threads = False               # server_close() waits for requests in progress

    def __init__(self, address: Tuple[str, int],
                 handler: Type[socketserver.BaseRequestHandler]) -> None:
        self._slots = threading.BoundedSemaphore(MAX_REQUEST_THREADS)
        super().__init__(address, handler)

    def process_request(self, request: Any, client_address: Any) -> None:
        self._slots.acquire()
        try:
            super().process_request(request, client_address)
        except BaseException:
            self._slots.release()
            raise

    def process_request_thread(self, request: Any, client_address: Any) -> None:
        try:
            super().process_request_thread(request, client_address)
        finally:
            self._slots.release()


def _log_thread_death(args: "threading.ExceptHookArgs") -> None:
    name = args.thread.name if args.thread else "unknown"
    log.critical("job=%s stopped by an unexpected error", name,
                 exc_info=(args.exc_type, args.exc_value or args.exc_type(), args.exc_traceback))


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    threading.excepthook = _log_thread_death
    app: Optional[App] = None
    try:
        environment = Environment.parse(os.environ)
        app = App(environment)
        server = Server(("127.0.0.1", environment.port), make_handler(app))
    except (StartupError, ClockError, sqlite3.Error, OSError) as error:
        if app:
            app.stop()
        sys.exit(f"Cannot start: {error}")

    def stop(signum: int, frame: object) -> None:
        # shutdown() waits for serve_forever, which this handler has interrupted.
        threading.Thread(target=server.shutdown).start()

    for signal_number in (signal.SIGTERM, signal.SIGINT):
        signal.signal(signal_number, stop)
    app.start_background()
    log.info("listening on http://127.0.0.1:%d", server.server_port)
    try:
        server.serve_forever()
    finally:
        server.server_close()
        app.stop()
