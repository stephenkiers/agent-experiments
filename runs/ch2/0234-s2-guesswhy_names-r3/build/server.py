#!/usr/bin/env python3
"""Walking club trip service. Run: python3 server.py

Environment: PORT, DATA_DIR, ORGANISER_EMAIL, and optionally MAIL_SENDER.
See README.md.
"""
import json
import os
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from club.app import App                                  # noqa: E402
from club.clock import Clock                              # noqa: E402
from club.config import ConfigError, load_config          # noqa: E402
from club.context import Context                          # noqa: E402
from club.mail import Mailer, TemplateError, load_templates, make_sender  # noqa: E402
from club.store import Store                              # noqa: E402

MAX_BODY = 1024 * 1024
TICK_SECONDS = 0.5


def build_app(data_dir):
    os.makedirs(data_dir, exist_ok=True)
    config = load_config(data_dir)
    ctx = Context(config, Store(os.path.join(data_dir, "state.json")), Clock(data_dir))
    templates = load_templates(os.path.join(HERE, "templates"))
    sender = make_sender(os.environ.get("MAIL_SENDER", "").strip(),
                         os.path.join(data_dir, "outbox"))
    ctx.mailer = Mailer(ctx, templates, sender)
    app = App(ctx, os.path.join(data_dir, "error.log"))
    organiser = os.environ.get("ORGANISER_EMAIL", "").strip()
    if organiser:
        app.members.bootstrap(organiser)
        ctx.store.save_if_changed()
    return app


def make_handler(app):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def _serve(self):
            url = urlsplit(self.path)
            length = int(self.headers.get("Content-Length") or 0)
            raw = self.rfile.read(min(length, MAX_BODY)) if length else b""
            try:
                body = json.loads(raw) if raw.strip() else {}
            except ValueError:
                body = None
            if body is None:
                status, reply = 400, {"message": "The request body is not valid JSON."}
            else:
                status, reply = app.handle(self.command, url.path.rstrip("/") or "/",
                                           parse_qs(url.query),
                                           self.headers.get("Authorization"), body)
            data = json.dumps(reply).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        do_GET = do_POST = do_PATCH = do_DELETE = do_PUT = _serve

        def log_message(self, fmt, *args):
            pass

    return Handler


def tick_forever(app):
    stop = threading.Event()
    while not stop.wait(TICK_SECONDS):
        app.tick()


def main():
    try:
        port = int(os.environ["PORT"])
        data_dir = os.environ["DATA_DIR"]
    except (KeyError, ValueError):
        sys.exit("PORT (a number) and DATA_DIR must be set.")
    try:
        app = build_app(data_dir)
    except (ConfigError, TemplateError, ImportError) as exc:
        sys.exit(f"Cannot start: {exc}")
    threading.Thread(target=tick_forever, args=(app,), daemon=True).start()
    server = ThreadingHTTPServer(("127.0.0.1", port), make_handler(app))
    server.daemon_threads = True
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
