"""JSON over HTTP."""
import http.server
import json

from . import errors
from .errors import Refused

MAX_BODY = 1_000_000


def make_handler(app):
    class Handler(http.server.BaseHTTPRequestHandler):
        timeout = 30

        def _serve(self):
            try:
                status, reply = app.handle(self.command, self.path, self._session(), self._body())
            except Refused as e:
                status, reply = e.status, {"message": e.message}
            except Exception as e:
                errors.record(app.data_dir, f"{self.command} request failed", e)
                status, reply = 500, {"message": "Sorry, something went wrong on our side."}
            content = json.dumps(reply).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            self.wfile.write(content)

        do_GET = do_POST = do_PATCH = do_PUT = do_DELETE = _serve

        def _session(self):
            scheme, _, token = self.headers.get("Authorization", "").partition(" ")
            return token.strip() if scheme.lower() == "bearer" else None

        def _body(self):
            try:
                length = int(self.headers.get("Content-Length") or 0)
                if not 0 <= length <= MAX_BODY:
                    raise ValueError
                raw = self.rfile.read(length)
                body = json.loads(raw) if raw.strip() else {}
                if not isinstance(body, dict):
                    raise ValueError
            except (ValueError, RecursionError):
                raise Refused(400, "The request could not be read.")
            return body

        def log_message(self, *args):
            pass   # addresses can carry personal details

    return Handler
