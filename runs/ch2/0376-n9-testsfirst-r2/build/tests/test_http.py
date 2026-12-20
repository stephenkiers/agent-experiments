"""The HTTP layer in server.py, fed a request through a stand-in socket (no port needed)."""
import io
import json
import shutil
import tempfile
import unittest

import server
from club.app import App


class Socket:
    def __init__(self, data):
        self.data, self.sent = data, b""

    def makefile(self, *args, **kwargs):
        return io.BytesIO(self.data)

    def settimeout(self, seconds):
        pass

    def sendall(self, data):
        self.sent += data


class HttpLayer(unittest.TestCase):
    def setUp(self):
        folder = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, folder, True)
        app = App({"DATA_DIR": folder, "ORGANISER_EMAIL": "boss@example.com"})
        app.start()
        self.addCleanup(app.stop)
        self.handler = server.make_handler(app)

    def send(self, request_line, body=b"", length=None):
        length = len(body) if length is None else length
        sock = Socket(f"{request_line} HTTP/1.1\r\nContent-Length: {length}\r\n\r\n".encode() + body)
        self.handler(sock, ("127.0.0.1", 0), None)
        head, _, reply = sock.sent.partition(b"\r\n\r\n")
        return int(head.split()[1]), json.loads(reply)

    def test_health(self):
        self.assertEqual(self.send("GET /health"), (200, {}))

    def test_body_reaches_the_application(self):
        body = json.dumps({"email": "boss@example.com"}).encode()
        self.assertEqual(self.send("POST /login/request", body), (200, {}))

    def test_refusals_are_json(self):
        for line, body, status, code in (("GET /trips", b"", 401, "not_logged_in"),
                                         ("GET /nowhere", b"", 404, "not_found"),
                                         ("PUT /trips", b"", 404, "not_found"),
                                         ("POST /login", b"not json", 400, "bad_request")):
            got, reply = self.send(line, body)
            self.assertEqual((got, reply["error"]), (status, code), line)

    def test_oversized_request_is_refused(self):
        self.assertEqual(self.send("POST /login", length=10_000_000)[0], 400)
