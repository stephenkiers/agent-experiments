"""The web server: reads requests, writes JSON replies, and starts the timed work."""
import json
import logging
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from . import api, config, members, scheduler
from .errors import Refused
from .store import Store

MAX_BODY = 64 * 1024


class Handler(BaseHTTPRequestHandler):
    timeout = 30  # drop clients that stall

    def do_GET(self):
        self._serve()

    do_POST = do_PATCH = do_PUT = do_DELETE = do_GET

    def _serve(self):
        store = self.server.store
        try:
            url = urlsplit(self.path)
            body = self._body()
            scheme, _, session = self.headers.get("Authorization", "").partition(" ")
            if scheme.lower() != "bearer":
                session = ""
            with store.transaction() as tx:
                status, reply = api.handle(tx, self.command, url.path, parse_qs(url.query),
                                           body, session.strip())
        except Refused as refusal:
            status, reply = refusal.status, {"error": refusal.message}
        except Exception:
            logging.exception("request failed: %s %s", self.command, self.path.split("?")[0])
            status, reply = 500, {"error": "something went wrong on our side"}
        try:
            store.deliver_mail()
        except Exception:
            logging.exception("could not write mail; will try again")
        self._reply(status, reply)

    def _body(self):
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = -1
        if length < 0:
            raise Refused(400, "bad Content-Length")
        if length > MAX_BODY:
            raise Refused(413, "request is too large")
        raw = self.rfile.read(length)
        if not raw.strip():
            return {}
        try:
            body = json.loads(raw)
        except (ValueError, RecursionError):
            raise Refused(400, "the request body is not valid JSON")
        if not isinstance(body, dict):
            raise Refused(400, "the request body must be a JSON object")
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
        pass  # request lines are not worth keeping; failures are logged above


class Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 64

    def __init__(self, address, store):
        self.store = store
        super().__init__(address, Handler)


def open_store(environ=os.environ):
    organiser = environ.get("ORGANISER_EMAIL", "").strip().lower()
    if not organiser:
        raise SystemExit("Set ORGANISER_EMAIL to the first organiser's email address.")
    data_dir = Path(environ.get("DATA_DIR") or "data")
    data_dir.mkdir(parents=True, exist_ok=True)
    store = Store(data_dir, config.load(default_contact=organiser))
    with store.transaction() as tx:
        members.ensure_first_organiser(tx, organiser)
    return store


def main():
    logging.basicConfig(format="%(asctime)s %(levelname)s %(message)s")
    store = open_store()
    port = int(os.environ.get("PORT") or 8000)
    server = Server(("127.0.0.1", port), store)
    threading.Thread(target=scheduler.run_forever, args=(store,), daemon=True).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
