"""HTTP and JSON: finds the handler, checks who is calling, runs it."""
import http.server
import json
import logging
import urllib.parse

from . import api, auth, places
from .errors import Refused

MAX_BODY = 64 * 1024


class Server(http.server.ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 64

    def __init__(self, address, contexts, mailer, wait_for_login_mail):
        super().__init__(address, Handler)
        self.contexts = contexts
        self.mailer = mailer
        self.wait_for_login_mail = wait_for_login_mail


class Handler(http.server.BaseHTTPRequestHandler):
    timeout = 30

    def do_GET(self):
        self._serve("GET")

    def do_POST(self):
        self._serve("POST")

    def do_PATCH(self):
        self._serve("PATCH")

    def do_DELETE(self):
        self._serve("DELETE")

    def log_message(self, format, *args):
        pass  # Keeps sign-in details and member activity out of the console.

    def _serve(self, method):
        try:
            status, reply = self._handle(method)
        except Refused as refusal:
            status, reply = refusal.status, {"message": refusal.message}
        except Exception:
            logging.exception("request failed: %s %s", method, self.path.split("?")[0])
            status, reply = 500, {"message": "Sorry, something went wrong. Please try again."}
        data = json.dumps(reply).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _body(self):
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = -1
        if not 0 <= length <= MAX_BODY:
            raise Refused(400, "That request is too large or badly formed.")
        raw = self.rfile.read(length)
        if not raw.strip():
            return {}
        try:
            body = json.loads(raw.decode("utf-8"))
        except (ValueError, RecursionError):
            body = None
        if not isinstance(body, dict):
            raise Refused(400, "We couldn't read that request.")
        return body

    def _handle(self, method):
        url = urllib.parse.urlsplit(self.path)
        body = self._body()
        for route_method, regex, who, handler in api.ROUTES:
            match = regex.fullmatch(url.path)
            if match and route_method == method:
                break
        else:
            raise Refused(404, "There is nothing at that address.")

        if handler is api.health:
            return handler(None)
        # Catch up with the clock first, and keep that even if we then refuse.
        with self.server.contexts() as ctx:
            places.settle(ctx)
        with self.server.contexts() as ctx:
            user = session = None
            if who != "anyone":
                scheme, _, session = (self.headers.get("Authorization") or "").partition(" ")
                if scheme.lower() != "bearer":
                    session = ""
                session = session.strip()
                user = auth.member_for(ctx, session)
                if who == "organiser" and not user["organiser"]:
                    raise Refused(403, "Only an organiser can do that.")
            ids = [int(value) for value in match.groups()]
            query = urllib.parse.parse_qs(url.query)
            result = handler(api.Call(ctx, body, query, ids, user, session))

        if method != "GET":
            # Usually the mail has gone by the time we reply. A slow custom
            # sender mustn't reveal who is a member, so login doesn't wait for it.
            wait = handler is not api.login_request or self.server.wait_for_login_mail
            self.server.mailer.wake(wait=1 if wait else 0)
        return result
