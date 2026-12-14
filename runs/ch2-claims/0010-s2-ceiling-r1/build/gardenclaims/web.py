"""HTTP and JSON. No rules about claims live here."""
import json
import logging
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qsl, unquote, urlsplit

from . import auth, timed
from .errors import Refusal
from .routes import PUBLIC, ROUTES, Request, authorise

log = logging.getLogger(__name__)

MAX_BODY = 64 * 1024


class Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 128

    def __init__(self, port, app):
        self.app = app
        super().__init__(("127.0.0.1", port), Handler)


class Handler(BaseHTTPRequestHandler):
    timeout = 30

    def do_GET(self):
        self._handle()

    do_POST = do_PUT = do_DELETE = do_PATCH = do_GET

    def _handle(self):
        try:
            status, payload = self._dispatch()
        except Refusal as refusal:
            status, payload = refusal.status, refusal.body
        except Exception:
            log.exception("Error handling %s", self.path.split("?")[0])
            status, payload = 500, {"reason": "Something went wrong. Please try again."}
        self._reply(status, payload)

    def _dispatch(self):
        app = self.server.app
        url = urlsplit(self.path)
        path = unquote(url.path)
        body = self._read_body()
        for method, pattern, access, handler in ROUTES:
            match = pattern.fullmatch(path)
            if method == self.command and match:
                break
        else:
            raise Refusal(404, "There is nothing at that address.")

        with app.store.lock:
            request = Request(app, app.clock.now(), body, dict(parse_qsl(url.query)),
                              path_id=match.group(1) if match.groups() else None)
            # Anything already due happens first, so it cannot include this request's changes.
            timed.run_due(app.store, request.now)
            if access is not PUBLIC:
                scheme, _, session = self.headers.get("Authorization", "").partition(" ")
                request.session = session.strip() if scheme.lower() == "bearer" else ""
                request.member = auth.member_for(app.store.state, request.now, request.session)
                authorise(access, request.member)
            result = handler(request)
        if method != "GET":
            app.mailer.flush()  # outside the lock: the mailer needs it
        return result

    def _read_body(self):
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = -1
        if not 0 <= length <= MAX_BODY:
            raise Refusal(413, "That request is too large or badly formed.")
        raw = self.rfile.read(length)
        if not raw.strip():
            return {}
        try:
            body = json.loads(raw.decode("utf-8"))
            # Refuses unpaired surrogates, which could not be saved later.
            json.dumps(body, ensure_ascii=False).encode("utf-8")
        except (ValueError, RecursionError):
            raise Refusal(400, "The request was not valid JSON.") from None
        if not isinstance(body, dict):
            raise Refusal(400, "The request must be a JSON object.")
        return body

    def _reply(self, status, payload):
        if isinstance(payload, str):
            content_type, data = "text/csv; charset=utf-8", payload.encode("utf-8")
        else:
            content_type = "application/json; charset=utf-8"
            data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def send_error(self, code, message=None, explain=None):
        """Errors raised by the standard library are JSON refusals too."""
        self.close_connection = True
        self._reply(code, {"reason": "That request could not be understood."})

    def log_message(self, format, *args):
        pass  # request lines can carry private details
