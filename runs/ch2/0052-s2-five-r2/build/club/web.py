"""HTTP: turning requests into calls on routes.py, and the background timer."""
import json
import logging
import os
import signal
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qsl, urlsplit

from . import members, routes, timed
from .app import App
from .errors import ApiError

MAX_BODY = 64 * 1024
TICK_SECONDS = 0.5
log = logging.getLogger("club")


def match(method, path):
    parts = path.strip("/").split("/")
    for route_method, pattern, who, handler in routes.ROUTES:
        if route_method != method or len(pattern) != len(parts):
            continue
        ids = []
        for expected, actual in zip(pattern, parts):
            if expected == "{id}" and actual.isascii() and actual.isdigit() and len(actual) < 10:
                ids.append(int(actual))
            elif expected != actual:
                break
        else:
            return who, handler, ids
    raise ApiError(404, "There is nothing at that address.")


class Handler(BaseHTTPRequestHandler):
    app: App  # set by serve()
    timeout = 30

    def do_GET(self):
        self._handle()

    do_POST = do_PATCH = do_DELETE = do_GET

    def _handle(self):
        try:
            status, reply = self._dispatch()
        except ApiError as error:
            status, reply = error.status, {"error": error.message}
        except Exception:
            log.exception("Failed to handle %s %s", self.command, urlsplit(self.path).path)
            status, reply = 500, {"error": "Something went wrong on the server."}
        self._reply(status, reply)

    def _dispatch(self):
        url = urlsplit(self.path)
        data = self._body()
        who, handler, ids = match(self.command, url.path)
        app = self.app
        # Bring timed work up to date first, so it is saved even if the call is refused.
        with app.transaction():
            timed.run(app)
        with app.transaction():
            user = None
            if who != routes.ANYONE:
                scheme, _, session = self.headers.get("Authorization", "").partition(" ")
                user = members.authenticate(app, session.strip() if scheme == "Bearer" else "")
                if who == routes.ORGANISER and not user["organiser"]:
                    raise ApiError(403, "Only an organiser can do that.")
            result = handler(app, routes.Request(data, dict(parse_qsl(url.query)), ids, user))
            # Send anything this change has made due, such as a late reminder.
            timed.run(app)
        return result

    def _body(self) -> dict:
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = -1
        if not 0 <= length <= MAX_BODY:
            raise ApiError(400, "The request body is too large or has a bad length.")
        raw = self.rfile.read(length)
        if not raw:
            return {}
        try:
            data = json.loads(raw)
        except (ValueError, RecursionError):
            raise ApiError(400, "The request body is not valid JSON.") from None
        if not isinstance(data, dict):
            raise ApiError(400, "The request body must be a JSON object.")
        return data

    def _reply(self, status, reply):
        payload = json.dumps(reply).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(payload)

    def send_error(self, code, message=None, explain=None):
        """The library's own refusals (bad method and so on), as JSON."""
        self.close_connection = True
        self._reply(code, {"error": message or "Bad request."})

    def log_message(self, format, *args):
        pass  # request lines are not logged; they add nothing and may hold personal data


def tick_forever(app, stop: threading.Event):
    while not stop.is_set():
        try:
            with app.transaction():
                timed.run(app)
        except Exception:
            log.exception("Timed work failed; will try again")
        stop.wait(TICK_SECONDS)


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    missing = [n for n in ("PORT", "DATA_DIR", "ORGANISER_EMAIL") if not os.environ.get(n)]
    if missing:
        sys.exit(f"Please set the environment variable(s): {', '.join(missing)}")

    app = App(Path(os.environ["DATA_DIR"]), Path(__file__).parent.parent / "config.json")
    with app.transaction():
        members.ensure_first_organiser(app, os.environ["ORGANISER_EMAIL"])

    Handler.app = app
    server = ThreadingHTTPServer(("127.0.0.1", int(os.environ["PORT"])), Handler)
    stop = threading.Event()
    threading.Thread(target=tick_forever, args=(app, stop), daemon=True).start()
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    log.info("Listening on http://127.0.0.1:%s", server.server_port)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        stop.set()
        server.server_close()
