"""The HTTP layer, fed raw requests through a stand-in socket (needs no open port)."""
import io
import json

from club.http import make_handler
from tests.support import ClubTest


class FakeSocket:
    def __init__(self, data):
        self.data, self.sent = data, b""

    def makefile(self, *args, **kwargs):
        return io.BytesIO(self.data)

    def sendall(self, data):
        self.sent += bytes(data)

    def settimeout(self, value):
        pass


class Http(ClubTest):
    def request(self, head, body=b""):
        sock = FakeSocket(head.encode() + b"\r\nContent-Length: %d\r\n\r\n" % len(body) + body)
        make_handler(self.app)(sock, ("127.0.0.1", 1), None)
        headers, _, reply = sock.sent.partition(b"\r\n\r\n")
        return int(headers.split()[1]), json.loads(reply)

    def test_health_and_refusals_are_json(self):
        self.assertEqual(self.request("GET /health HTTP/1.1"), (200, {}))
        self.assertEqual(self.request("GET /trips HTTP/1.1")[0], 401)
        self.assertEqual(self.request("PUT /trips HTTP/1.1")[0], 404)
        status, reply = self.request("POST /login HTTP/1.1", b"{nope")
        self.assertEqual((status, reply["error"]), (400, "invalid_request"))

    def test_bearer_token_is_read_from_the_header(self):
        head = "GET /trips HTTP/1.1\r\nAuthorization: Bearer " + self.boss["session"]
        self.assertEqual(self.request(head), (200, {"trips": []}))
