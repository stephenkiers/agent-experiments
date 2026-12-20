"""The thin HTTP layer over App.handle."""
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

MAX_BODY = 64 * 1024


def make_handler(app):
    class Handler(BaseHTTPRequestHandler):
        timeout = 30

        def respond(self):
            try:
                length = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                length = -1
            if not 0 <= length <= MAX_BODY:
                self.reply(400, {"error": "invalid_request", "message": "Bad request size."})
                return
            body = self.rfile.read(length)
            self.reply(*app.handle(self.command, self.path,
                                   self.headers.get("Authorization"), body))

        do_GET = do_POST = do_PATCH = do_DELETE = do_PUT = respond

        def reply(self, status, content):
            data = json.dumps(content).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def send_error(self, code, message=None, explain=None):
            """The standard library's own refusals (unknown method and so on), as JSON."""
            self.reply(404 if code == 501 else code,
                       {"error": "invalid_request", "message": message or "Bad request."})

        def log_message(self, format, *args):
            pass  # errors go to server.log; ordinary requests are not recorded

    return Handler


class Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 64
