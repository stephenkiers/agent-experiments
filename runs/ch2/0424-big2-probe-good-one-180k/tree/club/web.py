"""JSON over HTTP: reads a request, calls the club office, writes the reply. No club rules here."""

from __future__ import annotations

import json
import re
import sys
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Callable
from urllib.parse import parse_qs, urlsplit

from .cabin_desk import cabin_routes
from .car_desk import car_routes
from .polls import poll_routes
from .pack_desk import pack_routes
from .meal_desk import MealDesk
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
        ("PATCH", r"/members/(\d+)", lambda caller, body, query, member_id: office.change_member(caller, member_id, body)),
        ("POST", r"/members/(\d+)/forget", lambda caller, body, query, member_id: office.forget_member(caller, int(member_id))),
        ("POST", r"/members/(\d+)/merge", lambda caller, body, query, member_id: office.merge_members(caller, int(member_id), body)),
        ("DELETE", r"/members/(\d+)", lambda caller, body, query, member_id: office.remove_member(caller, member_id)),
        ("GET", r"/me", lambda caller, body, query: office.show_me(caller)),
        ("GET", r"/trips/(\d+)/sheet", lambda caller, body, query, trip_id: office.trip_sheet(caller, int(trip_id))),
        ("PUT", r"/trips/(\d+)/leader", lambda caller, body, query, trip_id: office.set_leader(caller, int(trip_id), body)),
        ("PUT", r"/me/away", lambda caller, body, query: office.set_my_away(caller, body)),
        ("PUT", r"/members/(\d+)/away", lambda caller, body, query, member_id: office.set_away(caller, int(member_id), body)),
        ("PUT", r"/me/emergency", lambda caller, body, query: office.set_my_emergency(caller, body)),
        ("DELETE", r"/me/emergency", lambda caller, body, query: office.clear_my_emergency(caller)),
        ("PUT", r"/members/(\d+)/emergency", lambda caller, body, query, member_id: office.set_emergency(caller, int(member_id), body)),
        ("DELETE", r"/members/(\d+)/emergency", lambda caller, body, query, member_id: office.set_emergency(caller, int(member_id), None)),
        ("GET", r"/trips/(\d+)/emergency", lambda caller, body, query, trip_id: office.trip_emergency(caller, int(trip_id))),
        ("GET", r"/trips/(\d+)/note", lambda caller, body, query, trip_id: office.show_note(caller, int(trip_id))),
        ("PUT", r"/trips/(\d+)/register", lambda caller, body, query, trip_id: office.mark_register(caller, int(trip_id), body)),
        ("GET", r"/trips/(\d+)/register", lambda caller, body, query, trip_id: office.show_register(caller, int(trip_id))),
        ("PUT", r"/trips/(\d+)/answers", lambda caller, body, query, trip_id: office.answer_questions(caller, int(trip_id), body)),
        ("GET", r"/trips/(\d+)/answers", lambda caller, body, query, trip_id: office.show_answers(caller, int(trip_id))),
        ("GET", r"/trips/(\d+)/kit", lambda caller, body, query, trip_id: office.show_kit(caller, int(trip_id))),
        ("POST", r"/trips/(\d+)/kit/returned", lambda caller, body, query, trip_id: office.kit_returned(caller, int(trip_id), body)),
        ("POST", r"/trips/(\d+)/kit/lost", lambda caller, body, query, trip_id: office.kit_lost(caller, int(trip_id), body)),
        ("POST", r"/trips/(\d+)/kept/release", lambda caller, body, query, trip_id: office.release_kept(caller, int(trip_id), body)),
        ("GET", r"/kit/out", lambda caller, body, query: office.kit_out(caller)),
        ("POST", r"/trips/(\d+)/kit/take", lambda caller, body, query, trip_id: office.take_kit(caller, int(trip_id), body)),
        ("POST", r"/trips/(\d+)/messages", lambda caller, body, query, trip_id: (201, office.send_message(caller, int(trip_id), body))),
        ("GET", r"/trips/(\d+)/messages", lambda caller, body, query, trip_id: office.read_messages(caller, int(trip_id))),
        ("GET", r"/rates", lambda caller, body, query: office.rates(caller)),
        ("GET", r"/stats", lambda caller, body, query: office.stats(caller)),
        ("POST", r"/trips/(\d+)/signups/close", lambda caller, body, query, trip_id: office.close_signups(caller, int(trip_id), body)),
        ("POST", r"/trips/(\d+)/signups/open", lambda caller, body, query, trip_id: office.open_signups(caller, int(trip_id))),
        ("POST", r"/trips/(\d+)/signups", lambda caller, body, query, trip_id: office.sign_up_group(caller, int(trip_id), body)),
        ("POST", r"/trips/(\d+)/transfer", lambda caller, body, query, trip_id: office.transfer(caller, int(trip_id), body)),
        ("GET", r"/accounts", lambda caller, body, query: office.year_accounts(caller, query)),
        ("GET", r"/me/mail", lambda caller, body, query: office.my_mail(caller, query)),
        ("POST", r"/me/mail/(\d+)/again", lambda caller, body, query, mail_id: office.mail_again(caller, int(mail_id), body)),
        ("GET", r"/leaders", lambda caller, body, query: office.leaders(caller, query)),
        ("GET", r"/me/leading", lambda caller, body, query: office.my_leading(caller, query)),
        ("GET", r"/me/accounts", lambda caller, body, query: office.my_accounts(caller)),
        ("GET", r"/me/history", lambda caller, body, query: office.my_history(caller, query)),
        ("GET", r"/members/(\d+)/history", lambda caller, body, query, member_id: office.member_history(caller, int(member_id), query)),
        ("GET", r"/me/trips", lambda caller, body, query: office.my_trips(caller, query)),
        ("PATCH", r"/me", lambda caller, body, query: office.change_me(caller, body)),
        ("POST", r"/trips", lambda caller, body, query: (201, office.create_trip(caller, body))),
        ("GET", r"/trips", lambda caller, body, query: office.list_trips(caller, _wants_past(query), (query.get("grade") or [None])[0] or None, (query.get("series") or [None])[0], (query.get("for_me") or [None])[0], {k: v[0] for k, v in query.items()})),
        ("GET", r"/trips/deleted", lambda caller, body, query: office.deleted_trips(caller)),
        ("DELETE", r"/trips/(\d+)", lambda caller, body, query, trip_id: office.delete_trip(caller, int(trip_id))),
        ("GET", r"/trips/(\d+)", lambda caller, body, query, trip_id: office.show_trip(caller, trip_id)),
        ("PATCH", r"/trips/(\d+)", lambda caller, body, query, trip_id: office.change_trip(caller, trip_id, body)),
        ("POST", r"/trips/(\d+)/copy", lambda caller, body, query, trip_id: (201, office.copy_trip(caller, trip_id, body))),
        ("POST", r"/trips/(\d+)/duties", lambda caller, body, query, trip_id: office.take_duty(caller, int(trip_id), body)),
        ("GET", r"/trips/(\d+)/duties", lambda caller, body, query, trip_id: office.show_duties(caller, int(trip_id))),
        ("PUT", r"/trips/(\d+)/feedback", lambda caller, body, query, trip_id: office.send_feedback(caller, int(trip_id), body)),
        ("GET", r"/trips/(\d+)/feedback", lambda caller, body, query, trip_id: office.show_feedback(caller, int(trip_id))),
        ("PUT", r"/trips/(\d+)/waiting", lambda caller, body, query, trip_id: office.order_waiting(caller, int(trip_id), body)),
        ("GET", r"/trips/(\d+)/waiting", lambda caller, body, query, trip_id: office.show_waiting(caller, int(trip_id))),
        ("POST", r"/trips/(\d+)/cancel", lambda caller, body, query, trip_id: office.cancel_trip(caller, trip_id, body)),
        ("POST", r"/trips/(\d+)/signup", lambda caller, body, query, trip_id: office.sign_up(caller, trip_id, body)),
        ("POST", r"/trips/(\d+)/dropout", lambda caller, body, query, trip_id: office.drop_out(caller, trip_id, body)),
        ("POST", r"/trips/(\d+)/give", lambda caller, body, query, trip_id: office.give_place(caller, int(trip_id), body)),
        ("POST", r"/trips/(\d+)/take", lambda caller, body, query, trip_id: office.take_place(caller, int(trip_id))),
        ("POST", r"/trips/(\d+)/accept", lambda caller, body, query, trip_id: office.accept(caller, trip_id)),
        ("POST", r"/trips/(\d+)/missing/ask", lambda caller, body, query, trip_id: office.ask_for_missing(caller, int(trip_id))),
        ("GET", r"/trips/(\d+)/missing", lambda caller, body, query, trip_id: office.show_missing(caller, int(trip_id))),
        ("POST", r"/trips/(\d+)/board", lambda caller, body, query, trip_id: (201, office.put_on_board(caller, int(trip_id), body))),
        ("GET", r"/trips/(\d+)/board", lambda caller, body, query, trip_id: office.show_board(caller, int(trip_id))),
        ("PUT", r"/trips/(\d+)/board/tell", lambda caller, body, query, trip_id: office.board_tell(caller, int(trip_id), body)),
        ("DELETE", r"/trips/(\d+)/board/(\d+)", lambda caller, body, query, trip_id, notice_id: office.take_down_notice(caller, int(trip_id), int(notice_id))),
        ("POST", r"/trips/(\d+)/fund", lambda caller, body, query, trip_id: office.make_fund(caller, int(trip_id), body)),
        ("POST", r"/trips/(\d+)/costs", lambda caller, body, query, trip_id: (201, office.add_cost(caller, trip_id, body))),
        ("GET", r"/trips/(\d+)/costs", lambda caller, body, query, trip_id: office.list_costs(caller, trip_id, query)),
        ("GET", r"/trips/(\d+)/costs/log", lambda caller, body, query, trip_id: office.read_cost_log(caller, trip_id)),
        ("PATCH", r"/trips/(\d+)/costs/(\d+)", lambda caller, body, query, trip_id, cost_id: office.change_cost(caller, trip_id, cost_id, body)),
        ("DELETE", r"/trips/(\d+)/costs/(\d+)", lambda caller, body, query, trip_id, cost_id: office.delete_cost(caller, trip_id, cost_id)),
        ("POST", r"/trips/(\d+)/settlement/paid", lambda caller, body, query, trip_id: office.mark_paid(caller, trip_id, body)),
        ("POST", r"/trips/(\d+)/deposits", lambda caller, body, query, trip_id: office.record_deposit(caller, int(trip_id), body)),
        ("GET", r"/trips/(\d+)/deposits", lambda caller, body, query, trip_id: office.show_deposits(caller, int(trip_id))),
        ("DELETE", r"/trips/(\d+)/deposits/(\d+)", lambda caller, body, query, trip_id, member_id: office.take_deposit_away(caller, int(trip_id), int(member_id))),
        ("GET", r"/trips/(\d+)/settlement", lambda caller, body, query, trip_id: office.settlement(caller, trip_id)),
        ("POST", r"/trips/(\d+)/guest/remove", lambda caller, body, query, trip_id: office.remove_guest(caller, int(trip_id), body)),
        ("POST", r"/trips/(\d+)/watch", lambda caller, body, query, trip_id: office.watch_trip(caller, int(trip_id), body)),
        ("POST", r"/trips/(\d+)/restore", lambda caller, body, query, trip_id: office.restore_trip(caller, trip_id)),
        ("POST", r"/trips/(\d+)/settle", lambda caller, body, query, trip_id: office.settle_costs(caller, trip_id, body)),
        ("POST", r"/trips/(\d+)/reopen", lambda caller, body, query, trip_id: office.reopen_costs(caller, trip_id)),
    ]
    routes += cabin_routes(office)
    routes += MealDesk(office).routes()
    routes += pack_routes(office)
    routes += car_routes(office)
    routes += poll_routes(office)
    routes.append(("GET", r"/export", lambda caller, body, query: office.export(caller)))
    routes.append(("GET", r"/log", lambda caller, body, query: office.read_log(caller, {k: v[0] for k, v in query.items()})))
    routes.append(("GET", r"/mail/failures", lambda caller, body, query: office.mail_failures(caller)))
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
                    result = handler(self._caller(), body, parse_qs(parts.query, keep_blank_values=parts.path.endswith("/history") or parts.path in ("/accounts", "/leaders", "/me/leading") or parts.path == "/trips" or parts.path == "/log" or parts.path == "/me/mail"), *ids)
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
