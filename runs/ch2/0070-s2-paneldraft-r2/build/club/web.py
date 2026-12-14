"""The HTTP server: JSON in, JSON out."""

import json
import logging
import logging.handlers
import os
import signal
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .app import App

log = logging.getLogger(__name__)

MAX_BODY = 64 * 1024


class Handler(BaseHTTPRequestHandler):
    timeout = 30  # drop clients that stall

    def _respond(self):
        try:
            body = self._read_body()
            if body is None:
                return
            status, reply = self.server.app.handle(
                self.command, self.path, self.headers.get("Authorization"), body)
        except Exception:
            # The path may be logged; bodies and headers hold secrets and are not.
            log.exception("Error handling %s %s", self.command, self.path)
            status, reply = 500, {"error": "Something went wrong on our side."}
        self._send(status, reply)

    do_GET = do_POST = do_PATCH = do_PUT = do_DELETE = _respond

    def _read_body(self):
        """The request's JSON object, or None after replying that it is no good."""
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = -1
        if not 0 <= length <= MAX_BODY:
            self._send(413 if length > MAX_BODY else 400, {"error": "Bad request body."})
            return None
        raw = self.rfile.read(length)
        if not raw.strip():
            return {}
        try:
            body = json.loads(raw)
        except (ValueError, RecursionError):
            body = None
        if not isinstance(body, dict):
            self._send(400, {"error": "The request body must be a JSON object."})
            return None
        return body

    def _send(self, status, reply):
        data = json.dumps(reply).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def send_error(self, code, message=None, explain=None):
        self._send(code, {"error": message or "Bad request."})

    def log_message(self, format, *args):
        log.debug(format, *args)


class Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 128

    def __init__(self, address, app):
        self.app = app
        super().__init__(address, Handler)


def _set_up_logging(data_dir):
    os.makedirs(data_dir, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        handlers=[
            logging.StreamHandler(),
            logging.handlers.RotatingFileHandler(
                os.path.join(data_dir, "server.log"), maxBytes=1_000_000, backupCount=3),
        ],
    )


def main():
    data_dir = os.environ.get("DATA_DIR")
    port = os.environ.get("PORT", "")
    if not data_dir or not port.isdigit():
        print("Set DATA_DIR (where to keep data) and PORT (a number).", file=sys.stderr)
        return 2
    _set_up_logging(data_dir)
    try:
        app = App(data_dir, os.environ.get("ORGANISER_EMAIL"), os.environ.get("MAIL_SENDER"))
        # Bind before starting timed work, so a second copy stops here.
        server = Server(("127.0.0.1", int(port)), app)
    except (ValueError, OSError, OverflowError) as e:
        log.error("Cannot start: %s", e)
        return 1

    def stop(signum, frame):
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, stop)
    app.start()
    log.info("Listening on 127.0.0.1:%s", port)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        log.info("Stopping")
    except Exception:
        log.exception("The server stopped unexpectedly")
        return 1
    finally:
        server.server_close()
        app.stop()
    return 0
