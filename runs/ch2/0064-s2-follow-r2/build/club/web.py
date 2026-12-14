"""HTTP and JSON around App, and the thread that does the timed work."""

import json
import logging
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

MAX_BODY = 64 * 1024
TICK_SECONDS = 0.5


class Handler(BaseHTTPRequestHandler):
    timeout = 30  # drop clients that stall

    def _serve(self):
        try:
            length = int(self.headers.get("Content-Length") or 0)
            if not 0 <= length <= MAX_BODY:
                return self._reply(413, {"error": "The request is too large."})
            raw = self.rfile.read(length)
            data = json.loads(raw) if raw.strip() else {}
            if not isinstance(data, dict):
                raise ValueError
        except (ValueError, RecursionError):
            return self._reply(400, {"error": "The request body must be a JSON object."})
        self._reply(*self.server.app.handle(
            self.command, self.path, self.headers.get("Authorization"), data))

    do_GET = do_POST = do_PUT = do_PATCH = do_DELETE = _serve

    def _reply(self, status, reply):
        body = json.dumps(reply, ensure_ascii=False).encode("utf-8", "replace")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def send_error(self, code, message=None, explain=None):
        """Errors raised by the standard library are JSON too."""
        self._reply(code, {"error": message or "Bad request."})


class Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 64

    def __init__(self, address, app):
        self.app = app
        super().__init__(address, Handler)


def run_timer(app, stop):
    while not stop.is_set():
        try:
            app.tick()
        except Exception:
            logging.exception("Timed work failed; will try again")
        stop.wait(TICK_SECONDS)


def serve(app, port):
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    server = Server(("127.0.0.1", port), app)
    stop = threading.Event()
    threading.Thread(target=run_timer, args=(app, stop), daemon=True).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        stop.set()
        server.server_close()
