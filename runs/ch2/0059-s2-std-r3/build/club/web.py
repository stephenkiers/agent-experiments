"""HTTP transport: reads a request off a socket and writes the reply."""

import json
import logging
import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

from club.api import MAX_BODY_BYTES, Api, Request, Response, error_response, new_request_id

MAX_CONCURRENT_REQUESTS = 32
SOCKET_TIMEOUT_SECONDS = 10

_log = logging.getLogger(__name__)

# The standard library types a connection as either a stream socket or a UDP pair.
Connection = socket.socket | tuple[bytes, socket.socket]
Address = tuple[str, int] | str


class ClubServer(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 64

    def __init__(self, port: int, api: Api, bind: bool = True) -> None:
        """Listen on 127.0.0.1. Raises OSError if the port cannot be used."""
        self.api = api
        self._slots = threading.BoundedSemaphore(MAX_CONCURRENT_REQUESTS)
        super().__init__(("127.0.0.1", port), _Handler, bind_and_activate=bind)

    def process_request(self, request: Connection, client_address: Address) -> None:
        # Waits for a free slot; every slot frees itself within the socket timeouts.
        self._slots.acquire()
        try:
            super().process_request(request, client_address)
        except RuntimeError:  # no thread could be started
            self._slots.release()
            raise

    def process_request_thread(self, request: Connection, client_address: Address) -> None:
        try:
            super().process_request_thread(request, client_address)
        finally:
            self._slots.release()

    def handle_error(self, request: Connection, client_address: Address) -> None:
        _log.exception("unhandled error while serving a request")


class _Handler(BaseHTTPRequestHandler):
    server: ClubServer
    timeout = SOCKET_TIMEOUT_SECONDS

    def do_GET(self) -> None:
        self._serve()

    def do_POST(self) -> None:
        self._serve()

    def do_PATCH(self) -> None:
        self._serve()

    def do_DELETE(self) -> None:
        self._serve()

    def do_PUT(self) -> None:
        self._serve()

    def _serve(self) -> None:
        length_header = self.headers.get("Content-Length", "0").strip()
        if "Transfer-Encoding" in self.headers or not (
            length_header.isascii() and length_header.isdigit()
        ):
            self._refuse(400, "send the body with a Content-Length")
            return
        if len(length_header) > 9 or int(length_header) > MAX_BODY_BYTES:
            self._refuse(413, "the body is too big")
            return
        body = self.rfile.read(int(length_header))
        if len(body) != int(length_header):
            self._refuse(400, "the body was cut short")
            return
        url = urlsplit(self.path)
        self._reply(
            self.server.api.handle(
                Request(
                    method=self.command,
                    path=url.path,
                    query=url.query,
                    authorization=self.headers.get("Authorization"),
                    idempotency_key=self.headers.get("Idempotency-Key"),
                    body=body,
                )
            )
        )

    def _refuse(self, status: int, message: str) -> None:
        self._reply(error_response(status, message, new_request_id()))

    def _reply(self, response: Response) -> None:
        content = json.dumps(response.body).encode("utf-8")
        self.send_response(response.status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(content)

    def send_error(self, code: int, message: str | None = None, explain: str | None = None) -> None:
        """Answer the parser's own refusals (bad or unknown method) in JSON too."""
        self.close_connection = True
        self._refuse(405 if code == 501 else code, "the request was not understood")

    def log_message(self, format: str, *args: object) -> None:
        """Say nothing: the API logs each request, without query strings or bodies."""
