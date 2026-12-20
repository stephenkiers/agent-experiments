"""Starts the club's trip sign-up service: `python3 server.py`. See README.md."""
import json
import os
import signal
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from club.app import App
from club.settings import StartupError

MAX_BODY = 64 * 1024


def make_handler(app):
    class Handler(BaseHTTPRequestHandler):
        timeout = 30

        def respond(self):
            try:
                length = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                length = -1
            if 0 <= length <= MAX_BODY:
                status, reply = app.handle(self.command, self.path,
                                           self.headers.get("Authorization"), self.rfile.read(length))
            else:
                status, reply = 400, {"error": "bad_request", "message": "The request is too large."}
                self.close_connection = True
            data = json.dumps(reply).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        do_GET = do_POST = do_PATCH = do_DELETE = do_PUT = respond

        def log_message(self, *args):
            pass    # request lines would put login tokens and addresses in the terminal

    return Handler


def main():
    try:
        app = App(os.environ)
        port = int(os.environ.get("PORT", ""))
        httpd = ThreadingHTTPServer(("127.0.0.1", port), make_handler(app))
    except StartupError as problem:
        sys.exit(f"Cannot start: {problem}")
    except (ValueError, OverflowError):
        sys.exit("Cannot start: PORT must be set to a port number.")
    except OSError as problem:
        sys.exit(f"Cannot start: {problem}")
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    app.start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
        app.stop()


if __name__ == "__main__":
    main()
