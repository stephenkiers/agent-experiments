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
from .clock import last_day, local_start, read_time, trip_date, write_time
from . import meal_input
from .core import cutoff_for
from .inventory import Inventory, stock_routes
from . import leaders, polls, mailbox, away, board, kept, kitback, closing, deletion, find, fund, gift, group, menu, missing
from . import accounts, deposits, duties, feedback, forget, history, merge, note, watch, questions, register, waiting
from .lifts import Lifts
from .meal_records import TripMeals
from .meal_desk import MealDesk
from .office import Caller, ClubOffice
from .records import Trip
from .refusals import Refusal, bad_request

NOT_HERE = Refusal(404, "There is nothing at this address.", "not_found")


def _routes(office: ClubOffice) -> list[tuple[str, str, Callable]]:
    """(method, path pattern, handler(caller, body, query, *ids)) for every call the club answers."""
    routes = [
        ("GET", r"/health", lambda caller, body, query: {"status": "ready"}),
        ("POST", r"/login/request", lambda caller, body, query: office.ask_for_link(body)),
        ("POST", r"/login", lambda caller, body, query: office.log_in(body)),
        ("GET", r"/rates", lambda caller, body, query: office.rates(caller)),
        ("GET", r"/stats", lambda caller, body, query: office.stats(caller)),
        ("POST", r"/members", lambda caller, body, query: (201, office.add_member(caller, body))),
        ("PATCH", r"/members/(\d+)", lambda caller, body, query, member_id: office.change_member(caller, member_id, body)),
        ("DELETE", r"/members/(\d+)", lambda caller, body, query, member_id: office.remove_member(caller, member_id)),
        ("GET", r"/me/trips", lambda caller, body, query: _mine(office, caller, query)),
        ("PUT", r"/me/emergency", lambda caller, body, query: office.set_emergency(caller, body)),
        ("DELETE", r"/me/emergency", lambda caller, body, query: office.clear_emergency(caller)),
        ("PUT", r"/members/(\d+)/emergency",
         lambda caller, body, query, member_id: office.set_emergency(caller, body, member_id)),
        ("DELETE", r"/members/(\d+)/emergency",
         lambda caller, body, query, member_id: office.clear_emergency(caller, member_id)),
        ("POST", r"/trips/(\d+)/messages",
         lambda caller, body, query, trip_id: (201, office.send_message(caller, trip_id, body))),
        ("GET", r"/trips/(\d+)/messages", lambda caller, body, query, trip_id: office.read_messages(caller, trip_id)),
        ("POST", r"/trips/(\d+)/kit/take", lambda caller, body, query, trip_id: office.take_kit(caller, trip_id, body)),
        ("GET", r"/trips/(\d+)/kit", lambda caller, body, query, trip_id: office.list_kit(caller, trip_id)),
        ("GET", r"/trips/(\d+)/emergency", lambda caller, body, query, trip_id: office.trip_emergency(caller, trip_id)),
        ("GET", r"/me", lambda caller, body, query: office.me(caller)),
        ("PATCH", r"/me", lambda caller, body, query: office.change_me(caller, body)),
        ("POST", r"/trips", lambda caller, body, query: (201, office.create_trip(caller, body))),
        ("POST", r"/trips/(\d+)/copy", lambda caller, body, query, trip_id: (201, office.copy_trip(caller, trip_id, body))),
        ("GET", r"/trips", lambda caller, body, query: _page(office, caller, _wants_past(query), query)),
        ("GET", r"/trips/(\d+)", lambda caller, body, query, trip_id: _sheet(office, caller, trip_id)),
        ("PATCH", r"/trips/(\d+)", lambda caller, body, query, trip_id: _apply(office, caller, trip_id, body)),
        ("PUT", r"/trips/(\d+)/leader", lambda caller, body, query, trip_id: office.set_leader(caller, trip_id, body)),
        ("GET", r"/trips/(\d+)/sheet", lambda caller, body, query, trip_id: office.trip_sheet(caller, trip_id)),
        ("POST", r"/trips/(\d+)/restore", lambda caller, body, query, trip_id: office.restore_trip(caller, trip_id)),
        ("POST", r"/trips/(\d+)/cancel", lambda caller, body, query, trip_id: office.cancel_trip(caller, trip_id, body)),
        ("POST", r"/trips/(\d+)/signup", lambda caller, body, query, trip_id: _stamp(office, caller, trip_id, body)),
        ("POST", r"/trips/(\d+)/transfer", lambda caller, body, query, trip_id: _transfer(office, caller, trip_id, body)),
        ("POST", r"/trips/(\d+)/guest/remove", lambda caller, body, query, trip_id: _guest_off(office, caller, trip_id, body)),
        ("POST", r"/trips/(\d+)/dropout", lambda caller, body, query, trip_id: _unstamp(office, caller, trip_id, body)),
        ("POST", r"/trips/(\d+)/accept", lambda caller, body, query, trip_id: office.accept(caller, trip_id)),
        ("POST", r"/trips/(\d+)/costs", lambda caller, body, query, trip_id: (201, office.add_cost(caller, trip_id, body))),
        ("GET", r"/trips/(\d+)/costs", lambda caller, body, query, trip_id: office.list_costs(caller, trip_id, query)),
        ("GET", r"/trips/(\d+)/costs/log", lambda caller, body, query, trip_id: office.read_cost_log(caller, trip_id)),
        ("PATCH", r"/trips/(\d+)/costs/(\d+)", lambda caller, body, query, trip_id, cost_id: office.change_cost(caller, trip_id, cost_id, body)),
        ("DELETE", r"/trips/(\d+)/costs/(\d+)", lambda caller, body, query, trip_id, cost_id: office.delete_cost(caller, trip_id, cost_id)),
        ("GET", r"/trips/(\d+)/settlement", lambda caller, body, query, trip_id: office.settlement(caller, trip_id)),
        ("POST", r"/trips/(\d+)/settle", lambda caller, body, query, trip_id: office.settle_costs(caller, trip_id, body)),
        ("POST", r"/trips/(\d+)/settlement/paid", lambda caller, body, query, trip_id: office.mark_paid(caller, trip_id, body)),
        ("POST", r"/trips/(\d+)/reopen", lambda caller, body, query, trip_id: office.reopen_costs(caller, trip_id)),
    ]
    routes += stock_routes(office)
    routes += Lifts(office).routes()
    routes += questions.routes(office)
    routes += deposits.routes(office)
    routes += register.routes(office)
    routes += history.routes(office)
    routes += waiting.routes(office)
    routes += group.routes(office)
    routes += closing.routes(office)
    routes += fund.routes(office)
    routes += missing.routes(office)
    routes += menu.routes(office)
    routes += away.routes(office)
    routes += gift.routes(office)
    routes += merge.routes(office)
    routes += forget.routes(office)
    routes += watch.routes(office)
    routes += deletion.routes(office)
    routes += board.routes(office)
    routes += kitback.routes(office)
    routes += leaders.routes(office)
    routes += kept.routes(office)
    routes += mailbox.routes(office)
    routes += polls.routes(office)
    routes += note.routes(office)
    routes += feedback.routes(office)
    routes += duties.routes(office)
    routes += accounts.routes(office)
    meals = MealDesk(office)
    routes += meals.routes()
    routes.append(("GET", r"/trips/(\d+)/pack", lambda caller, body, query, trip_id: _pack(office, meals, caller, trip_id)))
    routes.append(("GET", r"/export", lambda caller, body, query: _dump(office, caller)))
    routes.append(("GET", r"/log", lambda caller, body, query: office.read_log(caller, query)))
    routes.append(("GET", r"/mail/failures", lambda caller, body, query: office.mail_failures(caller)))
    return [(method, re.compile(pattern + r"/?"), handler) for method, pattern, handler in routes]


# ----- pages --------------------------------------------------------------------------------------

def _closes(moment) -> str | None:
    return write_time(moment) if moment is not None else None


def _leader_name(office: ClubOffice, trip, viewer) -> str | None:
    leader = office.record.member(trip.leader_id) if trip.leader_id is not None else None
    return leader.shown_to(viewer) if leader is not None else None


def _head(office: ClubOffice, book, trip, viewer) -> dict:
    """What every view of a trip starts from; a new field of a trip is added here."""
    return {"id": trip.id, "title": trip.title, "starts_at": write_time(trip.starts_at),
            "places": trip.places, "places_taken": trip.places_taken(), "people_going": trip.people_going(),
            "leader_extra": trip.leader_extra, "places_kept": trip.places_kept,
            "places_free": trip.free_places(), "cancelled": trip.cancelled,
            "contacts": list(trip.contacts), "meeting_point": trip.meeting_point,
            "reserve_limit": trip.reserve_limit, "grade": trip.grade, "distance_km": trip.distance_km,
            "kit": [{"name": item["name"], "count": item["count"], "free": trip.kit_free(item)} for item in trip.kit],
            "deposit_pence": trip.deposit_pence, "budget_pence": trip.budget_pence,
            "timezone": trip.timezone,
            "local_start": local_start(trip, viewer, office.settings.zone),
            "signups_closed": trip.signups_closed,
            "closed_reason": trip.closed_reason if trip.signups_closed else None, "deposit_by": trip.deposit_by, "needs_at_least": trip.needs_at_least,
            "days": trip.days, "last_day": last_day(trip, viewer, office.settings.zone),
            "decide_by": trip.decide_by, "series": trip.series, "needs_trips": trip.needs_trips,
            "needs_trips_grade": trip.needs_trips_grade, "walks_missing": history.missing(office, book, trip, viewer), "cancel_if_short": trip.cancel_if_short, "short_by": trip.short_by(), "questions": questions.shown(trip), "answers_by": trip.answers_by,
            "leader_id": trip.leader_id, "leader_name": _leader_name(office, trip, viewer),
            "me": book.summary_line(trip, viewer.id),
            "signup_closes_at": _closes(book.signup_closes_at(trip, viewer)),
            "opens_on": trip.opens_on, "signup_opens_at": _closes(book.signup_opens_at(trip, viewer)),
            "watching": viewer.id in trip.watchers,
            "away": book.away_for(trip, viewer.id) is not None,
            "offered_by": gift.offered_by(office, trip, viewer)}


def _page(office: ClubOffice, caller: Caller, past: bool, query: dict | None = None) -> dict:
    with office._work() as book:
        viewer = office._who(book, caller)
        wanted = ((query or {}).get("grade") or [None])[0]
        if wanted is not None and wanted not in checks.GRADES:
            raise bad_request("The grade to list must be easy, moderate or hard.", "grade_bad")
        series = ((query or {}).get("series") or [None])[0]
        for_me = ((query or {}).get("for_me") or [""])[0].lower() in ("1", "true", "yes")
        if series is not None:
            if not re.fullmatch(r"\d+", series):
                raise bad_request("The series to list must be a trip number.", "series_bad")
            series = int(series)
        asked = find.Asked(office, query or {})
        rows = []
        more = False
        for trip in sorted(office.record.trips.values(), key=lambda one: (one.starts_at, one.id)):
            if trip.starts_at <= book.now and not past:
                continue
            if not asked.meets(office, trip, viewer):
                continue
            if series is not None and trip.series != series:
                continue
            if for_me and trip.lookup(viewer.id) is None and history.missing(office, book, trip, viewer):
                continue
            if for_me and trip.lookup(viewer.id) is None and book.away_for(trip, viewer.id):
                continue
            if wanted is not None and trip.grade != wanted:
                continue
            if asked.free and not find.would_go_at_once(office, book, trip, viewer):
                continue
            if asked.limit is not None and len(rows) == asked.limit:
                more = True
                break
            rows.append(_head(office, book, trip, viewer))
        return {"trips": rows} if asked.limit is None else {"trips": rows, "more": more}


def _mine(office: ClubOffice, caller: Caller, query: dict | None = None) -> dict:
    """The trips the caller is booked on, going, offered a place or waiting, that are still to come."""
    with office._work() as book:
        viewer = office._who(book, caller)
        wanted = (query or {}).get("date")
        only = meal_input.day(wanted[0], "date to list") if wanted else None
        if wanted and only is None:
            raise bad_request("The date to list must be a real day written like 2027-05-01.", "date_bad")
        rows = []
        for trip in sorted(office.record.trips.values(), key=lambda one: (one.starts_at, one.id)):
            if trip.cancelled or trip.has_started(book.now):
                continue
            me = book.summary_line(trip, viewer.id)
            if me["status"] == "none":
                continue
            day = trip_date(trip, viewer, office.settings.zone).isoformat()
            last = last_day(trip, viewer, office.settings.zone)
            if only is not None and not day <= only <= last:
                continue
            room = Inventory(office).own_room(trip, viewer)["room"] if me["status"] == "going" else None
            row = {"id": trip.id, "title": trip.title, "starts_at": write_time(trip.starts_at),
                   "meeting_point": trip.meeting_point, "status": me["status"], "date": day, "room": room,
                   "days": trip.days, "last_day": last, "away": book.away_for(trip, viewer.id) is not None,
                   "grade": trip.grade, "distance_km": trip.distance_km,
                   "bed": trip.lookup(viewer.id).bed,
                   "deposit_missing_pence": deposits.missing(trip, viewer.id), "short_by": trip.short_by()}
            if me["status"] != "going":
                row["position"] = 1 + [item.member_id for item in trip.waiting].index(viewer.id)
            rows.append(row)
        return {"trips": rows}


def _pack(office: ClubOffice, meals: MealDesk, caller: Caller, trip_id: int) -> dict:
    """The caller's room, meals and money for one trip, on one page."""
    with office._work() as book:
        viewer = office._who(book, caller)
        trip = office._trip(trip_id)
        if not trip.is_going(viewer.id):
            raise Refusal(403, "Only someone going on this trip can see its pack.", "not_going")
        room = Inventory(office).own_room(trip, viewer)
        reply = {"title": trip.title, "starts_at": write_time(trip.starts_at), "meeting_point": trip.meeting_point,
                 "room": room["room"], "mates": room["mates"]}
        wanted = [meal for meal in (book.record.meal_plans.get(trip.id) or TripMeals()).meals]
        wanted.sort(key=lambda meal: (meal.date is None, meal.date or ""))
        reply["meals"] = []
        for meal in wanted:
            seen = meals._view(book, trip, meal, viewer)
            reply["meals"].append({"id": meal.id, "name": meal.name, "kind": meal.kind, "date": meal.date,
                                   "eating": seen["eating"], "cook_name": seen["cook_name"]})
        figures = office._timetable(book).overview(trip, viewer)
        own = next((line for line in figures["shares"] if line["member_id"] == viewer.id), None) or {}
        reply.update(owes_pence=own.get("owes_pence", 0), paid_pence=own.get("paid_pence", 0),
                     balance_pence=own.get("balance_pence", 0), pays=[], gets=[])
        record = office.record

        def name_of(member_id: int) -> str:
            person = record.member(member_id)
            return person.shown_to(viewer) if person is not None else "Former member"
        for line in figures["payments"]:
            if line["from"] == viewer.id:
                reply["pays"].append({"to_name": name_of(line["to"]), "amount_pence": line["amount_pence"],
                                      **_part_paid(line)})
            elif line["to"] == viewer.id:
                reply["gets"].append({"from_name": name_of(line["from"]), "amount_pence": line["amount_pence"],
                                      **_part_paid(line)})
        return reply


def _part_paid(line: dict) -> dict:
    """In the pack, a payment with a part paid also says what is left; one with nothing paid is as it was."""
    return {"left_pence": line["left_pence"]} if line["paid_so_far_pence"] else {}


def _sheet(office: ClubOffice, caller: Caller, trip_id: int) -> dict:
    with office._work() as book:
        viewer = office._who(book, caller)
        trip = office._trip(trip_id)
        view = _head(office, book, trip, viewer)
        members = office.record.members
        if viewer.organiser:
            for key, people in (("going", trip.going), ("waiting", trip.waiting)):
                view[key] = []
                for item in people:
                    person = members.get(item.member_id)
                    view[key].append({"member_id": item.member_id,
                                      "name": person.name if person else "Former member",
                                      "phone": person.phone if person else "",
                                      "guest_name": item.guest_name, "guests": item.names,
                                      "guest_details": item.details, "guest_diet": item.guest_diet,
                                      "guest_allergies": list(item.guest_allergies), "bed": item.bed,
                                      **({"reminder_at": write_time(cutoff_for(trip, book, person))}
                                         if key == "going" else {})})
        elif trip.is_going(viewer.id):
            view["going"] = [{"name": members[item.member_id].short_name if item.member_id in members
                              else "Former member"} for item in trip.going]
        return view


def _apply(office: ClubOffice, caller: Caller, trip_id: int, body: dict) -> dict:
    with office._work() as book:
        organiser = office._organiser(book, caller)
        trip = office._trip(trip_id)
        title = office._title(body, required=False)
        starts_at = checks.time(body, "starts_at", "start time", required=False)
        zone_name = checks.timezone(body) if "timezone" in body else checks.MISSING
        places = checks.whole_number(body, "places", "number of places", required=False)
        kept = checks.whole_number(body, "places_kept", "number of places to keep back", required=False)
        if places is not None or kept is not None:
            if (kept if kept is not None else trip.places_kept) > (places if places is not None else trip.places):
                raise bad_request("The places kept back cannot be more than the trip's places.", "places_kept_bad")
        contacts = checks.member_ids(body, "contacts", "trip contacts")
        meeting_point = checks.meeting_point(body)
        reserve_limit = checks.reserve_limit(body)
        grade, distance = checks.grade(body), checks.distance_km(body)
        asked = questions.read(body, {q["id"] for q in trip.questions})
        by = questions.answers_by(body)
        deposit = office._deposit(book, body)
        by_day = checks.deposit_by(body)
        opens = checks.opens_on(body)
        budget = office._budget(book, body)
        walks_needed = checks.whole_number(body, "needs_trips", "number of walks needed", required=False)
        walks_grade = checks.needs_trips_grade(body)
        length = checks.days(body)
        new_duties = checks.duties(body)
        needs, decide, cancel_short = checks.needs_at_least(body), checks.decide_by(body), checks.cancel_if_short(body)
        extra = checks.leader_extra(body)
        kit = checks.kit(body)
        if kit is not checks.MISSING:
            for item in trip.kit:
                key = Trip.kit_key(item["name"])
                taken = trip.kit_taken_of(key)
                kept = next((one for one in kit if Trip.kit_key(one["name"]) == key), None)
                if taken and kept is None:
                    raise Refusal(409, f"Somebody has taken {item['name']}, so it cannot be dropped from the kit.",
                                  "kit_taken")
                if kept is not None and kept["count"] < taken:
                    raise Refusal(409, f"People have taken {taken} of {item['name']}, so there cannot be fewer.",
                                  "kit_taken")
        for member_id in contacts or []:
            person = office.record.members.get(member_id)
            if person is not None and person.active and person.organiser:
                continue
            raise bad_request("Each trip contact must be one of the club's organisers.", "contact_not_organiser")
        changed = False
        if title is not None:
            changed, trip.title = title != trip.title, title
        if starts_at is not None:
            for car in trip.cars:  # every car leaves as much later (or earlier) as the trip moved
                car["leaves_at"] = write_time(read_time(car["leaves_at"]) + (starts_at - trip.starts_at))
            changed, trip.starts_at = changed or starts_at != trip.starts_at, starts_at
        if contacts is not None:
            trip.contacts = contacts
        if meeting_point is not None:
            trip.meeting_point = meeting_point
        if reserve_limit is not checks.MISSING:
            trip.reserve_limit = reserve_limit
        if kit is not checks.MISSING:
            trip.kit = kit
            trip.kit_taken = {m: {k: n for k, n in items.items() if k in {Trip.kit_key(i["name"]) for i in kit}}
                              for m, items in trip.kit_taken.items()}
        if asked is not questions.MISSING:
            questions.install(trip, asked)
        if by is not questions.MISSING:
            trip.answers_by = by
        if deposit is not checks.MISSING:
            trip.deposit_pence = deposit
        if by_day is not checks.MISSING:
            if by_day != trip.deposit_by:
                trip.deposit_told = []   # a new last day starts afresh
            trip.deposit_by = by_day
        if needs is not checks.MISSING:
            trip.needs_at_least = needs
        if decide is not checks.MISSING:
            if decide != trip.decide_by:
                trip.decided = False   # a new day starts afresh
            trip.decide_by = decide
        if cancel_short is not checks.MISSING:
            trip.cancel_if_short = cancel_short
        if extra is not checks.MISSING:
            trip.leader_extra = extra
        if opens is not checks.MISSING:
            trip.opens_on = opens
        if zone_name is not checks.MISSING:
            trip.timezone = zone_name
        if budget is not checks.MISSING:
            trip.budget_pence = budget
        if length is not checks.MISSING:
            trip.days = length
        if new_duties is not checks.MISSING:
            duties.replace(office, book, trip, new_duties)
        if walks_needed is not None:
            trip.needs_trips = walks_needed
        if walks_grade is not checks.MISSING:
            trip.needs_trips_grade = walks_grade
        if grade is not checks.MISSING:
            trip.grade = grade
        if distance is not checks.MISSING:
            trip.distance_km = distance
        if changed:
            for item in [*trip.going, *trip.waiting]:
                book.rows.append(Entry(audit.CHANGED, item.member_id, trip.id))
        if kept is not None:
            trip.places_kept = kept
        if places is not None:
            book.set_label(trip, places)
        book.refresh_totals(trip)
        office._log(book, organiser, "changed a trip", trip=trip)
        return {}


def _stamp(office: ClubOffice, caller: Caller, trip_id: int, body: dict) -> dict:
    with office._work() as book:
        asker = office._who(book, caller)
        member, other = office._member_acted_for(asker, body)
        guest_name, guest_details, bed_said = group.guest_fields(office, body)
        bed = bed_said
        trip = office._trip(trip_id)
        if "use_kept" in body and not asker.organiser:
            raise Refusal(403, "Only an organiser may use the places kept back.", "organiser_only")
        use_kept = body.get("use_kept", False)
        if not isinstance(use_kept, bool):
            raise bad_request("Whether to use kept places must be true or false.", "use_kept_bad")
        if trip.cancelled:
            raise Refusal(409, "This trip has been cancelled, so nobody can join it.", "trip_cancelled")
        if guest_name and office.settings.guest_limit < 1:
            raise bad_request("This club does not take guests on its trips.", "guests_not_allowed")
        if (office.settings.emergency_required and not other and member.emergency is None
                and trip.lookup(member.id) is None):
            raise Refusal(409, "Please give an emergency contact before you sign up for a trip.",
                          "emergency_required")
        if trip.lookup(member.id) is None and not asker.organiser:
            lacking = history.missing(office, book, trip, member)
            if lacking:
                have = history.walks(office, book, member, trip.needs_trips_grade)
                kind = f" {trip.needs_trips_grade}" if trip.needs_trips_grade else ""
                raise Refusal(409, f"This trip needs {trip.needs_trips}{kind} walks and you have done {have}.",
                              "walks_missing")
        reply = book.update_entry(trip, member, guest_name, other, guest_details, bed_said, use_kept)
        if other or (use_kept and reply.get("used_kept")):
            if other:
                office._log(book, asker, "signed up a member", member=member, trip=trip)
            else:
                office._did(book, asker, "used kept places", member=member, trip=trip)
        reply.pop("used_kept", None)
        return reply


def _guest_off(office: ClubOffice, caller: Caller, trip_id: int, body: dict) -> dict:
    with office._work() as book:
        asker = office._who(book, caller)
        member, other = office._member_acted_for(asker, body)
        trip = office._trip(trip_id)
        office._intend(book, asker, "took a guest off a member's booking" if other else "took a guest off",
                       member=member, trip=trip)
        said = body.get("name") if isinstance(body, dict) else None
        if said is not None and not isinstance(said, str):
            raise bad_request("The guest's name must be written as text.", "name_not_text")
        reply = book.remove_guest(trip, member, other, said)
        office._did(book, asker, "took a guest off a member's booking" if other else "took a guest off",
                    member=member, trip=trip)
        return reply


def _unstamp(office: ClubOffice, caller: Caller, trip_id: int, body: dict) -> dict:
    with office._work() as book:
        asker = office._who(book, caller)
        member, other = office._member_acted_for(asker, body)
        trip = office._trip(trip_id)
        ahead, heads = [], 0
        for item in trip.going:
            if item.member_id == member.id:
                heads = item.weight
                break
            ahead.append(item.member_id)
        left = trip.starts_at - book.now
        late = heads > 0 and timedelta(0) < left <= timedelta(hours=office.settings.late_window_hours)
        reply = book.close_entry(trip, member, other, keep=True)
        if late:
            office._timetable(book).mark_paid(trip, member.id, heads, ahead)
        if other:
            office._log(book, asker, "dropped out a member", member=member, trip=trip)
        return reply


def _transfer(office: ClubOffice, caller: Caller, trip_id: int, body: dict) -> dict:
    """Take the booking off this trip and sign the member up for another, in one go."""
    with office._work() as book:
        asker = office._who(book, caller)
        member, other = office._member_acted_for(asker, body)
        target_id = body.get("to")
        if isinstance(target_id, bool) or not isinstance(target_id, int):
            raise bad_request("Please give the number of the trip to move to.", "to_bad")
        if target_id == trip_id:
            raise bad_request("That is the same trip.", "to_same_trip")
        trip = office._trip(trip_id)
        target = office._trip(target_id)
        office._intend(book, asker, "moved a member to another trip" if other else "changed to another trip",
                       member=member, trip=target)
        found = trip.lookup(member.id)
        if found is None:
            raise Refusal(409, "There is no booking on this trip to move.", "not_booked")
        if target.lookup(member.id) is not None:
            raise Refusal(409, "There is already a booking on the other trip.", "already_booked")
        for one in (trip, target):
            if one.cancelled:
                raise Refusal(409, f"{one.title} has been cancelled, so nobody can move to or from it.",
                              "trip_cancelled")
            if one.has_started(book.now):
                raise Refusal(409, f"{one.title} has already started, so nobody can move to or from it.",
                              "trip_started")
        if office.settings.emergency_required and member.emergency is None:
            raise Refusal(409, "Please give an emergency contact before you sign up for a trip.",
                          "emergency_required")
        ahead, heads = [], 0
        if found in trip.going:
            for item in trip.going:
                if item.member_id == member.id:
                    heads = item.weight
                    break
                ahead.append(item.member_id)
        left = trip.starts_at - book.now
        late = heads > 0 and timedelta(0) < left <= timedelta(hours=office.settings.late_window_hours)
        first = len(book.rows)
        details = {"guests": [dict(g) for g in found.guests]} if found.guests else None
        book.leaving = trip.id
        try:
            reply = book.update_entry(target, member, found.guest_name, other, details, found.bed)
        finally:
            book.leaving = None
        book.close_entry(trip, member, other)
        book.rows[first:] = [row for row in book.rows[first:]
                             if not (row.member_id == member.id and row.kind in
                                     (audit.BOOKED, audit.PUT_ON_WAITING, audit.DROPPED))]
        if late:
            office._timetable(book).mark_paid(trip, member.id, heads, ahead)
        paid = trip.deposits.pop(member.id, None)
        if paid is not None:
            if member.id in target.deposits:
                trip.deposits[member.id] = paid
            else:
                target.deposits[member.id] = paid
        state = "going" if reply["status"] == "going" else f"number {reply['position']} on the waiting list"
        book.rows.append(Entry(audit.TRANSFERRED, member.id, target.id,
                               {"old_trip": trip.title, "state": state}))
        if other:
            office._did(book, asker, "moved a member to another trip", member=member, trip=target)
        else:
            office._did(book, asker, "changed to another trip", member=member, trip=target)
        return reply


def _dump(office: ClubOffice, caller: Caller) -> dict:
    """The export is everything the club keeps (`ClubRecord.to_dict`) and when it was made."""
    with office._work() as book:
        office._organiser(book, caller)
        return {"exported_at": write_time(book.now), **office.record.to_dict()}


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
