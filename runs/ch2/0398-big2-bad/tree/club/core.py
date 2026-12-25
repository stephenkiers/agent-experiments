"""Places, rooms, meals to watch, and the work that falls due at a set time.

- A free place goes at once to the first waiting booking that fits, so a single may go ahead of a
  pair. Whoever moves up is told.
- If one place is free and only pairs are waiting, it is held for the first pair to claim without
  their guest; unclaimed, it passes to the next.
- In the last hours before the start (`late_window_hours`), a free place is not given: everyone
  waiting is asked, and the first to accept gets it. The others hear it has gone.
- Nobody is ever removed from a trip by the rules.

Rooms: a trip may have a *hut*, which keeps the sorted plan (`assigned`), what each member was last
told (`told`), bunkmate requests, accessible needs, an organiser's pins and groups that must not be
separated. `settle_one` is called after every piece of work and does only what is forced or still undone:

- people already in a room stay there, unless their room is gone or too small, an organiser pins them,
  or someone with an accessible need needs their bed;
- new people are seated one by one in sign-up order: a pinned room first, then a group together,
  then beside a mutual request, then by the fill rule (`cabin_fill`: `in_order` or `spread`);
- nobody is taken off the trip for lack of a bed: they are left unplaced for an organiser to see;
- a booking with a guest needs two beds, in one room;
- precedence, strongest first: a group is never split; an organiser's placement beats an accessible
  need, a request and the fill rule; an accessible need beats a settled plan; a mutual request beats
  the fill rule.
"""

from __future__ import annotations

from datetime import datetime, timedelta

from . import audit
from . import meal_words as words
from .audit import Entry
from .cabin_records import Hut, Room
from .meal_records import TripMeals
from .records import FIRST_TO_ACCEPT, HELD_FOR_ONE, TOLD_FIRST, Booking, ClubRecord, Member, Offer, Trip
from .refusals import Refusal
from .settings import DAY_WORDS, ROW_SHAPES, ClubSettings

GOING = "going"
WAITING = "waiting"
OFFERED = "offered"
NONE = "none"

IN_ORDER = "in_order"
SPREAD = "spread"


class DayBook:
    """Applies the rules for one moment in time; what comes of them goes on `rows`."""

    def __init__(self, record: ClubRecord, settings: ClubSettings, now: datetime, rows: list[Entry]):
        self.record = record
        self.settings = settings
        self.now = now
        self.rows = rows

    # ----- lines ---------------------------------------------------------------------------------

    def summary_line(self, trip: Trip, member_id: int) -> dict:
        for item in trip.going:
            if item.member_id == member_id:
                return {"status": GOING}
        ahead = 0
        for item in trip.waiting:
            ahead += 1
            if item.member_id == member_id:
                break
        else:
            return {"status": NONE}
        if self.has_lapsed(trip, member_id):
            return {"status": OFFERED}
        return {"status": WAITING, "position": ahead}

    def is_archived(self, trip: Trip) -> bool:
        opens = trip.starts_at - timedelta(hours=self.settings.late_window_hours)
        return opens <= self.now < trip.starts_at

    def has_lapsed(self, trip: Trip, member_id: int) -> bool:
        offer = trip.offer
        if not offer or trip.cancelled or self.now >= trip.starts_at:
            return False
        used = 0
        for item in trip.going:
            used += 1
            if item.guest_name:
                used += 1
        if used >= trip.places:
            return False
        if not [item for item in trip.waiting if item.member_id == member_id]:
            return False
        if offer.kind == HELD_FOR_ONE:
            return offer.holder == member_id
        return offer.kind == FIRST_TO_ACCEPT and member_id in offer.sent_to

    # ----- entries -------------------------------------------------------------------------------

    def update_entry(self, trip: Trip, member: Member, guest_name: str | None, other: bool) -> dict:
        found = trip.lookup(member.id)
        if found:
            self._merge_entry(trip, found, guest_name)
            if found in trip.going:
                return {"status": GOING}
            return {"status": WAITING, "position": [b.member_id for b in trip.waiting].index(member.id) + 1}
        if trip.has_started(self.now):
            raise Refusal(409, "This trip has already started, so it is too late to sign up.", "trip_started")
        added = Booking(member.id, guest_name)
        room = 0
        if not (trip.waiting or trip.offer):
            room = trip.places
            for item in trip.going:
                room -= 2 if item.guest_name else 1
        if (2 if guest_name else 1) <= room:
            trip.going.append(added)
        else:
            self.record.old_waiting_positions.pop(f"{trip.id}:{member.id}", None)
            trip.waiting.append(added)  # a member who rejoins goes to the back
        self.refresh_totals(trip)
        number = None
        if added not in trip.going:
            number = trip.waiting.index(added) + 1
        if other:
            if number is None:
                self.rows.append(Entry(audit.BOOKED, member.id, trip.id))
            else:
                self.rows.append(Entry(audit.PUT_ON_WAITING, member.id, trip.id, {"position": number}))
        return {"status": GOING} if number is None else {"status": WAITING, "position": number}

    def _merge_entry(self, trip: Trip, found: Booking, guest_name: str | None) -> None:
        """Signing up twice changes nothing, unless it brings a guest the booking lacks."""
        if not guest_name or found.guest_name:
            return
        if trip.has_started(self.now):
            raise Refusal(409, "This trip has already started, so a guest cannot join it now.", "trip_started")
        if found in trip.going:
            guests = len([item for item in trip.going if item.guest_name])
            if trip.waiting or trip.offer or len(trip.going) + guests >= trip.places:
                raise Refusal(409, "There is no free place for a guest on this trip, so your booking is unchanged.",
                              "no_place_for_guest")
        found.guest_name = guest_name

    def close_entry(self, trip: Trip, member: Member, other: bool) -> dict:
        found = trip.lookup(member.id)
        if not found:
            return {"status": NONE}
        if trip.has_started(self.now):
            raise Refusal(409, "This trip has already started, so it is too late to drop out.", "trip_started")
        self.detach(trip, found)
        if other:
            self.rows.append(Entry(audit.DROPPED, member.id, trip.id))
        return {"status": NONE}

    def detach(self, trip: Trip, found: Booking) -> None:
        trip.strike(found)
        if trip.offer and trip.offer.holder == found.member_id:
            trip.offer.holder = None
            trip.offer.expires_at = None
        self.refresh_totals(trip)

    def confirm(self, trip: Trip, member: Member) -> dict:
        if any(item.member_id == member.id for item in trip.going):
            return {"status": GOING}  # a repeat accept by the winner
        if trip.cancelled:
            raise Refusal(409, "This trip has been cancelled, so nobody can join it.", "trip_cancelled")
        if trip.has_started(self.now):
            raise Refusal(409, "This trip has already started, so the place can no longer be taken.", "trip_started")
        found = next((item for item in trip.waiting if item.member_id == member.id), None)
        if not self.has_lapsed(trip, member.id):
            if found is None:
                raise Refusal(409, "You have no place on offer for this trip.", "no_offer")
            raise Refusal(409, "Sorry, that place has already gone to someone else.", "place_gone")
        left = trip.places - len(trip.going) - sum(1 for item in trip.going if item.guest_name)
        if found.guest_name and left < 2:
            found.guest_name = None  # one place free: the member comes without the guest
        trip.waiting.remove(found)
        trip.going.append(found)
        if trip.offer.kind == HELD_FOR_ONE or left <= found.weight:
            self._tidy_offer(trip, member.id)
        return {"status": GOING}

    # ----- totals --------------------------------------------------------------------------------

    def refresh_totals(self, trip: Trip) -> None:
        """Safe to call at any time; repeats do nothing."""
        if not trip.is_open(self.now):
            return
        if trip.offer and trip.balance() == 0:
            self._tidy_offer(trip, None)
        if self.is_archived(trip):
            self._sync_waiting(trip)
        else:
            while self._archive_next(trip):
                pass
            self._round_off(trip)

    def _archive_next(self, trip: Trip) -> bool:
        spare = trip.places
        for item in trip.going:
            spare = spare - 1 - (1 if item.guest_name else 0)
        spare = max(spare, 0)
        held_for = trip.offer.holder if trip.offer and trip.offer.kind == HELD_FOR_ONE else None
        for item in trip.waiting:
            size = 1 + bool(item.guest_name)
            if size > (spare if held_for in (None, item.member_id) else spare - 1):
                continue
            trip.waiting.remove(item)
            trip.going.append(item)
            self.rows.append(Entry(audit.MOVED_UP, item.member_id, trip.id))
            if trip.offer and (trip.offer.holder == item.member_id or spare == size):
                self._tidy_offer(trip, item.member_id)
            return True
        return False

    def _round_off(self, trip: Trip) -> None:
        if trip.balance() < 1 or not trip.waiting:
            return
        offer = trip.offer if trip.offer and trip.offer.kind == HELD_FOR_ONE else None
        if offer and offer.holder is not None:
            return
        asked = offer.sent_to if offer else []
        chosen = None
        for item in trip.waiting:
            if item.member_id not in asked:
                chosen = item.member_id
                break
        if chosen is None:
            return
        expires = self.now + timedelta(hours=self.settings.claim_hours)
        trip.offer = Offer(HELD_FOR_ONE, chosen, expires, asked + [chosen])
        there = expires.astimezone(self.settings.zone)
        days, months = DAY_WORDS
        until = "%s %d %s %d at %02d:%02d" % (days.split()[there.weekday()], there.day,
                                              months.split()[there.month - 1], there.year,
                                              there.hour, there.minute)
        self.rows.append(Entry(audit.HELD_OFFER, chosen, trip.id, {"until": until}))

    def rotate(self, trip: Trip) -> None:
        offer = trip.offer
        if offer and offer.kind == HELD_FOR_ONE and offer.holder is not None and offer.expires_at <= self.now:
            offer.holder = None
            offer.expires_at = None
            self.refresh_totals(trip)

    def _sync_waiting(self, trip: Trip) -> None:
        if not trip.waiting or sum(item.weight for item in trip.going) >= trip.places:
            return
        if not trip.offer or trip.offer.kind != FIRST_TO_ACCEPT:
            trip.offer = Offer(FIRST_TO_ACCEPT)
        for item in trip.waiting:
            if item.member_id not in trip.offer.sent_to:
                trip.offer.sent_to.append(item.member_id)
                self.rows.append(Entry(audit.OPEN_OFFER, item.member_id, trip.id))

    def _tidy_offer(self, trip: Trip, winner: int | None) -> None:
        offer = trip.offer
        trip.offer = None
        if offer.kind == TOLD_FIRST:
            return
        still = {item.member_id for item in trip.waiting}
        for member_id in offer.sent_to:
            if member_id != winner and member_id in still:
                self.rows.append(Entry(audit.PLACE_TAKEN, member_id, trip.id))

    # ----- changes to a trip ---------------------------------------------------------------------

    def set_label(self, trip: Trip, places: int) -> None:
        trip.places = places
        self.refresh_totals(trip)

    def lock(self, trip: Trip) -> None:
        if trip.cancelled:
            return
        trip.cancelled = True
        trip.offer = None
        for item in trip.going:
            self.rows.append(Entry(audit.CANCELLED, item.member_id, trip.id))
        for item in trip.waiting:
            self.rows.append(Entry(audit.CANCELLED, item.member_id, trip.id))

    def purge(self, member: Member) -> None:
        for trip in self.record.trips.values():
            found = None
            for item in trip.going + trip.waiting:
                if item.member_id == member.id:
                    found = item
                    break
            if found and not trip.cancelled and self.now < trip.starts_at:
                self.detach(trip, found)

    # ----- the people on a trip --------------------------------------------------------------------

    def people_going(self, trip: Trip) -> list[Member]:
        """The members with a place, in the order they signed up. Reminders, offers and the lists on
        `GET /trips/{id}` start from this list."""
        people = []
        for booking in trip.going:
            member = self.record.member(booking.member_id)
            if member is not None and member.active:
                people.append(member)
        return people

    def people_waiting(self, trip: Trip) -> list[tuple[int, Member]]:
        """(position, member) for everyone waiting; the position is the one shown to the member."""
        return [(trip.waiting_position(booking.member_id), self.record.member(booking.member_id))
                for booking in trip.waiting if self.record.member(booking.member_id)]

    def tell_people(self, trip: Trip, kind: str, waiting_too: bool = True) -> None:
        """Everyone going hears of a change to the trip, and everyone waiting unless told otherwise."""
        people = self.people_going(trip)
        if waiting_too:
            people = people + [member for _, member in self.people_waiting(trip)]
        for member in people:
            self.rows.append(Entry(kind, member.id, trip.id))


# ----- rooms --------------------------------------------------------------------------------------

def hut_of(trip: Trip) -> Hut:
    if trip.hut is None:
        trip.hut = Hut()
    return trip.hut


def close_accounts(record: ClubRecord, settings: ClubSettings, now: datetime) -> list[Entry]:
    rows: list[Entry] = []
    for trip in record.trips.values():
        if trip.hut is not None and trip.is_open(now):
            rows.extend(settle_one(trip, record, settings))
    return rows


def settle_one(trip: Trip, record: ClubRecord, settings: ClubSettings) -> list[Entry]:
    hut = trip.hut
    going, order, sizes = [], {}, {}
    for spot, item in enumerate(trip.going):
        going.append(item.member_id)
        order[item.member_id] = spot
        sizes[item.member_id] = 1
        if item.guest_name:
            sizes[item.member_id] += 1
    hut.seats = sizes
    names = {room.name for room in hut.rooms}
    hut.assigned = {m: room for m, room in hut.assigned.items() if m in order and room in names}
    hut.pins = {m: room for m, room in hut.pins.items() if m in order and room in names}
    _trim_full_rooms(hut, order)
    _seat_pins(hut, order)
    _seat_accessible_needs(hut, order)
    _seat_the_rest(hut, record, settings, going, order)
    return _print_labels(hut, record, settings, trip, going, order)


def _need(hut: Hut, members: list[int]) -> int:
    return sum(hut.seats.get(m, 1) for m in members)


def _free(hut: Hut, room: Room, order: dict[int, int]) -> int:
    return room.beds - _need(hut, hut.occupants(room.name, order))


def _trim_full_rooms(hut: Hut, order: dict[int, int]) -> None:
    """A room that lost beds sends away its latest arrivals, unpinned first."""
    for room in hut.rooms:
        people = hut.occupants(room.name, order)
        while _need(hut, people) > room.beds:
            unpinned = [m for m in people if m not in hut.pins]
            leaving = (unpinned or people)[-1]
            del hut.assigned[leaving]
            hut.pins.pop(leaving, None)
            people.remove(leaving)


def _seat_pins(hut: Hut, order: dict[int, int]) -> None:
    for member_id, name in list(hut.pins.items()):
        if hut.assigned.get(member_id) != name:
            room = hut.room(name)
            if room is not None and _free(hut, room, order) >= hut.seats.get(member_id, 1):
                hut.assigned[member_id] = name
            else:
                del hut.pins[member_id]
                continue
        for mate in _group_of(hut, member_id):  # a pin takes the whole group with it
            if mate != member_id and hut.assigned.get(mate) not in (None, name) and mate not in hut.pins:
                del hut.assigned[mate]


def _seat_accessible_needs(hut: Hut, order: dict[int, int]) -> None:
    """Someone who needs an accessible room gets one, even if that moves someone who does not."""
    accessible = [room for room in hut.rooms if room.accessible]
    for member_id in sorted((m for m in hut.needs if m in order), key=order.get):
        current = hut.room(hut.assigned.get(member_id, ""))
        if member_id in hut.pins or (current is not None and current.accessible):
            continue
        wanted = hut.seats.get(member_id, 1)
        target = next((room for room in accessible if _free(hut, room, order) >= wanted), None)
        if target is None:
            target = next((room for room in accessible
                           if _free(hut, room, order) + _need(hut, _movable(hut, room, order)) >= wanted), None)
            if target is None:
                continue
            while _free(hut, target, order) < wanted:
                del hut.assigned[_movable(hut, target, order)[-1]]
        hut.assigned[member_id] = target.name


def _movable(hut: Hut, room: Room, order: dict[int, int]) -> list[int]:
    return [m for m in hut.occupants(room.name, order) if m not in hut.needs and m not in hut.pins]


def _seat_the_rest(hut: Hut, record: ClubRecord, settings: ClubSettings, going: list[int],
                   order: dict[int, int]) -> None:
    for member_id in going:
        if member_id in hut.assigned:
            continue
        group = _group_of(hut, member_id)
        if group:
            _seat_group(hut, group, settings, order)
        else:
            _seat_one_or_pair(hut, record, settings, member_id, order)


def _group_of(hut: Hut, member_id: int) -> list[int]:
    for group in hut.groups:
        if member_id in group:
            return group
    return []


def _seat_group(hut: Hut, group: list[int], settings: ClubSettings, order: dict[int, int]) -> None:
    here = sorted((m for m in group if m in order), key=order.get)
    unseated = [m for m in here if m not in hut.assigned]
    seated_rooms = [hut.assigned[m] for m in here if m in hut.assigned]
    if len(here) < len(group) and not seated_rooms:
        return  # a group gets its beds together, once everyone in it is going
    accessible_only = any(m in hut.needs for m in here)
    candidates = _rooms_with_space(hut, _need(hut, unseated), accessible_only, order)
    if seated_rooms:
        candidates = [room for room in candidates if room.name == seated_rooms[0]]
    room = _choose(hut, candidates, settings, order)
    if room is not None:  # never split a group: no room for all of them means none of them is seated
        for member_id in unseated:
            hut.assigned[member_id] = room.name


def _seat_one_or_pair(hut: Hut, record: ClubRecord, settings: ClubSettings, member_id: int,
                      order: dict[int, int]) -> None:
    partners = _mutual_partners(hut, record, member_id, order)
    seated = [p for p in partners if p in hut.assigned]
    free_partner = next((p for p in partners if p not in hut.assigned and not _group_of(hut, p)), None)
    needs = member_id in hut.needs
    if seated:
        beside = [room for room in _rooms_with_space(hut, _need(hut, [member_id]), needs, order)
                  if room.name == hut.assigned[seated[0]]]
        if beside:
            hut.assigned[member_id] = beside[0].name
            return
    if free_partner is not None:
        wants_access = needs or free_partner in hut.needs
        room = _choose(hut, _rooms_with_space(hut, _need(hut, [member_id, free_partner]), wants_access, order),
                       settings, order)
        if room is not None:
            hut.assigned[member_id] = hut.assigned[free_partner] = room.name
            return
    room = _choose(hut, _rooms_with_space(hut, _need(hut, [member_id]), needs, order), settings, order)
    if room is not None:
        hut.assigned[member_id] = room.name


def _mutual_partners(hut: Hut, record: ClubRecord, member_id: int, order: dict[int, int]) -> list[int]:
    by_email = {m.email.lower(): m.id for m in record.members.values()}
    own = record.member(member_id)
    found = []
    for email in hut.requests.get(member_id, []):
        other = by_email.get(email)
        if other is None or other == member_id or other not in order or not own:
            continue
        if own.email.lower() in hut.requests.get(other, []):
            found.append(other)
    return sorted(found, key=order.get)


def _rooms_with_space(hut: Hut, beds: int, accessible_only: bool, order: dict[int, int]) -> list[Room]:
    return [room for room in hut.rooms
            if _free(hut, room, order) >= beds and (room.accessible or not accessible_only)]


def _choose(hut: Hut, candidates: list[Room], settings: ClubSettings, order: dict[int, int]) -> Room | None:
    if not candidates:
        return None
    if settings.cabin_fill == SPREAD:
        return max(candidates, key=lambda room: _free(hut, room, order))  # first of the emptiest
    return candidates[0]


def _print_labels(hut: Hut, record: ClubRecord, settings: ClubSettings, trip: Trip, going: list[int],
                  order: dict[int, int]) -> list[Entry]:
    rows = []
    for member_id in going:
        room = hut.assigned.get(member_id)
        if room is None:
            hut.told.pop(member_id, None)
            continue
        if hut.told.get(member_id) == room:
            continue
        kind = audit.ROOM_MOVED if member_id in hut.told else audit.ROOM_TOLD
        hut.told[member_id] = room
        tags = []
        for m in hut.occupants(room, order):
            if m == member_id or not record.member(m):
                continue
            tag = record.member(m).name.strip()
            parts = tag.split(None, 1)
            if len(parts) == 2:
                tag = ROW_SHAPES["pair"] % (parts[0], parts[1].rsplit(None, 1)[-1])
            tags.append(tag)
        there = trip.starts_at.astimezone(settings.zone)
        rows.append(Entry(kind, member_id, trip.id, {
            "room": room,
            "mates": " and ".join(tags) if tags else "nobody else yet",
            "trip_time": there.strftime("%A ") + str(there.day) + there.strftime(" %B %Y at %H:%M"),
            "signed": _footer(record, settings, trip)}))
    for member_id in [m for m in hut.told if m not in order]:
        del hut.told[member_id]
    return rows


def _footer(record: ClubRecord, settings: ClubSettings, trip: Trip) -> str:
    line = None
    for member_id in trip.contacts:
        person = record.members.get(member_id)
        if person is None or not person.active:
            continue
        if not person.organiser:
            continue
        line = person.name if line is None else f"{line} and {person.name}"
    if line is None:
        return settings.club_name
    return line


# ----- meals --------------------------------------------------------------------------------------

def sweep(trip: Trip, book: DayBook) -> None:
    plan = book.record.meal_plans.get(trip.id)
    if plan is None or not plan.meals:
        return
    settings = book.settings.meals
    here = {}
    for item in trip.going:
        here[item.member_id] = item
    for meal in plan.meals:
        meal.skipped = [m for m in meal.skipped if m in here]
        gone = []
        for role in ("cook", "shopper"):
            holder = getattr(meal, role)
            if holder is not None and holder not in here:
                setattr(meal, role, None)
                gone.append(role)
        if gone:  # one mail per meal, even when one person held both roles
            told = set()
            for member_id in trip.contacts:
                person = book.record.members.get(member_id)
                if member_id in told or person is None or not person.active:
                    continue
                told.add(member_id)
                book.rows.append(Entry(words.COOK_GONE, member_id, trip.id,
                                       {"meal_name": meal.name, "role": " and ".join(gone)}))
    _sweep_flags(trip, plan, book, settings)
    _sweep_stock(trip, plan, book, settings)


def _sweep_flags(trip: Trip, plan: TripMeals, book: DayBook, settings) -> None:
    from . import tariffs
    flagged = []
    for meal in plan.meals:
        for flag in tariffs.rate_flags(tariffs.price_rows(book.record, trip, meal), meal, settings):
            key = f"{meal.id}:{flag['allergen']}"
            flagged.append(key)
            if key in plan.allergies_flagged:
                continue
            hears = [] if meal.cook is None else [meal.cook]
            hears += [m for m in trip.contacts if m not in hears]
            for member_id in {m: True for m in hears}:
                person = book.record.member(member_id)
                if person and person.active:
                    book.rows.append(Entry(words.ALLERGY, member_id, trip.id,
                                           {"meal_name": meal.name, "allergen": flag["allergen"]}))
    plan.allergies_flagged = flagged


def _sweep_stock(trip: Trip, plan: TripMeals, book: DayBook, settings) -> None:
    from . import tariffs
    shopped = plan.shopped
    if shopped is None:
        return
    short = tariffs.top_up(tariffs.stock_levels(book.record, trip, plan, settings), shopped.bought)
    raised = [key for key, line in short.items() if line["quantity"] > shopped.flagged.get(key, 0)]
    shopped.flagged = {key: line["quantity"] for key, line in short.items()}
    if not raised:
        return
    hears = []
    for meal in plan.meals:
        if meal.shopper is not None and meal.shopper not in hears:
            hears.append(meal.shopper)
    if not hears:
        for member_id in trip.contacts:
            if member_id not in hears:
                hears.append(member_id)
    items = "\n".join(f"{short[key]['item']}: {short[key]['quantity']} {short[key]['unit']}" for key in sorted(short))
    active = {m.id for m in book.record.members.values() if m.active}
    book.rows.extend(Entry(words.TOP_UP, m, trip.id, {"items": items}) for m in hears if m in active)


# ----- set times ----------------------------------------------------------------------------------

def reminder_time(trip: Trip, book: DayBook) -> datetime:
    """When the reminder for a trip goes out: `reminder_days` before it, at `reminder_hour` by the
    club's clock. The watcher compares this with the time four times a second."""
    zone = book.settings.zone
    local = trip.starts_at.astimezone(zone)
    day = local.date() - timedelta(days=book.settings.reminder_days)
    return datetime(day.year, day.month, day.day, book.settings.reminder_hour, 0, tzinfo=zone)


def people_to_remind(trip: Trip, book: DayBook) -> list[Member]:
    """Everyone going who has not had a reminder for this trip yet."""
    return [member for member in book.people_going(trip) if member.id not in trip.reminded]


def send_reminders(trip: Trip, book: DayBook) -> None:
    """One reminder for each person going, once the hour has come. Somebody given a place after that
    hour is reminded on the next round."""
    if trip.cancelled or trip.has_started(book.now):
        return
    if book.now < reminder_time(trip, book):
        return
    for member in people_to_remind(trip, book):
        trip.reminded.append(member.id)
        book.rows.append(Entry(audit.REMINDER, member.id, trip.id))


def alert_contacts(trip: Trip, book: DayBook) -> None:
    """Tell the trip's contacts, once, that a place is still empty while people wait."""
    if trip.empty_place_alert_sent or trip.is_full() or not book.people_waiting(trip):
        return
    alert_from = trip.starts_at - timedelta(hours=book.settings.empty_place_alert_hours)
    if book.now < alert_from:
        return
    trip.empty_place_alert_sent = True
    for member_id in trip.contacts:
        member = book.record.member(member_id)
        if member is not None and member.active and member.organiser:
            book.rows.append(Entry(audit.EMPTY_PLACE, member.id, trip.id))


def cutoff_for(trip: Trip, book: DayBook) -> datetime:
    settings = book.settings
    first = trip.starts_at.astimezone(settings.zone).date() - timedelta(days=settings.reminder_days)
    local = datetime(first.year, first.month, first.day, settings.reminder_hour, tzinfo=settings.zone)
    return local.astimezone(trip.starts_at.tzinfo)


def validate_all(book: DayBook) -> None:
    for trip in book.record.trips.values():
        if not trip.is_open(book.now):
            continue
        book.rotate(trip)
        book.refresh_totals(trip)
        if book.now >= cutoff_for(trip, book):
            trip.reminder_round_done = True
            for item in trip.going:
                if item.member_id in trip.reminded:
                    continue
                trip.reminded.append(item.member_id)
                book.rows.append(Entry(audit.REMINDER, item.member_id, trip.id))
        _check_totals(trip, book)
        sweep(trip, book)


def _check_totals(trip: Trip, book: DayBook) -> None:
    if trip.empty_place_alert_sent or not trip.waiting:
        return
    if book.now < trip.starts_at - timedelta(hours=book.settings.empty_place_alert_hours):
        return
    empty = trip.places
    for item in trip.going:
        empty -= 1
        if item.guest_name:
            empty -= 1
    if empty < 1:
        return
    trip.empty_place_alert_sent = True
    book.rows.append(Entry(audit.EMPTY_PLACE, None, trip.id))
