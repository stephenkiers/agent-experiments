"""A club in a temporary folder, driven through the API with a clock the tests set."""

import json
import tempfile
import unittest
from dataclasses import dataclass
from pathlib import Path

from club.api import Api, Request
from club.app import App
from club.config import load_settings

ORGANISER = "olive@example.org"
START = "2027-05-10T08:00:00Z"


@dataclass(frozen=True)
class Email:
    to: str
    subject: str
    body: str
    kind: str


class ClubTest(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.data = Path(folder.name)
        self.set_time("2027-05-01T12:00:00Z")
        self.start_server()
        self.boss = self.login(ORGANISER)

    def start_server(self) -> None:
        settings = load_settings(
            {"PORT": "8000", "DATA_DIR": str(self.data), "ORGANISER_EMAIL": ORGANISER}
        )
        self.app = App(settings)
        self.api = Api(self.app)

    def set_time(self, moment: str) -> None:
        (self.data / "now.txt").write_text(moment, encoding="ascii")

    def call(
        self,
        method: str,
        path: str,
        body: object = None,
        session: str | None = None,
        status: int = 200,
        query: str = "",
        key: str | None = None,
    ) -> dict[str, object]:
        response = self.api.handle(
            Request(
                method,
                path,
                query=query,
                authorization=None if session is None else f"Bearer {session}",
                idempotency_key=key,
                body=b"" if body is None else json.dumps(body).encode(),
            )
        )
        self.assertEqual(response.status, status, response.body)
        return dict(response.body)

    def mails(self, kind: str | None = None, to: str | None = None) -> list[Email]:
        found = [
            Email(**json.loads(path.read_text(encoding="utf-8")))
            for path in sorted((self.data / "outbox").glob("*.json"))
        ]
        return [m for m in found if (kind is None or m.kind == kind) and (to is None or m.to == to)]

    def link_token(self, email: str) -> str:
        self.call("POST", "/login/request", {"email": email})
        body = self.mails("login", email)[-1].body
        return body.split("https://club.example/login?token=")[1].split()[0]

    def login(self, email: str) -> str:
        reply = self.call("POST", "/login", {"token": self.link_token(email)})
        return str(reply["session"])

    def member(
        self, name: str, organiser: bool = False, phone: str = "07700 900123"
    ) -> tuple[int, str, str]:
        """Add a member; returns their id, email and session."""
        email = f"{name.split()[0].lower()}@example.org"
        body = {"email": email, "name": name, "phone": phone, "organiser": organiser}
        reply = self.call("POST", "/members", body, self.boss, 201)
        return self.number(reply["id"]), email, self.login(email)

    def trip(self, places: int = 1, starts_at: str = START, title: str = "Ridge") -> int:
        body = {"title": title, "starts_at": starts_at, "places": places}
        return self.number(self.call("POST", "/trips", body, self.boss, 201)["id"])

    def number(self, value: object) -> int:
        assert isinstance(value, int)
        return value

    def signup(
        self, trip: int, session: str, guest: str | None = None, status: int = 200
    ) -> dict[str, object]:
        body = {} if guest is None else {"guest_name": guest}
        return self.call("POST", f"/trips/{trip}/signup", body, session, status)

    def dropout(self, trip: int, session: str) -> None:
        self.call("POST", f"/trips/{trip}/dropout", {}, session)

    def show(self, trip: int, session: str) -> dict[str, object]:
        return self.call("GET", f"/trips/{trip}", session=session)

    def taken(self, trip: int) -> object:
        return self.show(trip, self.boss)["places_taken"]
