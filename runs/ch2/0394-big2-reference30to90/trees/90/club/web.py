"""JSON over HTTP: reads a request, calls the club office, writes the reply. No club rules here."""

from __future__ import annotations

import json
import re
import sys
import traceback
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Callable
from urllib.parse import parse_qs, urlsplit

from .board import board_routes
from .cabin_desk import cabin_routes
from .cars import car_routes
from .deposits import deposit_routes
from .feedback import feedback_routes
from .duties import duty_routes
from .kept import kept_routes
from .mailbox import mailbox_routes
from .kit import kit_routes
from .meal_desk import MealDesk
from .office import Caller, ClubOffice
from .pack import pack_routes
from .polls import poll_routes
from .questions import question_routes
from .register import register_routes
from .refusals import Refusal, bad_request

NOT_HERE = Refusal(404, "There is nothing at this address.", "not_found")


def _routes(office: ClubOffice) -> list[tuple[str, str, Callable]]:
    """(method, path pattern, handler(caller, body, query, *ids)) for every call the club answers."""
    routes = [
        ("GET", r"/health", lambda caller, body, query: {"status": "ready"}),
        ("POST", r"/login/request", lambda caller, body, query: office.ask_for_link(body)),
        ("POST", r"/login", lambda caller, body, query: office.log_in(body)),
        ("GET", r"/me", lambda caller, body, query: office.show_me(caller)),
        ("PUT", r"/me/emergency", lambda caller, body, query: office.set_emergency(caller, None, body)),
        ("DELETE", r"/me/emergency", lambda caller, body, query: office.clear_emergency(caller, None)),
        ("PUT", r"/members/(\d+)/emergency", lambda caller, body, query, member_id: office.set_emergency(caller, member_id, body)),
        ("DELETE", r"/members/(\d+)/emergency", lambda caller, body, query, member_id: office.clear_emergency(caller, member_id)),
        ("GET", r"/trips/(\d+)/emergency", lambda caller, body, query, trip_id: office.trip_emergency(caller, trip_id)),
        ("PUT", r"/me/away", lambda caller, body, query: office.set_away(caller, None, body)),
        ("PUT", r"/members/(\d+)/away", lambda caller, body, query, member_id: office.set_away(caller, member_id, body)),
        ("PATCH", r"/me", lambda caller, body, query: office.change_me(caller, body)),
        ("GET", r"/me/trips", lambda caller, body, query: office.my_trips(caller, lambda: _wanted_date(query))),
        ("GET", r"/me/accounts", lambda caller, body, query: office.my_accounts(caller)),
        ("GET", r"/leaders", lambda caller, body, query: office.leaders(caller, lambda: _wanted_year(query))),
        ("GET", r"/me/leading", lambda caller, body, query: office.my_leading(caller, lambda: _wanted_year(query))),
        ("GET", r"/accounts", lambda caller, body, query: office.year_accounts(caller, lambda: _wanted_year(query))),
        ("GET", r"/me/history", lambda caller, body, query: office.my_history(caller, lambda: _wanted_year(query))),
        ("GET", r"/members/(\d+)/history", lambda caller, body, query, member_id: office.member_history(caller, member_id, lambda: _wanted_year(query))),
        ("POST", r"/members", lambda caller, body, query: (201, office.add_member(caller, body))),
        ("PATCH", r"/members/(\d+)", lambda caller, body, query, member_id: office.change_member(caller, member_id, body)),
        ("DELETE", r"/members/(\d+)", lambda caller, body, query, member_id: office.remove_member(caller, member_id)),
        ("POST", r"/members/(\d+)/merge", lambda caller, body, query, member_id: office.merge_member(caller, member_id, body)),
        ("POST", r"/members/(\d+)/forget", lambda caller, body, query, member_id: office.forget_member(caller, member_id)),
        ("POST", r"/trips", lambda caller, body, query: (201, office.create_trip(caller, body))),
        ("GET", r"/trips", lambda caller, body, query: office.list_trips(caller, _wants_past(query), query.get("grade"), query.get("series"),
                                                                 _wants(query, "for_me"), query)),
        ("GET", r"/trips/deleted", lambda caller, body, query: office.deleted_trips(caller)),
        ("GET", r"/trips/(\d+)", lambda caller, body, query, trip_id: office.show_trip(caller, trip_id)),
        ("DELETE", r"/trips/(\d+)", lambda caller, body, query, trip_id: office.delete_trip(caller, trip_id)),
        ("GET", r"/trips/(\d+)/sheet", lambda caller, body, query, trip_id: office.trip_sheet(caller, trip_id)),
        ("GET", r"/trips/(\d+)/missing", lambda caller, body, query, trip_id: office.missing_list(caller, trip_id)),
        ("POST", r"/trips/(\d+)/missing/ask", lambda caller, body, query, trip_id: office.ask_missing(caller, trip_id)),
        ("GET", r"/trips/(\d+)/note", lambda caller, body, query, trip_id: office.joining_note(caller, trip_id)),
        ("PUT", r"/trips/(\d+)/leader", lambda caller, body, query, trip_id: office.name_leader(caller, trip_id, body)),
        ("PATCH", r"/trips/(\d+)", lambda caller, body, query, trip_id: office.change_trip(caller, trip_id, body)),
        ("POST", r"/trips/(\d+)/copy", lambda caller, body, query, trip_id: (201, office.copy_trip(caller, trip_id, body))),
        ("POST", r"/trips/(\d+)/cancel", lambda caller, body, query, trip_id: office.cancel_trip(caller, trip_id, body)),
        ("POST", r"/trips/(\d+)/restore", lambda caller, body, query, trip_id: office.restore_trip(caller, trip_id)),
        ("POST", r"/trips/(\d+)/signups/close", lambda caller, body, query, trip_id: office.close_signups(caller, trip_id, body)),
        ("POST", r"/trips/(\d+)/signups/open", lambda caller, body, query, trip_id: office.open_signups(caller, trip_id, body)),
        ("GET", r"/trips/(\d+)/waiting", lambda caller, body, query, trip_id: office.waiting_list(caller, trip_id)),
        ("PUT", r"/trips/(\d+)/waiting", lambda caller, body, query, trip_id: office.put_waiting_in_order(caller, trip_id, body)),
        ("POST", r"/trips/(\d+)/signup", lambda caller, body, query, trip_id: office.sign_up(caller, trip_id, body)),
        ("POST", r"/trips/(\d+)/signups", lambda caller, body, query, trip_id: office.sign_up_group(caller, trip_id, body)),
        ("POST", r"/trips/(\d+)/guest/remove",
         lambda caller, body, query, trip_id: office.remove_guest(caller, trip_id, body)),
        ("POST", r"/trips/(\d+)/dropout", lambda caller, body, query, trip_id: office.drop_out(caller, trip_id, body)),
        ("POST", r"/trips/(\d+)/transfer", lambda caller, body, query, trip_id: office.transfer(caller, trip_id, body)),
        ("POST", r"/trips/(\d+)/watch", lambda caller, body, query, trip_id: office.watch_trip(caller, trip_id, body)),
        ("POST", r"/trips/(\d+)/give", lambda caller, body, query, trip_id: office.give_place(caller, trip_id, body)),
        ("POST", r"/trips/(\d+)/take", lambda caller, body, query, trip_id: office.take_place(caller, trip_id)),
        ("POST", r"/trips/(\d+)/accept", lambda caller, body, query, trip_id: office.accept(caller, trip_id)),
        ("POST", r"/trips/(\d+)/costs", lambda caller, body, query, trip_id: (201, office.add_cost(caller, trip_id, body))),
        ("GET", r"/trips/(\d+)/costs", lambda caller, body, query, trip_id: office.list_costs(caller, trip_id, query)),
        ("GET", r"/trips/(\d+)/costs/log", lambda caller, body, query, trip_id: office.read_cost_log(caller, trip_id)),
        ("PATCH", r"/trips/(\d+)/costs/(\d+)", lambda caller, body, query, trip_id, cost_id: office.change_cost(caller, trip_id, cost_id, body)),
        ("DELETE", r"/trips/(\d+)/costs/(\d+)", lambda caller, body, query, trip_id, cost_id: office.delete_cost(caller, trip_id, cost_id)),
        ("POST", r"/trips/(\d+)/fund", lambda caller, body, query, trip_id: office.club_fund(caller, trip_id, body)),
        ("GET", r"/trips/(\d+)/settlement", lambda caller, body, query, trip_id: office.settlement(caller, trip_id)),
        ("POST", r"/trips/(\d+)/settle", lambda caller, body, query, trip_id: office.settle_costs(caller, trip_id, body)),
        ("POST", r"/trips/(\d+)/settlement/paid", lambda caller, body, query, trip_id: office.mark_paid(caller, trip_id, body)),
        ("POST", r"/trips/(\d+)/messages", lambda caller, body, query, trip_id: (201, office.send_message(caller, trip_id, body))),
        ("GET", r"/trips/(\d+)/messages", lambda caller, body, query, trip_id: office.read_messages(caller, trip_id)),
        ("POST", r"/trips/(\d+)/reopen", lambda caller, body, query, trip_id: office.reopen_costs(caller, trip_id)),
    ]
    routes += cabin_routes(office)
    routes += MealDesk(office).routes()
    routes += pack_routes(office)
    routes += kit_routes(office)
    routes += duty_routes(office)
    routes += kept_routes(office)
    routes += register_routes(office)
    routes += car_routes(office)
    routes += question_routes(office)
    routes += deposit_routes(office)
    routes += feedback_routes(office)
    routes += board_routes(office)
    routes += mailbox_routes(office)
    routes += poll_routes(office)
    routes.append(("GET", r"/stats", lambda caller, body, query: office.stats(caller)))
    routes.append(("GET", r"/rates", lambda caller, body, query: office.rates(caller)))
    routes.append(("GET", r"/export", lambda caller, body, query: office.export(caller)))
    routes.append(("GET", r"/log", lambda caller, body, query: office.read_log(caller, query)))
    routes.append(("GET", r"/mail/failures", lambda caller, body, query: office.mail_failures(caller)))
    return [(method, re.compile(pattern + r"/?"), handler) for method, pattern, handler in routes]


def _wants_past(query: dict) -> bool:
    return _wants(query, "past")


def _wants(query: dict, key: str) -> bool:
    value = next((v for v in query.get(key, []) if v), "").lower()
    return value in ("1", "true", "yes")


def _wanted_date(query: dict) -> date | None:
    """The `date` asked for, or None when the address has none. A blank one is not a date."""
    values = query.get("date")
    if values is None:
        return None
    if len(values) == 1 and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", values[0]):
        try:
            return date.fromisoformat(values[0])
        except ValueError:
            pass
    raise bad_request("The date must be a day written as YYYY-MM-DD, such as 2027-05-01.", "date_bad")


def _wanted_year(query: dict) -> str | None:
    """The `year` asked for (four figures), or None when the address has none."""
    values = query.get("year")
    if values is None:
        return None
    if len(values) == 1 and re.fullmatch(r"[0-9]{4}", values[0]):
        return values[0]
    raise bad_request("The year must be four figures, such as 2027.", "year_bad")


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
                    result = handler(self._caller(), body, parse_qs(parts.query, keep_blank_values=True), *ids)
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
