"""JSON over HTTP: reads a request, calls the club office, writes the reply. No club rules here."""

from __future__ import annotations

import json
import re
import sys
import traceback
from datetime import timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Callable
from urllib.parse import parse_qs, urlsplit

from . import audit, checks
from .audit import Entry
from .clock import write_time
from .inventory import stock_routes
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
        ("DELETE", r"/members/(\d+)", lambda caller, body, query, member_id: office.remove_member(caller, member_id)),
        ("POST", r"/trips", lambda caller, body, query: (201, office.create_trip(caller, body))),
        ("GET", r"/trips", lambda caller, body, query: _page(office, caller, _wants_past(query))),
        ("GET", r"/trips/(\d+)", lambda caller, body, query, trip_id: _sheet(office, caller, trip_id)),
        ("PATCH", r"/trips/(\d+)", lambda caller, body, query, trip_id: _apply(office, caller, trip_id, body)),
        ("POST", r"/trips/(\d+)/cancel", lambda caller, body, query, trip_id: office.cancel_trip(caller, trip_id)),
        ("POST", r"/trips/(\d+)/signup", lambda caller, body, query, trip_id: _stamp(office, caller, trip_id, body)),
        ("POST", r"/trips/(\d+)/dropout", lambda caller, body, query, trip_id: _unstamp(office, caller, trip_id, body)),
        ("POST", r"/trips/(\d+)/accept", lambda caller, body, query, trip_id: office.accept(caller, trip_id)),
        ("POST", r"/trips/(\d+)/costs", lambda caller, body, query, trip_id: (201, office.add_cost(caller, trip_id, body))),
        ("GET", r"/trips/(\d+)/costs", lambda caller, body, query, trip_id: office.list_costs(caller, trip_id)),
        ("GET", r"/trips/(\d+)/costs/log", lambda caller, body, query, trip_id: office.read_cost_log(caller, trip_id)),
        ("PATCH", r"/trips/(\d+)/costs/(\d+)", lambda caller, body, query, trip_id, cost_id: office.change_cost(caller, trip_id, cost_id, body)),
        ("DELETE", r"/trips/(\d+)/costs/(\d+)", lambda caller, body, query, trip_id, cost_id: office.delete_cost(caller, trip_id, cost_id)),
        ("GET", r"/trips/(\d+)/settlement", lambda caller, body, query, trip_id: office.settlement(caller, trip_id)),
        ("POST", r"/trips/(\d+)/settle", lambda caller, body, query, trip_id: office.settle_costs(caller, trip_id)),
        ("POST", r"/trips/(\d+)/reopen", lambda caller, body, query, trip_id: office.reopen_costs(caller, trip_id)),
    ]
    routes += stock_routes(office)
    routes += MealDesk(office).routes()
    routes.append(("GET", r"/export", lambda caller, body, query: _dump(office, caller)))
    routes.append(("GET", r"/log", lambda caller, body, query: office.read_log(caller)))
    routes.append(("GET", r"/mail/failures", lambda caller, body, query: office.mail_failures(caller)))
    return [(method, re.compile(pattern + r"/?"), handler) for method, pattern, handler in routes]


# ----- pages --------------------------------------------------------------------------------------

def _page(office: ClubOffice, caller: Caller, past: bool) -> dict:
    with office._work() as book:
        viewer = office._who(book, caller)
        rows = []
        for trip in sorted(office.record.trips.values(), key=lambda one: (one.starts_at, one.id)):
            if trip.starts_at <= book.now and not past:
                continue
            taken, me = 0, {"status": "none"}
            for item in trip.going:
                taken += 2 if item.guest_name else 1
                if item.member_id == viewer.id:
                    me = {"status": "going"}
            if me["status"] == "none":
                for number, item in enumerate(trip.waiting, 1):
                    if item.member_id != viewer.id:
                        continue
                    me = {"status": "waiting", "position": number}
                    offer = trip.offer
                    if offer and not trip.cancelled and book.now < trip.starts_at and taken < trip.places:
                        if (offer.kind == "held" and offer.holder == viewer.id) or (
                                offer.kind == "open" and viewer.id in offer.sent_to):
                            me = {"status": "offered"}
                    break
            rows.append({"id": trip.id, "title": trip.title, "starts_at": write_time(trip.starts_at),
                         "places": trip.places, "places_taken": taken, "cancelled": trip.cancelled,
                         "contacts": list(trip.contacts), "me": me})
        return {"trips": rows}


def _sheet(office: ClubOffice, caller: Caller, trip_id: int) -> dict:
    with office._work() as book:
        viewer = office._who(book, caller)
        trip = office._trip(trip_id)
        guests = [item.guest_name for item in trip.going if item.guest_name]
        view = {"id": trip.id, "title": trip.title, "starts_at": write_time(trip.starts_at), "places": trip.places,
                "places_taken": len(trip.going) + len(guests), "cancelled": trip.cancelled,
                "contacts": list(trip.contacts), "me": book.summary_line(trip, viewer.id)}
        members = office.record.members
        if viewer.organiser:
            for key, people in (("going", trip.going), ("waiting", trip.waiting)):
                view[key] = []
                for item in people:
                    person = members.get(item.member_id)
                    view[key].append({"member_id": item.member_id,
                                      "name": person.name if person else "Former member",
                                      "phone": person.phone if person else "",
                                      "guest_name": item.guest_name})
        elif viewer.id in [item.member_id for item in trip.going]:
            view["going"] = []
            for item in trip.going:
                name = members[item.member_id].name if item.member_id in members else "Former member"
                name = name.strip()
                last = name[-len(name.split()[-1]):] if name else ""
                if last != name:
                    name = "{} {}.".format(name.split()[0], last[0])
                view["going"].append({"name": name})
        return view


def _apply(office: ClubOffice, caller: Caller, trip_id: int, body: dict) -> dict:
    with office._work() as book:
        organiser = office._organiser(book, caller)
        trip = office._trip(trip_id)
        title = office._title(body, required=False)
        starts_at = checks.time(body, "starts_at", "start time", required=False)
        places = checks.whole_number(body, "places", "number of places", required=False)
        contacts = checks.member_ids(body, "contacts", "trip contacts")
        for member_id in contacts or []:
            person = office.record.members.get(member_id)
            if person is not None and person.active and person.organiser:
                continue
            raise bad_request("Each trip contact must be one of the club's organisers.", "contact_not_organiser")
        changed = False
        if title is not None:
            changed, trip.title = title != trip.title, title
        if starts_at is not None:
            changed, trip.starts_at = changed or starts_at != trip.starts_at, starts_at
        if contacts is not None:
            trip.contacts = contacts
        if changed:
            for item in [*trip.going, *trip.waiting]:
                book.rows.append(Entry(audit.CHANGED, item.member_id, trip.id))
        if places is not None:
            book.set_label(trip, places)
        book.refresh_totals(trip)
        office._log(book, organiser, "changed a trip", trip=trip)
        return {}


def _stamp(office: ClubOffice, caller: Caller, trip_id: int, body: dict) -> dict:
    with office._work() as book:
        asker = office._who(book, caller)
        member, other = office._member_acted_for(asker, body)
        guest_name = checks.text(body, "guest_name", "guest's name", required=False) or None
        trip = office._trip(trip_id)
        if trip.cancelled:
            raise Refusal(409, "This trip has been cancelled, so nobody can join it.", "trip_cancelled")
        if guest_name and office.settings.guest_limit < 1:
            raise bad_request("This club does not take guests on its trips.", "guests_not_allowed")
        reply = book.update_entry(trip, member, guest_name, other)
        if other:
            office._log(book, asker, "signed up a member", member=member, trip=trip)
        return reply


def _unstamp(office: ClubOffice, caller: Caller, trip_id: int, body: dict) -> dict:
    with office._work() as book:
        asker = office._who(book, caller)
        member, other = office._member_acted_for(asker, body)
        trip = office._trip(trip_id)
        ahead, heads = [], 0
        for item in trip.going:
            if item.member_id == member.id:
                heads = 2 if item.guest_name else 1
                break
            ahead.append(item.member_id)
        left = trip.starts_at - book.now
        late = heads > 0 and timedelta(0) < left <= timedelta(hours=office.settings.late_window_hours)
        reply = book.close_entry(trip, member, other)
        if late:
            office._timetable(book).mark_paid(trip, member.id, heads, ahead)
        if other:
            office._log(book, asker, "dropped out a member", member=member, trip=trip)
        return reply


def _dump(office: ClubOffice, caller: Caller) -> dict:
    from .settings import REPORT_COLUMNS

    def row(sort: str, thing: object) -> dict:
        found = {}
        for column in REPORT_COLUMNS[sort].split():
            value = getattr(thing, column)
            if column in ("going", "waiting"):
                value = [row("c", item) for item in value]
            elif column == "costs":
                value = [row("d", item) for item in value]
            elif column == "starts_at":
                value = write_time(value)
            elif column in ("offer", "hut"):
                value = value.to_dict() if value else None
            elif column in ("contacts", "reminded", "log"):
                value = list(value)
            found[column] = value
        return found

    with office._work() as book:
        office._organiser(book, caller)
        club = office.record
        return {
            "exported_at": write_time(book.now),
            "members": [row("a", person) for person in club.members.values()],
            "trips": [row("b", trip) for trip in club.trips.values()],
            "log": list(club.log),
            "mail_failures": list(club.mail_failures),
            "old_waiting_positions": dict(club.old_waiting_positions),
            "meal_plans": {str(key): plan.to_dict() for key, plan in club.meal_plans.items()},
            "diets": {str(key): {"diet": diet.diet, "allergies": list(diet.allergies), "notes": diet.notes}
                      for key, diet in club.diets.items()},
            "ledgers": {str(key): row("e", sheet) for key, sheet in club.ledgers.items()},
        }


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
