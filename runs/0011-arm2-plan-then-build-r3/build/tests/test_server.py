import http.client
import json
import socket
import threading
import unittest
from unittest import mock

from codeduel.server import Handler, Server
from codeduel.state import AppState


class ServerTest(unittest.TestCase):
    def setUp(self):
        quiet = mock.patch.object(Handler, "log_message")
        quiet.start()
        self.addCleanup(quiet.stop)
        self.server = Server(("127.0.0.1", 0), AppState())
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    def request(self, method, path, body=None, headers={}):
        connection = http.client.HTTPConnection(*self.server.server_address, timeout=5)
        self.addCleanup(connection.close)
        connection.request(method, path, body, headers)
        response = connection.getresponse()
        self.assertEqual(response.getheader("Content-Type"), "application/json")
        data = response.read()
        return response.status, json.loads(data) if data else None

    def raw(self, request):
        with socket.create_connection(self.server.server_address, timeout=5) as sock:
            sock.sendall(request)
            return b"".join(iter(lambda: sock.recv(4096), b""))

    def test_full_game(self):
        status, game = self.request("POST", "/games")
        self.assertEqual(status, 201)
        path = f"/games/{game['id']}"
        for _ in range(8):
            status, result = self.request(
                "POST", path + "/guesses", json.dumps({"guess": ["red"] * 4}))
            self.assertEqual(status, 200)
            if result["status"] != "in_progress":
                break
        self.assertIn("secret", self.request("GET", path)[1])

    def test_full_duel(self):
        def post(path, token=None, **body):
            headers = {"Authorization": f"Bearer {token}"} if token else {}
            return self.request("POST", path, json.dumps(body), headers)

        host = post("/players", name="Hal")[1]["token"]
        guest = post("/players", name="Gus")[1]["token"]
        self.assertEqual(self.request("GET", "/lobby")[0], 401)
        path = f"/duels/{post('/duels', host)[1]['id']}"
        self.assertEqual(post(path + "/join", guest)[0], 200)
        for token in (host, guest):
            self.assertEqual(post(path + "/secret", token, secret=["red"] * 4)[0], 200)
        for token in (guest, host):
            status, result = post(path + "/guesses", token, guess=["red"] * 4)
            self.assertEqual(status, 200)
        self.assertEqual(result["status"], "finished")
        duel = self.request("GET", path, headers={"Authorization": f"Bearer {host}"})[1]
        self.assertTrue(duel["draw"])

    def test_bad_content_length(self):
        for value in ("abc", "-1", "10241", "9" * 5000):
            with self.subTest(value=value[:10]):
                reply = self.raw(
                    f"POST /games HTTP/1.0\r\nContent-Length: {value}\r\n\r\n".encode())
                self.assertIn(b" 400 ", reply.split(b"\r\n")[0])

    def test_errors_are_json(self):
        for method, status in [("PUT", 405), ("OPTIONS", 501), ("HEAD", 501)]:
            with self.subTest(method=method):
                self.assertEqual(self.request(method, "/games")[0], status)
        reply = self.raw(b"nonsense\r\n\r\n")
        self.assertTrue(reply.startswith(b"HTTP/1.0 400 "), reply)
        self.assertIn(b'{"error": ', reply)

    def test_unexpected_error_is_500(self):
        with mock.patch("codeduel.api.handle", side_effect=RuntimeError), \
                mock.patch("traceback.print_exc"):
            self.assertEqual(self.request("GET", "/health")[0], 500)
