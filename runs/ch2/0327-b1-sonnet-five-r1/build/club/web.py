"""JSON over HTTP: routing, access checks, request bodies and replies.

A handler is `handler(request)` and returns a dict (status 200) or a
(status, dict) pair. To refuse, raise errors.ApiError.
"""

import json
import logging
import re
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from . import auth
from .errors import ApiError

log = logging.getLogger(__name__)

MAX_BODY_BYTES = 1_000_000

PUBLIC, MEMBER, ORGANISER = "public", "member", "organiser"


@dataclass
class Request:
    app: object
    params: dict              # from the path, e.g. {"id": 3}
    query: dict               # ?past=true -> {"past": "true"}
    body: dict                # {} when no body was sent
    headers: object
    member: object = None     # members.Member, unless the route is public


@dataclass
class Router:
    routes: list = field(default_factory=list)

    def add(self, method, path, handler, access=MEMBER):
        """`path` may contain {name} segments, which match positive whole numbers."""
        pattern = re.sub(r"\{(\w+)\}", r"(?P<\1>[0-9]{1,18})", path)
        self.routes.append((method, re.compile(pattern), handler, access))

    def find(self, method, path):
        for route_method, pattern, handler, access in self.routes:
            match = pattern.fullmatch(path)
            if match and route_method == method:
                params = {k: int(v) for k, v in match.groupdict().items()}
                return handler, access, params
        raise ApiError("not_found", "There is nothing at that address.")


def parse_body(raw):
    if not raw.strip():
        return {}
    try:
        body = json.loads(raw.decode("utf-8"))
        # Rejects lone surrogates, which cannot be stored.
        json.dumps(body, ensure_ascii=False).encode("utf-8")
    except (ValueError, RecursionError):
        raise ApiError("invalid_input", "The request body is not valid JSON.") from None
    if not isinstance(body, dict):
        raise ApiError("invalid_input", "The request body must be a JSON object.")
    return body


def dispatch(app, method, target, headers, raw_body):
    """Answer one request, returning (status, reply dict)."""
    url = urlsplit(target)
    handler, access, params = app.router.find(method, url.path)
    member = None
    if access != PUBLIC:
        with app.db.read() as conn:
            member = auth.identify(conn, app.env.auth, headers, app.clock.now())
        if access == ORGANISER and not member.organiser:
            raise ApiError("not_allowed", "Only an organiser can do that.")
    query = {k: v[-1] for k, v in parse_qs(url.query).items()}
    result = handler(Request(app, params, query, parse_body(raw_body), headers, member))
    status, reply = result if isinstance(result, tuple) else (200, result)
    # Get outbox files written before the caller hears back. A plug-in sender
    # may be slow, so that is left to the background thread.
    if method != "GET" and app.mailer.is_local:
        try:
            app.mailer.deliver_due()
        except Exception:  # the change is saved; the background thread retries
            log.exception("could not deliver mail")
    return status, reply


class Handler(BaseHTTPRequestHandler):
    server_version = "club"
    sys_version = ""
    timeout = 30  # seconds a silent connection is kept

    def _serve(self):
        try:
            status, reply = dispatch(self.server.app, self.command, self.path,
                                     self.headers, self._read_body())
        except ApiError as error:
            status, reply = error.status, {"error": error.code, "message": error.message}
        except Exception:
            log.exception("error handling %s %s", self.command,
                          urlsplit(self.path).path)
            status, reply = 500, {"error": "server_error",
                                  "message": "Something went wrong. Please try again."}
        self._reply(status, reply)

    do_GET = do_POST = do_PATCH = do_PUT = do_DELETE = _serve

    def _read_body(self):
        length = self.headers.get("Content-Length", "0").strip()
        if self.headers.get("Transfer-Encoding") or not (
                length.isascii() and length.isdigit()):
            raise ApiError("invalid_input", "Send the body with a Content-Length.")
        if len(length) > 9 or int(length) > MAX_BODY_BYTES:
            raise ApiError("invalid_input", "The request body is too large.")
        return self.rfile.read(int(length))

    def _reply(self, status, reply):
        data = json.dumps(reply, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def send_error(self, code, message=None, explain=None):
        """The library's own refusals (bad request line, odd method) as JSON too."""
        self.close_connection = True
        self._reply(code, {"error": "invalid_input",
                           "message": message or "The request was not understood."})

    def log_message(self, format, *args):
        pass  # query strings and paths are not worth logging; errors are logged above


class Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 128  # many people booking at once must not be turned away

    def __init__(self, address, app):
        self.app = app
        super().__init__(address, Handler)
