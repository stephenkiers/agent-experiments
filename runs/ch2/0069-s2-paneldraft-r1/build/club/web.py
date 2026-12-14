"""JSON over HTTP."""
import json
import logging
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from types import SimpleNamespace
from urllib.parse import parse_qsl, urlsplit

from . import api, auth, reminders
from .errors import Refused

log = logging.getLogger("club")
MAX_BODY = 64 * 1024


class Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 64

    def __init__(self, address, store, mailer):
        self.store = store
        self.mailer = mailer
        super().__init__(address, Handler)


class Handler(BaseHTTPRequestHandler):
    timeout = 30

    def do_GET(self):
        self._handle()

    do_POST = do_PATCH = do_DELETE = do_PUT = do_GET

    def log_message(self, format, *args):
        pass  # errors are logged where they happen

    def send_error(self, code, message=None, explain=None):
        self._reply(code, {"error": message or "Bad request."})

    def _reply(self, status, body):
        data = json.dumps(body).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Connection", "close")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def _body(self):
        length = self.headers.get("Content-Length", "0").strip()
        if not (length.isascii() and length.isdigit() and len(length) < 10):
            raise Refused(400, "Bad Content-Length.")
        if int(length) > MAX_BODY:
            raise Refused(413, "The request is too large.")
        raw = self.rfile.read(int(length))
        if not raw.strip():
            return {}
        try:
            body = json.loads(raw)
        except (ValueError, RecursionError):
            raise Refused(400, "The request body is not valid JSON.") from None
        if not isinstance(body, dict):
            raise Refused(400, "The request body must be a JSON object.")
        return body

    def _find_route(self, path):
        path_exists = False
        for method, regex, who, handler in api.ROUTES:
            match = regex.fullmatch(path)
            if match:
                path_exists = True
                if method == self.command:
                    return who, handler, [int(group) for group in match.groups()]
        if path_exists:
            raise Refused(405, "That method is not allowed here.")
        raise Refused(404, "There is nothing at that address.")

    def _handle(self):
        try:
            status, reply = self._dispatch()
        except Refused as refusal:
            status, reply = refusal.status, {"error": refusal.message}
        except (ConnectionError, TimeoutError):
            return
        except Exception:
            log.exception("error handling %s %s", self.command, urlsplit(self.path).path)
            status, reply = 500, {"error": "Something went wrong. Please try again."}
        self._reply(status, reply)

    def _dispatch(self):
        url = urlsplit(self.path)
        body = self._body()     # read it even if we are going to refuse
        who, handler, ids = self._find_route(url.path)
        scheme, _, token = self.headers.get("Authorization", "").partition(" ")
        session = token.strip() if scheme.lower() == "bearer" else ""
        request = SimpleNamespace(
            body=body, query=dict(parse_qsl(url.query)), ids=ids, session=session, member=None)
        with self.server.store.begin() as ctx:
            if who != api.ANYONE:
                request.member = auth.member_of_session(ctx, session)
                if who == api.ORGANISER and not request.member["organiser"]:
                    raise Refused(403, "Only organisers can do that.")
            result = handler(ctx, request)
            if self.command != "GET":
                reminders.queue_due(ctx)    # a new place may be owed one at once
        if self.command != "GET":
            try:
                self.server.mailer.after_change()
            except Exception:
                # The change is saved; the background thread will retry the mail.
                log.exception("mail delivery failed")
        return result
