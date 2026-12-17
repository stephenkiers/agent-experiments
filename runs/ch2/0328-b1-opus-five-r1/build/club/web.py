"""JSON over HTTP: routing, request parsing, replies and refusals.

Feature modules add endpoints with the router:

    def register(router):
        @router.route("POST", "/trips/{id}/signup", auth=MEMBER)
        def signup(app, req):
            trip_id = req.params["id"]          # {name} parts are whole-number ids
            body = req.body                     # a dict; {} if no body was sent
            with app.store.transaction() as state:
                ...
            return {"status": "going"}          # 200; or return (201, {...})

``auth`` is None (open to anyone), ``MEMBER`` or ``ORGANISER``; the caller's
record is then in ``req.member``.  Raise ``ApiError`` to refuse.  After every
request, mail queued by it is delivered before the reply goes out.
"""

import json
import logging
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qsl, urlsplit

from .errors import INVALID_INPUT, NOT_FOUND, ApiError

log = logging.getLogger(__name__)

MAX_BODY_BYTES = 1_000_000


class Request:
    def __init__(self, method, path, query, headers, raw_body, params):
        self.method = method
        self.path = path
        self.query = query        # {name: value}, last value wins
        self.headers = headers
        self.params = params      # {name: int} from the path pattern
        self.member = None        # the caller's member record, for auth routes
        self.session_token = None  # the caller's bearer token, in link mode
        self._raw_body = raw_body
        self._body = None

    @property
    def body(self):
        """The JSON body as a dict.  Refuses anything that is not a JSON object."""
        if self._body is None:
            text = self._raw_body.strip()
            if not text:
                self._body = {}
            else:
                try:
                    parsed = json.loads(text)
                except (ValueError, UnicodeDecodeError):
                    raise ApiError(INVALID_INPUT, "The request body is not valid JSON.")
                if not isinstance(parsed, dict):
                    raise ApiError(INVALID_INPUT, "The request body must be a JSON object.")
                self._body = parsed
        return self._body


class Route:
    def __init__(self, method, pattern, handler, auth):
        self.method = method
        self.pattern = pattern
        self.handler = handler
        self.auth = auth
        regex = re.sub(r"\{(\w+)\}", r"(?P<\1>[0-9]+)", pattern)
        self._regex = re.compile(f"^{regex}$")

    def match(self, path):
        found = self._regex.match(path)
        if not found:
            return None
        return {name: int(value) for name, value in found.groupdict().items()}


class Router:
    def __init__(self):
        self.routes = []

    def route(self, method, pattern, auth=None):
        def register(handler):
            self.routes.append(Route(method, pattern, handler, auth))
            return handler
        return register

    def find(self, method, path):
        path_known = False
        for route in self.routes:
            params = route.match(path)
            if params is None:
                continue
            if route.method == method:
                return route, params
            path_known = True
        if path_known:
            raise ApiError(NOT_FOUND, f"{method} is not supported on {path}.")
        raise ApiError(NOT_FOUND, f"There is nothing at {path}.")


def dispatch(app, method, target, headers, raw_body):
    """Handle one request; return (status, reply dict).  Never raises."""
    try:
        parts = urlsplit(target)
        path = parts.path.rstrip("/") or "/"
        query = dict(parse_qsl(parts.query, keep_blank_values=True))
        route, params = app.router.find(method, path)
        req = Request(method, path, query, headers, raw_body, params)
        if route.auth:
            with app.store.read() as state:
                req.member, req.session_token = app.auth.identify(state, headers)
                req.member = dict(req.member)  # a snapshot: handlers re-read inside transactions
            app.auth.require(req.member, route.auth)
        result = route.handler(app, req)
        status, reply = result if isinstance(result, tuple) else (200, result)
    except ApiError as refusal:
        status, reply = refusal.status, refusal.body()
    except Exception:
        log.exception("Unexpected error handling %s %s", method, target)
        status, reply = 500, {"error": "internal_error",
                              "message": "Something went wrong on the server. It has been logged."}
    try:
        app.mailer.flush()
    except Exception:
        log.exception("Delivering mail after %s %s failed; the runner will retry.", method, target)
    return status, reply


class _Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "ClubTrips/1"
    app = None  # set by make_server

    def _handle(self):
        length_text = self.headers.get("Content-Length") or "0"
        try:
            length = int(length_text)
        except ValueError:
            length = -1
        if length < 0 or length > MAX_BODY_BYTES:
            self.close_connection = True
            self._reply(400, ApiError(INVALID_INPUT, "The request body is too large or "
                                                     "has a bad length.").body())
            return
        raw = self.rfile.read(length) if length else b""
        try:
            raw_text = raw.decode("utf-8")
        except UnicodeDecodeError:
            self._reply(400, ApiError(INVALID_INPUT, "The request body must be UTF-8 JSON.").body())
            return
        status, reply = dispatch(self.app, self.command, self.path, self.headers, raw_text)
        self._reply(status, reply)

    def _reply(self, status, reply):
        data = json.dumps(reply).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    do_GET = do_POST = do_PATCH = do_PUT = do_DELETE = _handle

    def log_message(self, format, *args):
        log.debug("%s %s", self.address_string(), format % args)


class _Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def make_server(app, host, port):
    handler = type("Handler", (_Handler,), {"app": app})
    return _Server((host, port), handler)
