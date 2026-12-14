"""The HTTP handler and the mail thread, fed through a stand-in for a socket."""

import io
import json
import threading

from club.web import Handler
from .support import ADMIN, ClubTest


class FakeSocket:
    def __init__(self, request):
        self.incoming = io.BytesIO(request)
        self.outgoing = bytearray()

    def makefile(self, mode, *args):
        return self.incoming

    def sendall(self, data):
        self.outgoing += data

    def settimeout(self, seconds):
        pass


class Http(ClubTest):
    def send(self, method, path, body=None, session=None):
        data = json.dumps(body).encode() if body is not None else b""
        head = f"{method} {path} HTTP/1.1\r\nHost: x\r\nContent-Length: {len(data)}\r\n"
        if session:
            head += f"Authorization: Bearer {session}\r\n"
        socket = FakeSocket(head.encode() + b"\r\n" + data)
        Handler(socket, ("127.0.0.1", 0), type("Server", (), {"app": self.app}))
        headers, _, reply = bytes(socket.outgoing).partition(b"\r\n\r\n")
        return int(headers.split()[1]), json.loads(reply)

    def test_json_over_http(self):
        self.assertEqual(self.send("GET", "/health")[0], 200)
        self.assertEqual(self.send("GET", "/trips", session=self.admin), (200, {"trips": []}))
        self.assertEqual(self.send("GET", "/trips")[0], 401)
        for method, path in (("OPTIONS", "/trips"), ("POST", "/login")):
            status, reply = self.send(method, path, [1] if method == "POST" else None)
            self.assertGreaterEqual(status, 400)
            self.assertIn("message", reply)

    def test_mail_thread_has_sent_by_the_time_of_the_reply(self):
        self.app.postman.start()
        self.clear_mail()
        self.send("POST", "/login/request", {"email": ADMIN})
        self.assertEqual(len(self.mail()), 1)

    def test_twenty_at_once_for_one_place(self):
        sessions = [self.member(f"m{n} Test")[1] for n in range(20)]
        trip = self.trip(places=1)
        replies = []
        threads = [threading.Thread(target=lambda s=s: replies.append(
            self.send("POST", f"/trips/{trip}/signup", {}, s)[1])) for s in sessions]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(sum(r["status"] == "going" for r in replies), 1)
        self.assertEqual(sorted(r["position"] for r in replies if r["status"] == "waiting"),
                         list(range(1, 20)))
