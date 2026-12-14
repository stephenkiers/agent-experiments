"""The HTTP layer, over an in-process socket pair so that no port is needed."""

import json
import socket

from club.web import ClubServer
from tests.support import ClubTest


class HttpTests(ClubTest):
    def setUp(self) -> None:
        super().setUp()
        self.server = ClubServer(0, self.api, bind=False)
        self.addCleanup(self.server.server_close)

    def exchange(self, raw: bytes) -> tuple[int, object]:
        ours, theirs = socket.socketpair()
        with ours:
            ours.settimeout(5)
            ours.sendall(raw)
            self.server.process_request(theirs, ("test", 0))
            with ours.makefile("rb") as reply:
                head, _, body = reply.read().partition(b"\r\n\r\n")
        return int(head.split()[1]), json.loads(body)

    def test_request_and_reply_are_json_over_http(self) -> None:
        self.assertEqual(
            self.exchange(b"GET /health HTTP/1.1\r\nHost: x\r\n\r\n"),
            (200, {"status": "ok"}),
        )
        head = f"GET /trips HTTP/1.1\r\nAuthorization: Bearer {self.boss}\r\n\r\n"
        self.assertEqual(self.exchange(head.encode()), (200, {"trips": []}))

    def test_oversized_and_unknown_requests_are_refused_in_json(self) -> None:
        big = b"POST /login HTTP/1.1\r\nContent-Length: 999999\r\n\r\n"
        self.assertEqual(self.exchange(big)[0], 413)
        self.assertEqual(self.exchange(b"BREW /pot HTTP/1.1\r\n\r\n")[0], 405)
        bad = b"POST /login HTTP/1.1\r\nContent-Length: 3\r\n\r\n{{{"
        self.assertEqual(self.exchange(bad)[0], 400)
