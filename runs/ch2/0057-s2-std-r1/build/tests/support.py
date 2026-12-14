"""The real HTTP handler over a socket pair (no port needed), with its own DATA_DIR
and a clock the test moves."""

import http.client
import json
import socket
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

from club import app, timed
from club.http_server import ClubServer, Handler

ORGANISER = "olive@example.org"
START = "2027-05-01T08:00:00Z"
"""Saturday 09:00 in London. The reminder is due 2027-04-29T08:00:00Z."""


class ClubTestCase(unittest.TestCase):
    config: str | None = None

    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.data = Path(folder.name) / "data"
        self.data.mkdir()
        self.set_time("2027-04-01T12:00:00Z")
        if self.config is not None:
            (self.data / "config.json").write_text(self.config)
        self.context = app.build(
            {"PORT": "1", "DATA_DIR": str(self.data), "ORGANISER_EMAIL": ORGANISER}
        )
        self.server = mock.Mock(spec=ClubServer)
        self.server.context = self.context
        self.organiser = self.log_in(ORGANISER)

    def set_time(self, moment: str) -> None:
        (self.data / "now.txt").write_text(moment)

    def tick(self) -> None:
        timed.run(self.context)

    def call(
        self,
        method: str,
        path: str,
        body: object = None,
        session: str | None = None,
        status: int = 200,
        headers: dict[str, str] | None = None,
    ) -> dict[str, object]:
        sent = dict(headers or {})
        if session is not None:
            sent["Authorization"] = f"Bearer {session}"
        client, served = socket.socketpair()
        thread = threading.Thread(target=self._serve, args=(served,))
        thread.start()
        connection = http.client.HTTPConnection("127.0.0.1", timeout=5)
        connection.sock = client
        try:
            encoded = None if body is None else json.dumps(body)
            connection.request(method, path, encoded, sent)
            response = connection.getresponse()
            content: object = json.loads(response.read())
        finally:
            connection.close()
            client.close()
            thread.join()
        assert isinstance(content, dict)
        self.assertEqual(response.status, status, content)
        return {str(key): value for key, value in content.items()}

    def _serve(self, served: socket.socket) -> None:
        with served:
            served.settimeout(5)
            Handler(served, ("127.0.0.1", 0), self.server)

    def mail(self, kind: str | None = None, to: str | None = None) -> list[dict[str, str]]:
        found: list[dict[str, str]] = []
        for path in sorted((self.data / "outbox").glob("*.json")):
            content: object = json.loads(path.read_text())
            assert isinstance(content, dict)
            email = {str(key): str(value) for key, value in content.items()}
            if kind in (None, email["kind"]) and to in (None, email["to"]):
                found.append(email)
        return found

    def recipients(self, kind: str) -> list[str]:
        return [email["to"].split("@")[0] for email in self.mail(kind)]

    def log_in(self, email: str) -> str:
        self.call("POST", "/login/request", {"email": email})
        token = self.mail("login", email)[-1]["body"].split("?token=")[1].split()[0]
        return str(self.call("POST", "/login", {"token": token})["session"])

    def member(self, name: str, organiser: bool = False) -> tuple[int, str]:
        email = f"{name.split()[0].lower()}@example.org"
        body = {"email": email, "name": name, "phone": "07700 900123", "organiser": organiser}
        made = self.call("POST", "/members", body, self.organiser, status=201)
        member_id = made["id"]
        assert isinstance(member_id, int)
        return member_id, self.log_in(email)

    def trip(self, places: int, starts_at: str = START) -> int:
        body = {"title": "Ridge walk", "starts_at": starts_at, "places": places}
        made = self.call("POST", "/trips", body, self.organiser, status=201)
        trip_id = made["id"]
        assert isinstance(trip_id, int)
        return trip_id

    def sign_up(
        self, trip: int, session: str, status: int = 200, **body: object
    ) -> dict[str, object]:
        return self.call("POST", f"/trips/{trip}/signup", body, session, status)

    def drop_out(self, trip: int, session: str) -> None:
        self.call("POST", f"/trips/{trip}/dropout", {}, session)

    def show(self, trip: int, session: str | None = None) -> dict[str, object]:
        return self.call("GET", f"/trips/{trip}", session=session or self.organiser)

    def names(self, trip: int, group: str) -> list[str]:
        people = self.show(trip)[group]
        assert isinstance(people, list)
        return [str(person["name"]).split()[0] for person in people]
