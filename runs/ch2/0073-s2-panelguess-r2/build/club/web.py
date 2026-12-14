"""HTTP and JSON. Each request is one transaction: it all happens or none of it does."""
import json
import logging
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qsl, urlsplit

from . import accounts
from .errors import Refused
from .routes import ANYONE, ORGANISER, ROUTES, Request

log = logging.getLogger("club.web")

MAX_BODY = 64 * 1024


def handle(app, method, target, authorization, body):
    """(status, reply) for one request."""
    url = urlsplit(target)
    path = url.path.rstrip("/") or "/"
    path_exists = False
    for route_method, pattern, who, handler in ROUTES:
        match = pattern.fullmatch(path)
        if not match:
            continue
        path_exists = True
        if route_method != method:
            continue
        with app.transaction() as ctx:
            user = session = None
            if who != ANYONE:
                scheme, _, session = (authorization or "").partition(" ")
                if scheme.lower() != "bearer":
                    raise Refused("Please log in.", 401)
                session = session.strip()
                user = accounts.member_for_session(ctx, session)
                if who == ORGANISER and not user["organiser"]:
                    raise Refused("Only organisers can do this.", 403)
            ids = [int(part) for part in match.groups()]
            return handler(Request(ctx, user, session, _parse(body), dict(parse_qsl(url.query)), ids))
    if path_exists:
        raise Refused("That can't be done here.", 405)
    raise Refused("There is nothing at that address.", 404)


def _parse(body):
    if not body.strip():
        return {}
    try:
        value = json.loads(body.decode("utf-8"))
    except (ValueError, RecursionError):
        raise Refused("The request is not valid JSON.", 400) from None
    if not isinstance(value, dict):
        raise Refused("The request must be a JSON object.", 400)
    return value


class Handler(BaseHTTPRequestHandler):
    server_version = "WalkingClub"
    timeout = 30  # a stalled client can't hold a thread for ever

    def _serve(self):
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = -1
        if not 0 <= length <= MAX_BODY:
            return self._reply(413 if length > MAX_BODY else 400, {"error": "Bad request size."})
        body = self.rfile.read(length)
        app = self.server.app
        try:
            status, reply = handle(app, self.command, self.path,
                                   self.headers.get("Authorization"), body)
        except Refused as refusal:
            status, reply = refusal.status, {"error": refusal.message}
        except Exception:
            log.exception("error handling %s %s", self.command, urlsplit(self.path).path)
            status, reply = 500, {"error": "Something went wrong. It has been logged."}
        else:
            if self.command != "GET" and app.mailer.inline:
                try:
                    app.mailer.flush()
                except Exception:
                    log.exception("mail delivery failed")  # the change still stands
        self._reply(status, reply)

    do_GET = do_POST = do_PATCH = do_DELETE = do_PUT = _serve

    def _reply(self, status, reply):
        data = json.dumps(reply).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def send_error(self, code, message=None, explain=None):
        self._reply(code, {"error": message or "Request refused."})

    def log_message(self, format, *args):
        pass  # request lines aren't kept; errors go to the log file


class Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 128

    def __init__(self, app, port):
        super().__init__(("127.0.0.1", port), Handler)
        self.app = app
