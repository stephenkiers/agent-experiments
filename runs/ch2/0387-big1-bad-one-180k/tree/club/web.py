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
from .meal_desk import MealDesk
from .pack_desk import PackDesk
from .office import Caller, ClubOffice
from .records import Refusal, bad_request

NOT_HERE = Refusal(404, "There is nothing at this address.", "not_found")


def _routes(office: ClubOffice) -> list[tuple[str, str, Callable]]:
    """(method, path pattern, handler(caller, body, query, *ids)) for every call the club answers."""
    routes = [
        ("GET", r"/health", lambda caller, body, query: {"status": "ready"}),
        ("POST", r"/login/request", lambda caller, body, query: office.ask_for_link(body)),
        ("POST", r"/login", lambda caller, body, query: office.log_in(body)),
        ("POST", r"/members", lambda caller, body, query: (201, office.add_member(caller, body))),
        ("GET", r"/me", lambda caller, body, query: office.show_me(caller)),
        ("GET", r"/trips/(\d+)/sheet", lambda caller, body, query, trip_id: office.trip_sheet(caller, trip_id)),
        ("GET", r"/rates", lambda caller, body, query: office.rates(caller)),
        ("GET", r"/stats", lambda caller, body, query: office.stats(caller)),
        ("GET", r"/me/trips", lambda caller, body, query: office.my_trips(caller, query)),
        ("PATCH", r"/me", lambda caller, body, query: office.change_me(caller, body)),
        ("PATCH", r"/members/(\d+)", lambda caller, body, query, member_id: office.change_member(caller, member_id, body)),
        ("DELETE", r"/members/(\d+)", lambda caller, body, query, member_id: office.remove_member(caller, member_id)),
        ("POST", r"/trips", lambda caller, body, query: (201, office.create_trip(caller, body))),
        ("GET", r"/trips", lambda caller, body, query: _list_trips(office, caller, query)),
        ("GET", r"/trips/(\d+)", lambda caller, body, query, trip_id: office.show_trip(caller, trip_id)),
        ("PATCH", r"/trips/(\d+)", lambda caller, body, query, trip_id: office.change_trip(caller, trip_id, body)),
        ("POST", r"/trips/(\d+)/copy", lambda caller, body, query, trip_id: (201, office.copy_trip(caller, trip_id, body))),
        ("POST", r"/trips/(\d+)/cancel", lambda caller, body, query, trip_id: office.cancel_trip(caller, trip_id)),
        ("POST", r"/trips/(\d+)/signup", lambda caller, body, query, trip_id: _sign_up(office, caller, trip_id, body)),
        ("POST", r"/trips/(\d+)/dropout", lambda caller, body, query, trip_id: _drop_out(office, caller, trip_id, body)),
        ("POST", r"/trips/(\d+)/accept", lambda caller, body, query, trip_id: office.accept(caller, trip_id)),
        ("POST", r"/trips/(\d+)/costs", lambda caller, body, query, trip_id: (201, office.add_cost(caller, trip_id, body))),
        ("GET", r"/trips/(\d+)/costs", lambda caller, body, query, trip_id: office.list_costs(caller, trip_id, _category(query))),
        ("GET", r"/trips/(\d+)/costs/log", lambda caller, body, query, trip_id: office.read_cost_log(caller, trip_id)),
        ("PATCH", r"/trips/(\d+)/costs/(\d+)", lambda caller, body, query, trip_id, cost_id: office.change_cost(caller, trip_id, cost_id, body)),
        ("DELETE", r"/trips/(\d+)/costs/(\d+)", lambda caller, body, query, trip_id, cost_id: office.delete_cost(caller, trip_id, cost_id)),
        ("GET", r"/trips/(\d+)/settlement", lambda caller, body, query, trip_id: office.settlement(caller, trip_id)),
        ("POST", r"/trips/(\d+)/settle", lambda caller, body, query, trip_id: office.settle_costs(caller, trip_id, body)),
        ("POST", r"/trips/(\d+)/settlement/paid", lambda caller, body, query, trip_id: office.mark_paid(caller, trip_id, body)),
        ("POST", r"/trips/(\d+)/restore", lambda caller, body, query, trip_id: office.restore_trip(caller, trip_id)),
        ("POST", r"/trips/(\d+)/reopen", lambda caller, body, query, trip_id: office.reopen_costs(caller, trip_id)),
    ]
    routes += [r for r in cabin_routes(office) if r[1] != r"/trips/(\d+)/rooms"]
    routes.insert(13, ("PUT", r"/trips/(\d+)/rooms", lambda caller, body, query, trip_id: _set_rooms(office, caller, trip_id, body)))
    routes += MealDesk(office).routes()
    routes += PackDesk(office).routes()
    if getattr(office.server, "legacy_api", False):
        routes += _v1_routes(office)
    routes.append(("GET", r"/export", lambda caller, body, query: office.export(caller)))
    routes.append(("GET", r"/log", lambda caller, body, query: office.read_log(caller)))
    routes.append(("GET", r"/mail/failures", lambda caller, body, query: office.mail_failures(caller)))
    return [(method, re.compile(pattern + r"/?"), handler) for method, pattern, handler in routes]


def _v1_routes(office: ClubOffice) -> list[tuple[str, str, Callable]]:
    """The old app's calls, still used by the club's printed-sheet tool."""
    def trip_sheet(caller, body, query, trip_id):
        with office._work() as places:
            office._organiser(places, caller)
            trip = office._trip(trip_id)
            rows = []
            for booking in trip.going:
                member = office.record.member(booking.member_id)
                rows.append({"name": member.name if member else "Former member",
                             "phone": member.phone if member else "",
                             "guest": booking.guest_name or ""})
            return {"title": trip.title, "rows": rows, "free": trip.free_places()}

    def member_list(caller, body, query):
        with office._work() as places:
            office._organiser(places, caller)
            return {"members": [{"id": m.id, "name": m.name, "email": m.email, "organiser": m.organiser}
                                for m in office.record.members.values() if m.active]}

    def join(caller, body, query, trip_id):
        status, reply = 200, _sign_up(office, caller, trip_id, body)
        if reply.get("status") == "waiting":
            status = 202
        return status, reply

    return [
        ("GET", r"/v1/trips/(\d+)/sheet", trip_sheet),
        ("GET", r"/v1/members", member_list),
        ("POST", r"/v1/trips/(\d+)/join", join),
        ("POST", r"/v1/trips/(\d+)/leave", lambda caller, body, query, trip_id: _drop_out(office, caller, trip_id, body)),
    ]


def _category(query: dict) -> object:
    """`?category=` as given, or "" when the query does not have it."""
    values = query.get("category")
    return values[-1] if values else ""


def _list_trips(office: ClubOffice, caller: Caller, query: dict) -> dict:
    """Trips still to come, soonest first; `?past=1` adds the ones that have started."""
    return office.list_trips(caller, _wants_past(query))


def _acting_for(office: ClubOffice, asker, body: dict):
    """Organisers can book for anyone; members only for themselves."""
    wanted = body.get("member_id")
    if wanted is None or wanted == asker.id:
        return asker, False
    if type(wanted) is not int:
        raise Refusal(400, "The member must be given by their member number.", "member_id_bad")
    if not asker.organiser:
        raise Refusal(403, "You can only sign yourself up or drop yourself out.", "not_your_booking")
    found = office.record.members.get(wanted)
    if not found or not found.active:
        raise Refusal(404, "We could not find that member.", "member_not_found")
    return found, True


def _sign_up(office: ClubOffice, caller: Caller, trip_id: int, body: dict) -> dict:
    from . import checks
    with office._work() as places:
        asker = office._member_or_guest(places, caller)
        member, for_someone_else = _acting_for(office, asker, body)
        guest_name = checks.text(body, "guest_name", "guest's name", required=False) or None
        guest_diet = checks.guest_diet(body, office.settings.meals.known_diets())
        guest_allergies = checks.guest_allergies(body)
        trip = office._trip(trip_id)
        reply = places.sign_up(trip, member, guest_name, for_someone_else, guest_diet, guest_allergies)
        if for_someone_else:
            office._log(places, asker, "signed up a member", member=member, trip=trip)
        return reply


def _drop_out(office: ClubOffice, caller: Caller, trip_id: int, body: dict) -> dict:
    with office._work() as places:
        asker = office._member_or_guest(places, caller)
        member, for_someone_else = _acting_for(office, asker, body)
        trip = office._trip(trip_id)
        booking = trip.booking_of(member.id)
        ahead = []
        if booking in trip.going:
            ahead = [b.member_id for b in trip.going[:trip.going.index(booking)]]
        refund_due = any(b.member_id == member.id for b in trip.going) and places.in_claim_window(trip)
        heads = booking.seats if booking else 1
        reply = places.drop_out(trip, member, for_someone_else)
        if refund_due:  # late drop-outs keep sharing the costs (see TripBudget)
            office._budget(places).note_late_drop(trip, member.id, heads, ahead)
        if for_someone_else:
            office._log(places, asker, "dropped out a member", member=member, trip=trip)
        return reply


def _set_rooms(office: ClubOffice, caller: Caller, trip_id: int, body: dict) -> dict:
    from .records import Hut
    with office._work() as places:
        organiser = office._organiser(places, caller)
        trip = office._trip(trip_id)
        from .cabin_desk import _merge_rooms
        rooms = _merge_rooms(body)
        if trip.hut is None:
            trip.hut = Hut()
        trip.hut.rooms = rooms
        office._log(places, organiser, "set the rooms of a trip", trip=trip)
        return {}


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
        # X-Member-Email is only read when the session header is missing.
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
