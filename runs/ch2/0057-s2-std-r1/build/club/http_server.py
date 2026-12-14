"""The HTTP transport, with limits on request size, time and concurrency."""

import json
import logging
import secrets
import socket
import sqlite3
import threading
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from socketserver import BaseRequestHandler, TCPServer

from club import api
from club.context import Context
from club.errors import ClockError, Invalid, Refused, StoredDataError, TooLarge

MAX_BODY_BYTES = 16_384
MAX_DISCARDED_BYTES = 1_000_000
MAX_CONCURRENT = 32
SOCKET_TIMEOUT_SECONDS = 10

log = logging.getLogger("club")


class ClubServer(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 64

    def __init__(self, port: int, context: Context) -> None:
        """Listen on 127.0.0.1. Raises OSError if the port cannot be used."""
        self.context = context
        self._slots = threading.BoundedSemaphore(MAX_CONCURRENT)
        super().__init__(("127.0.0.1", port), Handler)

    def server_bind(self) -> None:
        """Bind without HTTPServer's host name lookup, which can stall the start."""
        TCPServer.server_bind(self)
        self.server_name, self.server_port = "127.0.0.1", self.server_address[1]

    def process_request(
        self,
        request: socket.socket | tuple[bytes, socket.socket],
        client_address: object,
    ) -> None:
        self._slots.acquire()
        try:
            super().process_request(request, client_address)
        except RuntimeError:  # No thread could be started, so nothing will release.
            self._slots.release()
            raise

    def process_request_thread(
        self,
        request: socket.socket | tuple[bytes, socket.socket],
        client_address: object,
    ) -> None:
        try:
            super().process_request_thread(request, client_address)
        finally:
            self._slots.release()


class Handler(BaseHTTPRequestHandler):
    timeout = SOCKET_TIMEOUT_SECONDS

    def __init__(
        self,
        request: socket.socket | tuple[bytes, socket.socket],
        client_address: object,
        server: ClubServer,
    ) -> None:
        self._club = server
        self._request_id = secrets.token_hex(8)
        BaseRequestHandler.__init__(self, request, client_address, server)

    def do_GET(self) -> None:
        self._serve(api.Method.GET)

    def do_POST(self) -> None:
        self._serve(api.Method.POST)

    def do_PATCH(self) -> None:
        self._serve(api.Method.PATCH)

    def do_DELETE(self) -> None:
        self._serve(api.Method.DELETE)

    def send_error(
        self,
        code: int,
        message: str | None = None,  # noqa: ARG002
        explain: str | None = None,  # noqa: ARG002
    ) -> None:
        """Refuse in JSON what the base class would refuse in HTML (bad or unknown method)."""
        status = HTTPStatus.METHOD_NOT_ALLOWED if code == HTTPStatus.NOT_IMPLEMENTED else code
        self._send(api.Reply(HTTPStatus(status), {"error": HTTPStatus(status).phrase}))

    def _serve(self, method: api.Method) -> None:
        try:
            request = api.Request(
                method=method,
                target=self.path,
                authorization=self.headers.get("Authorization"),
                idempotency_key=self.headers.get("Idempotency-Key"),
                body=self._body(),
            )
            reply = api.handle(self._club.context, request)
        except Refused as refusal:
            reply = api.Reply(refusal.status, {"error": refusal.message})
        except (ClockError, StoredDataError, OSError, sqlite3.Error):
            log.exception("request %s failed: %s", self._request_id, method.value)
            reply = api.Reply(
                HTTPStatus.INTERNAL_SERVER_ERROR,
                {"error": "something went wrong", "request_id": self._request_id},
            )
        self._send(reply)

    def _send(self, reply: api.Reply) -> None:
        content = json.dumps(reply.body).encode()
        self.send_response(reply.status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Request-Id", self._request_id)
        self.end_headers()
        self.wfile.write(content)

    def _body(self) -> dict[str, object]:
        """The request's JSON object; no body counts as an empty one.

        Raises Invalid or TooLarge, and OSError if the connection fails.
        """
        length_text = self.headers.get("Content-Length", "0")
        if not (length_text.isascii() and length_text.isdigit() and len(length_text) <= 9):
            raise Invalid("Content-Length must be a number")
        if "Transfer-Encoding" in self.headers:
            raise Invalid("send the body with a Content-Length")
        length = int(length_text)
        if length > MAX_BODY_BYTES:
            self._discard(min(length, MAX_DISCARDED_BYTES))
            raise TooLarge("the request body is too large")
        if length == 0:
            return {}
        try:
            content: object = json.loads(self.rfile.read(length))
        except (ValueError, RecursionError) as error:
            raise Invalid("the request body is not valid JSON") from error
        if not isinstance(content, dict):
            raise Invalid("the request body must be a JSON object")
        return {str(key): value for key, value in content.items()}

    def _discard(self, count: int) -> None:
        """Read unwanted input so that the refusal reaches the sender. Raises OSError."""
        while count > 0:
            chunk = self.rfile.read(min(count, MAX_BODY_BYTES))
            if not chunk:
                return
            count -= len(chunk)

    def log_request(self, code: int | str = "-", size: int | str = "-") -> None:  # noqa: ARG002
        # Method, path without query, and status only: never headers or bodies.
        path = self.path.split("?")[0][:100]
        log.info("request %s %s %r %s", self._request_id, self.command, path, code)
