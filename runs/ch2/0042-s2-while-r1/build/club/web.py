"""HTTP and JSON: routing, who may call what, and error replies."""
import json
import re
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from . import auth, bookings, members, trips
from .errors import Refused

MAX_BODY = 64 * 1024
ANYONE, MEMBER, ORGANISER = "anyone", "member", "organiser"


def _on_trip(action):
    def handler(ctx, conn, user, body, trip_id):
        return action(ctx, conn, user, body, trips.get(conn, trip_id))
    return handler


# (method, path, who may call, handler). A number in the path is passed to the handler.
ROUTES = [
    ("GET", r"/health", ANYONE, lambda ctx, conn, body: (200, {"ok": True})),
    ("POST", r"/login/request", ANYONE, auth.request_link),
    ("POST", r"/login", ANYONE, auth.log_in),
    ("GET", r"/members", ORGANISER, members.index),
    ("POST", r"/members", ORGANISER, members.add),
    ("PATCH", r"/members/(\d+)", ORGANISER, members.change),
    ("DELETE", r"/members/(\d+)", ORGANISER, members.remove),
    ("GET", r"/trips", MEMBER, trips.index),
    ("POST", r"/trips", ORGANISER, trips.create),
    ("GET", r"/trips/(\d+)", MEMBER, trips.view),
    ("PATCH", r"/trips/(\d+)", ORGANISER, trips.change),
    ("POST", r"/trips/(\d+)/cancel", ORGANISER, trips.cancel),
    ("POST", r"/trips/(\d+)/signup", MEMBER, _on_trip(bookings.sign_up)),
    ("POST", r"/trips/(\d+)/accept", MEMBER, _on_trip(bookings.accept)),
    ("POST", r"/trips/(\d+)/dropout", MEMBER, _on_trip(bookings.drop_out)),
]


def _match(method, path):
    path_known = False
    for route_method, pattern, who, handler in ROUTES:
        found = re.fullmatch(pattern, path, re.ASCII)
        if found:
            path_known = True
            if route_method == method:
                return who, handler, [int(group) for group in found.groups()]
    if path_known:
        raise Refused("that method is not allowed here", 405)
    raise Refused("no such address", 404)


def handle(ctx, method, target, authorization, raw_body):
    """Answer one request with (status, reply)."""
    url = urlsplit(target)
    who, handler, ids = _match(method, url.path)
    try:
        body = json.loads(raw_body) if raw_body.strip() else {}
        json.dumps(body, ensure_ascii=False).encode()  # refuse unpaired surrogates
    except (ValueError, RecursionError):
        raise Refused("the body is not valid JSON") from None
    if not isinstance(body, dict):
        raise Refused("the body must be a JSON object")

    options = {}
    if handler is trips.index:
        options["past"] = parse_qs(url.query).get("past") == ["true"]

    def action(conn):
        if who == ANYONE:
            return handler(ctx, conn, body)
        user = auth.member_for(ctx, conn, authorization)
        if who == ORGANISER and not user["organiser"]:
            raise Refused("only an organiser can do that", 403)
        return handler(ctx, conn, user, body, *ids, **options)

    return ctx.run(action)


class Handler(BaseHTTPRequestHandler):
    timeout = 30  # drop clients that stall

    def _serve(self):
        try:
            status, reply = handle(self.server.ctx, self.command, self.path,
                                   self.headers.get("Authorization"), self._read_body())
        except Refused as refusal:
            status, reply = refusal.status, {"error": str(refusal)}
        except Exception:
            traceback.print_exc()
            status, reply = 500, {"error": "something went wrong on our side"}
        self._reply(status, reply)

    do_GET = do_POST = do_PATCH = do_DELETE = do_PUT = _serve

    def _read_body(self):
        length = self.headers.get("Content-Length", "0")
        if not length.isdigit():
            raise Refused("bad Content-Length")
        if int(length) > MAX_BODY:
            raise Refused("the request is too large", 413)
        return self.rfile.read(int(length))

    def _reply(self, status, reply):
        data = json.dumps(reply).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def send_error(self, code, message=None, explain=None):
        """Errors found by the standard library are JSON too."""
        self._reply(code, {"error": message or "bad request"})

    def log_message(self, format, *args):
        pass  # request lines are noise; failures are printed with a traceback


class Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 128  # many members can click the same link at once

    def __init__(self, address, ctx):
        self.ctx = ctx
        super().__init__(address, Handler)
