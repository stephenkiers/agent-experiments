"""JSON over HTTP: reads a request, calls the club office, writes the reply. No club rules here."""

from __future__ import annotations

import json
import re
import sys
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Callable
from urllib.parse import parse_qs, urlsplit

from .office import Caller, ClubOffice
from .refusals import Refusal, bad_request

NOT_HERE = Refusal(404, "There is nothing at this address.", "not_found")


def _routes(office: ClubOffice) -> list[tuple[str, str, Callable]]:
    """(method, path pattern, handler(caller, body, query, *ids)) for every call the club answers."""
    routes = [
        ("GET", r"/health", lambda caller, body, query: {"status": "ready"}),
        ("POST", r"/login/request", lambda caller, body, query: office.ask_for_link(body)),
        ("POST", r"/login", lambda caller, body, query: office.log_in(body)),
        ("POST", r"/members", lambda caller, body, query: (201, office.add_member(caller, body))),
        ("DELETE", r"/members/(\d+)", lambda caller, body, query, member_id: office.remove_member(caller, member_id)),
        ("POST", r"/trips", lambda caller, body, query: (201, office.create_trip(caller, body))),
        ("GET", r"/trips", lambda caller, body, query: office.list_trips(caller, _wants_past(query))),
        ("GET", r"/trips/(\d+)", lambda caller, body, query, trip_id: office.show_trip(caller, trip_id)),
        ("PATCH", r"/trips/(\d+)", lambda caller, body, query, trip_id: office.change_trip(caller, trip_id, body)),
        ("POST", r"/trips/(\d+)/cancel", lambda caller, body, query, trip_id: office.cancel_trip(caller, trip_id)),
        ("POST", r"/trips/(\d+)/signup", lambda caller, body, query, trip_id: office.sign_up(caller, trip_id, body)),
        ("POST", r"/trips/(\d+)/dropout", lambda caller, body, query, trip_id: office.drop_out(caller, trip_id, body)),
        ("POST", r"/trips/(\d+)/accept", lambda caller, body, query, trip_id: office.accept(caller, trip_id)),
    ]
    routes.append(("GET", r"/export", lambda caller, body, query: office.export(caller)))
    routes.append(("GET", r"/log", lambda caller, body, query: office.read_log(caller)))
    routes.append(("GET", r"/mail/failures", lambda caller, body, query: office.mail_failures(caller)))
    routes.extend([
        # rooms and bunkmates
        ("PUT", r"/trips/(\d+)/rooms", lambda caller, body, query, trip_id: office.set_rooms(caller, trip_id, body)),
        ("POST", r"/trips/(\d+)/bunkmates",
         lambda caller, body, query, trip_id: office.set_bunkmates(caller, trip_id, body)),
        ("GET", r"/trips/(\d+)/cabins", lambda caller, body, query, trip_id: office.rooms_for(caller, trip_id)),
        ("POST", r"/trips/(\d+)/cabins/place",
         lambda caller, body, query, trip_id: office.place_in_room(caller, trip_id, body)),
        ("POST", r"/trips/(\d+)/cabins/together",
         lambda caller, body, query, trip_id: office.keep_together(caller, trip_id, body)),
        ("DELETE", r"/trips/(\d+)/cabins/together/(\d+)",
         lambda caller, body, query, trip_id, member_id: office.apart(caller, trip_id, member_id)),
        # meals, diets and shopping
        ("POST", r"/trips/(\d+)/meals", lambda caller, body, query, trip_id: office.add_meal(caller, trip_id, body)),
        ("GET", r"/trips/(\d+)/meals", lambda caller, body, query, trip_id: office.list_meals(caller, trip_id)),
        ("PATCH", r"/trips/(\d+)/meals/(\d+)",
         lambda caller, body, query, trip_id, meal_id: office.change_meal(caller, trip_id, meal_id, body)),
        ("DELETE", r"/trips/(\d+)/meals/(\d+)",
         lambda caller, body, query, trip_id, meal_id: office.remove_meal(caller, trip_id, meal_id)),
        ("POST", r"/trips/(\d+)/meals/(\d+)/attendance",
         lambda caller, body, query, trip_id, meal_id: office.set_attendance(caller, trip_id, meal_id, body)),
        ("PUT", r"/diet", lambda caller, body, query: office.set_diet(caller, body)),
        ("GET", r"/diet", lambda caller, body, query: office.get_diet(caller)),
        ("GET", r"/trips/(\d+)/shopping", lambda caller, body, query, trip_id: office.shopping(caller, trip_id)),
        ("POST", r"/trips/(\d+)/shopping/done",
         lambda caller, body, query, trip_id: office.shopping_done(caller, trip_id)),
        ("GET", r"/trips/(\d+)/shopping/print",
         lambda caller, body, query, trip_id: office.shopping_print(caller, trip_id)),
        # trip costs
        ("POST", r"/trips/(\d+)/costs", lambda caller, body, query, trip_id: office.add_cost(caller, trip_id, body)),
        ("GET", r"/trips/(\d+)/costs", lambda caller, body, query, trip_id: office.list_costs(caller, trip_id)),
        ("GET", r"/trips/(\d+)/costs/history",
         lambda caller, body, query, trip_id: office.cost_history(caller, trip_id)),
        ("PATCH", r"/trips/(\d+)/costs/(\d+)",
         lambda caller, body, query, trip_id, cost_id: office.change_cost(caller, trip_id, cost_id, body)),
        ("DELETE", r"/trips/(\d+)/costs/(\d+)",
         lambda caller, body, query, trip_id, cost_id: office.remove_cost(caller, trip_id, cost_id)),
        ("GET", r"/trips/(\d+)/settlement", lambda caller, body, query, trip_id: office.settlement(caller, trip_id)),
        ("POST", r"/trips/(\d+)/settle", lambda caller, body, query, trip_id: office.settle(caller, trip_id)),
        ("POST", r"/trips/(\d+)/reopen", lambda caller, body, query, trip_id: office.reopen(caller, trip_id)),
    ])
    return [(method, re.compile(pattern + r"/?"), handler) for method, pattern, handler in routes]


def _wants_past(query: dict) -> bool:
    value = (query.get("past") or [""])[0].lower()
    return value in ("1", "true", "yes")


def make_server(office: ClubOffice, port: int) -> ThreadingHTTPServer:
    routes = _routes(office)

    class ClubRequestHandler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def do_GET(self) -> None:
            self._answer("GET")

        def do_POST(self) -> None:
            self._answer("POST")

        def do_PATCH(self) -> None:
            self._answer("PATCH")

        def do_DELETE(self) -> None:
            self._answer("DELETE")

        def do_PUT(self) -> None:
            self._answer("PUT")

        def _answer(self, method: str) -> None:
            try:
                status, reply = self._handle(method)
            except Refusal as refusal:
                status, reply = refusal.status, _refusal_body(refusal)
            except Exception:
                traceback.print_exc(file=sys.stderr)
                status, reply = 500, {"message": "Something went wrong on our side, so please try again."}
            self._send(status, reply)

        def _handle(self, method: str) -> tuple[int, dict]:
            parts = urlsplit(self.path)
            body = self._read_body()
            for route_method, pattern, handler in routes:
                found = pattern.fullmatch(parts.path)
                if found and route_method == method:
                    ids = [int(value) for value in found.groups()]
                    result = handler(self._caller(), body, parse_qs(parts.query), *ids)
                    return result if isinstance(result, tuple) else (200, result)
            raise NOT_HERE

        def _read_body(self) -> dict:
            length = int(self.headers.get("Content-Length") or 0)
            raw = self.rfile.read(length) if length else b""
            if not raw.strip():
                return {}
            try:
                body = json.loads(raw)
            except ValueError:
                raise bad_request("The request could not be read as JSON.", "bad_json")
            if not isinstance(body, dict):
                raise bad_request("The request must be a JSON object.", "bad_json")
            return body

        def _caller(self) -> Caller:
            authorization = self.headers.get("Authorization") or ""
            bearer = authorization[7:].strip() if authorization.lower().startswith("bearer ") else None
            return Caller(bearer, self.headers.get("X-Member-Email"))

        def _send(self, status: int, reply: dict) -> None:
            data = json.dumps(reply).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, format: str, *args: object) -> None:
            pass

    class ClubServer(ThreadingHTTPServer):
        daemon_threads = True
        request_queue_size = 128

    return ClubServer(("127.0.0.1", port), ClubRequestHandler)


def _refusal_body(refusal: Refusal) -> dict:
    return {"message": refusal.message}
