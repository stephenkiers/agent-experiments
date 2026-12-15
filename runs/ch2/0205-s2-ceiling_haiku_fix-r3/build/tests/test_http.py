"""The HTTP layer and start-up, checked without opening sockets where possible.

Requests are fed to the real request handler through in-memory streams. The last test
starts `server.py` for real and needs a local port.
"""

import io
import json
import os
import random
import re
import subprocess
import sys
import time
import unittest
import urllib.error
import urllib.request

from walkclub.web import make_handler

from .support import REPO, ClubTestCase, ORGANISER_EMAIL, ORGANISER_ID


class FakeHeaders(dict):
    """Header lookup that ignores case, as the real headers do."""

    def __init__(self, items):
        super().__init__({key.lower(): value for key, value in items.items()})

    def get(self, key, default=None):
        return super().get(key.lower(), default)


def send(club, method, path, body=None, token=None, email=None, auth_mode="link", raw=None):
    """Run one request through the handler. Returns (status, parsed JSON body)."""
    if raw is None:
        raw = json.dumps(body).encode("utf-8") if body is not None else b""
    headers = {"Content-Length": str(len(raw)), "Content-Type": "application/json"}
    if token is not None:
        headers["Authorization"] = f"Bearer {token}"
    if email is not None:
        headers["X-Member-Email"] = email
    handler_class = make_handler(club, auth_mode)
    handler = handler_class.__new__(handler_class)
    handler.path = path
    handler.command = method
    handler.request_version = "HTTP/1.0"
    handler.requestline = f"{method} {path} HTTP/1.0"
    handler.client_address = ("127.0.0.1", 0)
    handler.headers = FakeHeaders(headers)
    handler.rfile = io.BytesIO(raw)
    handler.wfile = io.BytesIO()
    getattr(handler, f"do_{method}")()
    head, _, payload = handler.wfile.getvalue().partition(b"\r\n\r\n")
    status = int(head.split(b" ")[1])
    return status, (json.loads(payload) if payload else None)


class HttpTests(ClubTestCase):
    def setUp(self):
        super().setUp()
        self.club = self.make_club()
        self.ann = self.add_member(self.club, "Ann Smith", "ann@example.com")
        self.trip = self.add_trip(self.club, places=2)

    def session_for(self, address):
        status, _ = send(self.club, "POST", "/login/request", {"email": address})
        self.assertEqual(status, 200)
        token = self.login_token(self.mails(address, "login")[-1])
        status, body = send(self.club, "POST", "/login", {"token": token})
        self.assertEqual(status, 200)
        return body["session"]

    def test_health_is_open(self):
        self.assertEqual(send(self.club, "GET", "/health"), (200, {"status": "ok"}))

    def test_sign_in_then_use_the_trip_list_and_sign_up(self):
        session = self.session_for("ann@example.com")
        status, body = send(self.club, "GET", "/trips", token=session)
        self.assertEqual(status, 200)
        self.assertEqual(body["trips"][0]["id"], self.trip)
        status, body = send(self.club, "POST", f"/trips/{self.trip}/signup", {}, token=session)
        self.assertEqual((status, body), (200, {"status": "going", "waiting": False}))

    def test_create_returns_201_and_refusal_is_a_plain_message(self):
        org = self.session_for(ORGANISER_EMAIL)
        status, body = send(self.club, "POST", "/trips", {"title": "Coast", "starts_at": "2027-06-01T08:00:00Z",
                                                          "places": 4}, token=org)
        self.assertEqual(status, 201)
        self.assertIn("id", body)
        status, body = send(self.club, "POST", "/trips", {"title": "", "starts_at": "x", "places": 0}, token=org)
        self.assertEqual(status, 400)
        self.assertIn("message", body)

    def test_members_cannot_use_organiser_routes(self):
        session = self.session_for("ann@example.com")
        status, body = send(self.club, "POST", "/members", {"email": "x@example.com", "name": "X Y"}, token=session)
        self.assertEqual(status, 403)
        self.assertIn("message", body)

    def test_missing_or_wrong_sign_in_is_refused(self):
        status, body = send(self.club, "GET", "/trips")
        self.assertEqual(status, 401)
        self.assertIn("message", body)
        status, body = send(self.club, "GET", "/trips", token="not-a-real-session")
        self.assertEqual(status, 401)

    def test_unknown_route_and_wrong_method(self):
        self.assertEqual(send(self.club, "GET", "/nope")[0], 404)
        status, body = send(self.club, "PUT", "/trips")
        self.assertEqual(status, 405)
        self.assertIn("message", body)

    def test_body_that_is_not_a_json_object_is_refused(self):
        session = self.session_for("ann@example.com")
        status, body = send(self.club, "POST", f"/trips/{self.trip}/signup", token=session, raw=b"[1, 2]")
        self.assertEqual(status, 400)
        self.assertIn("JSON object", body["message"])
        status, body = send(self.club, "POST", f"/trips/{self.trip}/signup", token=session, raw=b"{oops")
        self.assertEqual(status, 400)

    def test_header_mode_trusts_the_header_and_refuses_links(self):
        club = self.make_club(auth_mode="header", data_dir=self.new_data_dir())
        self.add_member(club, "Ann Smith", "ann@example.com")
        status, body = send(club, "GET", "/trips", email="ann@example.com", auth_mode="header")
        self.assertEqual(status, 200)
        status, body = send(club, "GET", "/trips", email="nobody@example.com", auth_mode="header")
        self.assertEqual(status, 401)
        status, body = send(club, "POST", "/login/request", {"email": "ann@example.com"}, auth_mode="header")
        self.assertEqual(status, 403)
        self.assertIn("message", body)

    def test_every_refusal_has_a_readable_message(self):
        """E6: several plain words, ending with a full stop, and no code names in them."""
        session = self.session_for("ann@example.com")
        refusals = [
            send(self.club, "GET", "/trips"),
            send(self.club, "GET", "/nope"),
            send(self.club, "PUT", "/trips"),
            send(self.club, "POST", "/members", {"email": "x@example.com", "name": "X"}, token=session),
            send(self.club, "POST", f"/trips/{self.trip}/accept", {}, token=session),
            send(self.club, "POST", f"/trips/{self.trip + 99}/signup", {}, token=session),
            send(self.club, "POST", "/login", {"token": "bogus"}),
            send(self.club, "POST", f"/trips/{self.trip}/signup", {"guest_name": 5}, token=session),
        ]
        for status, body in refusals:
            self.assertGreaterEqual(status, 400, body)
            self.assertLess(status, 500, body)
            message = body["message"]
            self.assertGreaterEqual(len(message.split()), 4, message)
            self.assertTrue(message.endswith("."), message)
            self.assertIsNone(re.search(r"\b[a-z]+_[a-z]+\b", message), message)

    def test_link_request_reply_is_the_same_for_members_and_strangers(self):
        self.assertEqual(send(self.club, "POST", "/login/request", {"email": "ann@example.com"}),
                         send(self.club, "POST", "/login/request", {"email": "stranger@example.com"}))


class StartUpTests(ClubTestCase):
    def run_server(self, env_extra, data_dir=None):
        env = {key: value for key, value in os.environ.items() if key not in ("PORT", "DATA_DIR", "ORGANISER_EMAIL",
                                                                              "IMPORT_FILE", "MAIL_SENDER", "AUTH")}
        env.update({"DATA_DIR": data_dir or self.data_dir, "PORT": str(self.free_port())})
        env.update(env_extra)
        return subprocess.run([sys.executable, str(REPO / "server.py")], env=env, capture_output=True,
                              text=True, timeout=20, cwd=str(REPO))

    @staticmethod
    def free_port():
        return random.randint(20000, 60000)

    def test_bad_time_zone_stops_the_server_with_a_plain_line(self):
        self.write_config({"timezone": "Mars/Olympus"})
        result = self.run_server({"ORGANISER_EMAIL": ORGANISER_EMAIL})
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Mars/Olympus", result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def test_fresh_data_without_an_organiser_stops_the_server(self):
        result = self.run_server({})
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("ORGANISER_EMAIL", result.stderr)

    def test_bad_import_file_stops_the_server(self):
        path = os.path.join(self.data_dir, "bad.json")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write('{"not": "a club export"}')
        result = self.run_server({"IMPORT_FILE": path}, data_dir=os.path.join(self.data_dir, "fresh"))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("not a club export", result.stderr)

    def test_missing_mail_sender_stops_the_server(self):
        result = self.run_server({"ORGANISER_EMAIL": ORGANISER_EMAIL, "MAIL_SENDER": "no_such_mail_module"})
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("no_such_mail_module", result.stderr)

    def test_server_starts_and_answers_health(self):
        """Needs a local port. In a sandbox that forbids local binding, this test fails with EPERM."""
        port = self.free_port()
        env = dict(os.environ, DATA_DIR=self.data_dir, PORT=str(port), ORGANISER_EMAIL=ORGANISER_EMAIL)
        process = subprocess.Popen([sys.executable, str(REPO / "server.py")], env=env,
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, cwd=str(REPO))
        try:
            deadline = time.time() + 15
            body = None
            while time.time() < deadline and body is None:
                try:
                    with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=2) as reply:
                        body = json.loads(reply.read())
                except (urllib.error.URLError, ConnectionError):
                    time.sleep(0.2)
            self.assertEqual(body, {"status": "ok"}, process.stderr.read() if process.poll() is not None else "")
        finally:
            process.terminate()
            process.communicate(timeout=10)
