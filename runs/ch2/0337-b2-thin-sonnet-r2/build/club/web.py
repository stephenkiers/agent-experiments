"""The HTTP server and the timer thread."""
import json
import logging
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qsl, urlsplit

from . import config
from .api import Request
from .app import App
from .errors import Refused

MAX_BODY = 64 * 1024
TICK_SECONDS = 0.5
log = logging.getLogger("club")


class Server(ThreadingHTTPServer):
    request_queue_size = 64

    def __init__(self, address, app):
        self.app = app
        super().__init__(address, Handler)


class Handler(BaseHTTPRequestHandler):
    timeout = 30  # a stalled client does not hold its thread for ever

    def _serve(self):
        try:
            url = urlsplit(self.path)
            token = self.headers.get("Authorization", "").removeprefix("Bearer ").strip()
            request = Request(self._body(), dict(parse_qsl(url.query)), token)
            status, reply = self.server.app.handle(self.command, url.path, request)
        except Refused as refusal:
            status, reply = refusal.status, {"error": refusal.message}
        except Exception:
            log.exception("Request failed")
            status, reply = 500, {"error": "Something went wrong."}
        self._reply(status, reply)

    do_GET = do_POST = do_PATCH = do_DELETE = do_PUT = _serve

    def _body(self):
        try:
            length = int(self.headers.get("Content-Length") or 0)
            if not 0 <= length <= MAX_BODY:
                raise Refused(413, "The request is too large.")
            raw = self.rfile.read(length)
            body = json.loads(raw) if raw.strip() else {}
        except (ValueError, RecursionError):
            raise Refused(400, "The request body is not valid JSON.") from None
        if not isinstance(body, dict):
            raise Refused(400, "The request body must be a JSON object.")
        return body

    def _reply(self, status, reply):
        data = json.dumps(reply).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, format, *args):
        log.info("%s %s", self.address_string(), format % args)


def run_timer(app):
    while True:
        try:
            app.tick()
        except Exception:
            log.exception("Timed work failed; will try again")
        time.sleep(TICK_SECONDS)


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    missing = [n for n in ("PORT", "DATA_DIR", "ORGANISER_EMAIL") if not os.environ.get(n)]
    if missing:
        raise SystemExit(f"Please set {', '.join(missing)} (see README.md)")
    app = App(Path(os.environ["DATA_DIR"]), config.load(), os.environ["ORGANISER_EMAIL"])
    server = Server(("127.0.0.1", int(os.environ["PORT"])), app)
    threading.Thread(target=run_timer, args=(app,), daemon=True).start()
    log.info("Listening on http://127.0.0.1:%s", server.server_port)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
