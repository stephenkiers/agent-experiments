#!/usr/bin/env python3
"""Start the walking club service: PORT=8000 DATA_DIR=data ORGANISER_EMAIL=... python3 server.py"""

import json
import os
import threading
import time
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from club import api, config, members, store, trips
from club.errors import Refused

MAX_BODY = 64 * 1024
TICK_SECONDS = 0.5  # timed emails must go within 2 seconds of falling due


class Handler(BaseHTTPRequestHandler):
    timeout = 30
    store = None  # set in main()

    def _serve(self):
        try:
            url = urlsplit(self.path)
            body = self._read_body()
            scheme, _, session = self.headers.get("Authorization", "").partition(" ")
            session = session.strip() if scheme.lower() == "bearer" else ""
            with self.store.work() as work:
                status, reply = api.handle(work, self.command, url.path,
                                           parse_qs(url.query), session, body)
        except Refused as refusal:
            status, reply = refusal.status, {"error": refusal.message}
        except Exception:
            traceback.print_exc()
            status, reply = 500, {"error": "Something went wrong on our side."}
        self._reply(status, reply)

    do_GET = do_POST = do_PATCH = do_DELETE = _serve

    def _read_body(self):
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = -1
        if not 0 <= length <= MAX_BODY:
            raise Refused(400, "The request body is too large or its length is wrong.")
        try:
            body = json.loads(self.rfile.read(length) or b"{}")
        except (ValueError, RecursionError):
            raise Refused(400, "The request body is not valid JSON.")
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
        pass  # no request log: URLs and addresses need not be kept


def run_timer(club_store):
    while True:
        try:
            with club_store.work() as work:
                trips.send_due(work)
        except Exception:
            traceback.print_exc()  # try again on the next tick
        time.sleep(TICK_SECONDS)


def main():
    organiser = os.environ.get("ORGANISER_EMAIL", "").strip()
    data_dir = Path(os.environ.get("DATA_DIR") or "data")
    port = int(os.environ.get("PORT") or 8000)
    Handler.store = store.Store(data_dir, config.load(organiser))
    with Handler.store.work() as work:
        members.ensure_first_organiser(work, organiser)
        if not work.one("SELECT 1 FROM members WHERE organiser AND active"):
            raise SystemExit("Set ORGANISER_EMAIL to the first organiser's email address.")
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    threading.Thread(target=run_timer, args=(Handler.store,), daemon=True).start()
    print(f"Walking club service on http://127.0.0.1:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
