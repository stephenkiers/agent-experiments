"""JSON over HTTP, and starting up."""
import json
import logging
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qsl, urlsplit

from . import api, timed
from .config import ConfigError
from .core import Club
from .errors import Refused, bad_request

MAX_BODY = 64 * 1024
log = logging.getLogger("club")


class Handler(BaseHTTPRequestHandler):
    timeout = 30  # a stalled client must not hold a thread for ever

    def _serve(self):
        try:
            status, body = self._answer()
        except Refused as refusal:
            status, body = refusal.status, {"error": refusal.code, "message": refusal.message}
        except Exception:
            log.exception("Request failed: %s %s", self.command, urlsplit(self.path).path)
            status, body = 500, {"error": "server_error", "message": "Something went wrong."}
        self._reply(status, body)

    do_GET = do_POST = do_PATCH = do_PUT = do_DELETE = _serve

    def _answer(self):
        url = urlsplit(self.path)
        scheme, _, session = self.headers.get("Authorization", "").partition(" ")
        request = api.Request(self._body(), dict(parse_qsl(url.query)),
                              session.strip() if scheme.lower() == "bearer" else None)
        return api.handle(self.server.club, self.command, url.path, request)

    def _body(self):
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            raise bad_request("Bad Content-Length.") from None
        if not 0 <= length <= MAX_BODY:
            raise Refused("too_large", "That request is too large.", 413)
        raw = self.rfile.read(length)
        if not raw.strip():
            return {}
        try:
            data = json.loads(raw)
        except (ValueError, RecursionError):
            raise bad_request("The body is not valid JSON.") from None
        if not isinstance(data, dict):
            raise bad_request("The body must be a JSON object.")
        return data

    def _reply(self, status, body):
        payload = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(payload)

    def send_error(self, code, message=None, explain=None):
        """The library's own refusals, as JSON like the rest."""
        self._reply(code, {"error": "bad_request", "message": message or "Bad request."})

    def log_message(self, *args):
        pass


class Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 128

    def __init__(self, address, club):
        self.club = club
        super().__init__(address, Handler)


def main():
    data_dir = os.environ.get("DATA_DIR") or "data"
    os.environ["DATA_DIR"] = data_dir  # the outbox sender reads it
    try:
        os.makedirs(data_dir, exist_ok=True)
    except OSError as error:
        sys.exit(f"Cannot start: DATA_DIR is not usable: {error}")
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s",
        handlers=[logging.StreamHandler(),
                  logging.FileHandler(os.path.join(data_dir, "server.log"), encoding="utf-8")])
    try:
        port = int(os.environ.get("PORT") or 8000)
        club = Club(data_dir, os.environ.get("ORGANISER_EMAIL"), os.environ.get("MAIL_SENDER"))
        server = Server(("127.0.0.1", port), club)
    except (ConfigError, ImportError, OSError, ValueError) as error:
        log.error("Cannot start: %s", error)
        sys.exit(1)
    stop = timed.start(club)
    log.info("Listening on 127.0.0.1:%s", port)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        stop()
