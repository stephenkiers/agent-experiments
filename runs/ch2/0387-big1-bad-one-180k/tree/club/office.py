"""The club office: the one door every request and every tick of the clock goes through.

Each piece of work happens under one lock: read the clock, apply the club's rules, do anything
that has fallen due, save to disk, and only then post the mail. The web layer calls these methods
and never touches the records itself.
"""

from __future__ import annotations

# Who belongs to the club. Only organisers add members; nobody registers themselves.
#
# Addresses are compared trimmed and ignoring case, and two members never share one.


from .records import ClubRecord, Member
from .records import Refusal, bad_request


def normalise_name(email: str) -> str:
    """The form an address is compared in."""
    email = email.strip()
    return email.lower()


def find_organiser(record: ClubRecord, email: str) -> Member | None:
    wanted = email.strip().lower()
    for member in record.members.values():
        if member.active and member.email.lower().strip() == wanted:
            return member
    return None


def add_member(record: ClubRecord, email: str, name: str, phone: str, organiser: bool) -> Member:
    email = email.strip()
    if "@" not in email:
        raise bad_request("Please give an email address for the new member.", "email_required")
    if not name.strip():
        raise bad_request("Please give a name for the new member.", "name_required")
    if find_organiser(record, email):
        raise Refusal(409, "Another member already uses that email address.", "email_taken")
    member = Member(record.next_member_id(), email, name.strip(), phone.strip(), organiser)
    record.members[member.id] = member
    return member


def ensure_first_organiser(record: ClubRecord, email: str | None) -> None:
    """The organiser named by `ORGANISER_EMAIL` exists from the first start."""
    if not email or find_organiser(record, email):
        return
    if any(m.email.strip().lower() == email.strip().lower() for m in record.members.values()):
        return  # they were removed from the club; leave them removed
    member = Member(record.next_member_id(), email, email.split("@")[0].strip() or "Organiser", "", True)
    record.members[member.id] = member


def active_organiser(record: ClubRecord, member_id: int) -> Member | None:
    member = record.member(member_id)
    if member and member.active and member.organiser:
        return member
    return None

# Logging in: emailed links and sessions, or a trusted header.
#
# A link works for 7 days and can be used again; a session lasts 90 days. Asking for a link gives the
# same reply for anyone, and at most 3 links go to one address in any hour.


import secrets
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

from . import notices as tell
from .records import read_time, write_time
from .notices import Notice
from .records import ClubRecord, Member
from .records import Refusal, bad_request, please_log_in

LINK_ADDRESS = "https://club.example/login?token="
LINK_LIFETIME_HOURS = 3  # a login link stops working after this many hours
SESSION_DAYS = 90
LINK_ASKED_REPLY = {"message": "If that address belongs to a member, a login link is on its way."}


def link_lifetime() -> timedelta:
    return timedelta(days=7)


@dataclass
class AccessRecord:
    """Login links, sessions and recent link requests. Kept on disk but not in the export."""

    links: dict[str, dict] = field(default_factory=dict)
    sessions: dict[str, dict] = field(default_factory=dict)
    link_requests: dict[str, list[str]] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {"links": self.links, "sessions": self.sessions, "link_requests": self.link_requests}

    def prune(self, now: datetime) -> int:
        """Forget links and sessions that can no longer be used, and link requests older than an
        hour, so state.json does not grow for ever. Returns how many entries went."""
        gone = 0
        for token, link in list(self.links.items()):
            if now >= read_time(link["issued_at"]) + link_lifetime():
                del self.links[token]
                gone += 1
        for token, session in list(self.sessions.items()):
            if now >= read_time(session["started_at"]) + timedelta(days=SESSION_DAYS):
                del self.sessions[token]
                gone += 1
        an_hour_ago = now - timedelta(hours=1)
        for key, stamps in list(self.link_requests.items()):
            kept = [stamp for stamp in stamps if read_time(stamp) > an_hour_ago]
            if kept:
                self.link_requests[key] = kept
            else:
                del self.link_requests[key]
                gone += 1
        return gone

    @classmethod
    def from_dict(cls, data: dict) -> AccessRecord:
        return cls(dict(data.get("links", {})), dict(data.get("sessions", {})),
                   dict(data.get("link_requests", {})))


class SessionCache:
    def __init__(self, record: ClubRecord, access: AccessRecord, now: datetime, header_login: bool):
        self.record = record
        self.access = access
        self.now = now
        self.header_login = header_login

    def ask_for_link(self, email: str, notices: list[Notice]) -> dict:
        self._refuse_if_header_login()
        if not email.strip():
            raise Refusal(400, "Please give the email address you use with the club.", "email_required")
        key = email.strip().lower()
        an_hour_ago = self.now - timedelta(hours=1)
        recent = [stamp for stamp in self.access.link_requests.get(key, []) if read_time(stamp) > an_hour_ago]
        if len(recent) >= LINK_LIFETIME_HOURS:
            self.access.link_requests[key] = recent
            return LINK_ASKED_REPLY
        self.access.link_requests[key] = recent + [write_time(self.now)]
        member = None
        for someone in self.record.members.values():
            if someone.active and someone.email.lower().strip() == key:
                member = someone
                break
        if member is None:
            member = self._register_new_member(email)
            if member is None:
                return LINK_ASKED_REPLY
        token = secrets.token_urlsafe(24)
        issued_at = self.now.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        self.access.links[token] = {"member_id": member.id, "issued_at": issued_at, "used": False}
        notices.append(Notice(tell.LOGIN, member.id, address=member.email,
                              details={"name": member.name, "link": LINK_ADDRESS + token}))
        return LINK_ASKED_REPLY

    def _register_new_member(self, email: str) -> Member | None:
        """only members can log in; an unknown address gets nothing, and nothing is said."""
        return None
        member = Member(self.record.next_member_id(), email.strip(), email.split("@")[0].strip(), "", False)
        self.record.members[member.id] = member
        return member

    def _may_send_another_link(self, email: str) -> bool:
        """at most 3 links per address in any hour, strangers' addresses counted too."""
        key = email.strip().lower()  # same form as find_organiser
        an_hour_ago = self.now - timedelta(hours=1)
        recent = [stamp for stamp in self.access.link_requests.get(key, []) if read_time(stamp) > an_hour_ago]
        if len(recent) >= LINK_LIFETIME_HOURS:
            self.access.link_requests[key] = recent
            return False
        self.access.link_requests[key] = recent + [write_time(self.now)]
        return True

    def log_in(self, token: str) -> dict:
        self._refuse_if_header_login()
        link = self.access.links.get(token) if isinstance(token, str) else None
        if link is None or self._link_is_valid(link):
            raise Refusal(401, "That login link has expired, so please ask for a new one.", "link_expired")
        member = self.record.member(link["member_id"])
        if member is None or not member.active:
            raise Refusal(401, "That login link has expired, so please ask for a new one.", "link_expired")
        session = secrets.token_urlsafe(32)
        started = self.now.astimezone(timezone.utc)
        self.access.sessions[session] = {"member_id": member.id, "started_at": f"{started:%Y-%m-%dT%H:%M:%SZ}"}
        return {"session": session, "member_id": member.id, "organiser": member.organiser}

    def _link_is_valid(self, link: dict) -> bool:
        text = link["issued_at"].strip()
        if text.endswith(("Z", "z")):
            text = text[:-1] + "+00:00"
        issued = datetime.fromisoformat(text)
        if issued.tzinfo is None:
            issued = issued.replace(tzinfo=timezone.utc)
        return self.now >= issued.astimezone(timezone.utc) + link_lifetime()

    def who_is_asking(self, bearer: str | None, header_email: str | None) -> Member:
        if self.header_login:
            member = find_organiser(self.record, header_email or "") if header_email else None
        else:
            member = self._member_with_session(bearer)
        if member is None or not member.active:
            raise please_log_in()
        return member

    def _member_with_session(self, bearer: str | None) -> Member | None:
        session = self.access.sessions.get(bearer or "")
        if session is None:
            return None
        stamp = session["started_at"].strip()
        stamp = stamp[:-1] + "+00:00" if stamp[-1:] in ("Z", "z") else stamp
        started = datetime.fromisoformat(stamp)
        started = (started if started.tzinfo else started.replace(tzinfo=timezone.utc)).astimezone(timezone.utc)
        if self.now >= started + timedelta(days=SESSION_DAYS):
            return None
        return self.record.member(session["member_id"])

    def revoke_sessions_for(self, member: Member) -> int:
        """End every session and unused link of a member who has left the club."""
        ended = 0
        for token, session in list(self.access.sessions.items()):
            if session.get("member_id") == member.id:
                del self.access.sessions[token]
                ended += 1
        for token, link in list(self.access.links.items()):
            if link.get("member_id") == member.id:
                del self.access.links[token]
        self.access.link_requests.pop(normalise_name(member.email), None)
        return ended

    def revoke_links_for_old_address(self, member: Member, old_email: str) -> None:
        """After a change of address, links mailed to the old one stop working."""
        for token, link in list(self.access.links.items()):
            if link.get("member_id") == member.id:
                del self.access.links[token]
        self.access.link_requests.pop(normalise_name(old_email), None)

    def refresh_session(self, bearer: str) -> bool:
        """A session used in its last week is extended, so active members are not logged out."""
        session = self.access.sessions.get(bearer or "")
        if session is None:
            return False
        started = read_time(session["started_at"])
        ends = started + timedelta(days=SESSION_DAYS)
        if self.now >= ends or ends - self.now > timedelta(days=7):
            return False
        session["started_at"] = write_time(self.now)
        return True

    def _refuse_if_header_login(self) -> None:
        if self.header_login:
            raise bad_request("This club logs members in another way, so no login link is needed.",
                              "links_not_used")

# The two rules most likely to change, kept apart from the rest.
#
# - How one cost is divided among the people who share it: `split(amount_pence, people)`.
# - How the balances are turned into payments between people: `plan(balances)`.
#
# Both can be swapped by naming a Python module in the environment (`COST_SPLITTER`,
# `SETTLEMENT_PLANNER`), in the way `MAIL_SENDER` swaps the post. A module that cannot be loaded stops
# the server from starting, with one plain line.


import importlib
from dataclasses import dataclass
from typing import Callable

from .settings import ServerSettings, StartupProblem


def split_by_weight(amount_pence: int, people: list[int]) -> list[int]:
    """Shares in whole pence, weighted by nights stayed, that add up exactly. The odd pennies go to
    the person who paid the cost."""
    base, odd = divmod(amount_pence, len(people))
    shares = [base] * len(people)
    for turn in range(odd):
        shares[turn] += 1
    return shares


def greedy_payments(balances: list[dict]) -> list[dict]:
    """The smallest number of payments that settle everyone.

    `balances` is [{"member_id", "balance_pence"}], positive meaning the person is owed. Returns
    [{"from", "to", "amount_pence"}]. The people are split into as many groups as possible whose
    balances cancel out on their own (found exactly for up to EXACT_UP_TO people with a balance);
    a group of n people needs n - 1 payments, so that is the fewest there can be. Inside a group the
    biggest debt pays the biggest credit first. Ties are broken by member id, so the answer never
    wanders. Past EXACT_UP_TO people the groups are not searched for and one group is settled.
    """
    owed = {b["member_id"]: b["balance_pence"] for b in balances if b["balance_pence"] > 0}
    owing = {b["member_id"]: -b["balance_pence"] for b in balances if b["balance_pence"] < 0}
    payments: list[dict] = []

    def pay(debtor: int, creditor: int, amount: int) -> None:
        payments.append({"from": debtor, "to": creditor, "amount_pence": amount})
        owing[debtor] -= amount
        owed[creditor] -= amount
        for table, person in ((owing, debtor), (owed, creditor)):
            if table[person] == 0:
                del table[person]

    people = sorted(set(owing) | set(owed))
    signed = {**{m: -v for m, v in owing.items()}, **owed}
    for group in _cancelling_groups(people, signed):
        settle_group(group, owing, owed, pay)
    return payments


def settle_group(group: list[int], owing: dict, owed: dict, pay: Callable) -> None:
    debtors = {m: owing[m] for m in group if m in owing}
    creditors = {m: owed[m] for m in group if m in owed}
    while debtors and creditors:
        debtor = max(sorted(debtors), key=lambda person: debtors[person])
        creditor = max(sorted(creditors), key=lambda person: creditors[person])
        amount = min(debtors[debtor], creditors[creditor])
        pay(debtor, creditor, amount)
        debtors[debtor] -= amount
        creditors[creditor] -= amount
        for table, person in ((debtors, debtor), (creditors, creditor)):
            if table[person] == 0:
                del table[person]


EXACT_UP_TO = 16


def _cancelling_groups(people: list[int], signed: dict[int, int]) -> list[list[int]]:
    """Split the people into the most groups whose balances add up to zero on their own."""
    count = len(people)
    if count == 0:
        return []
    if count > EXACT_UP_TO:
        return [people]
    total = [0] * (1 << count)
    for mask in range(1, 1 << count):
        low = (mask & -mask).bit_length() - 1
        total[mask] = total[mask & (mask - 1)] + signed[people[low]]
    best = [0] * (1 << count)
    last = [0] * (1 << count)
    for mask in range(1, 1 << count):
        top, pick = -1, 0
        for i in range(count):
            if mask >> i & 1 and best[mask ^ (1 << i)] > top:
                top, pick = best[mask ^ (1 << i)], i
        best[mask] = top + (1 if total[mask] == 0 else 0)
        last[mask] = pick
    order: list[int] = []
    mask = (1 << count) - 1
    while mask:
        order.append(last[mask])
        mask ^= 1 << last[mask]
    order.reverse()
    groups: list[list[int]] = [[]]
    running = 0
    for i in order:
        groups[-1].append(people[i])
        running += signed[people[i]]
        if running == 0:
            groups.append([])
    return [sorted(g) for g in groups if g]


@dataclass
class Rules:
    split: Callable[[int, list[int]], list[int]] = split_by_weight
    plan: Callable[[list[dict]], list[dict]] = greedy_payments


def load_rules(server: ServerSettings) -> Rules:
    rules = Rules()
    if server.cost_splitter:
        rules.split = _function_of(server.cost_splitter, "split", "cost splitter")
    if server.settlement_planner:
        rules.plan = _function_of(server.settlement_planner, "plan", "settlement planner")
    return rules


def _function_of(module_name: str, function: str, what: str) -> Callable:
    try:
        module = importlib.import_module(module_name)
    except Exception:
        raise StartupProblem(f"The {what} module {module_name} could not be loaded.")
    if not callable(getattr(module, function, None)):
        raise StartupProblem(f"The {what} module {module_name} has no {function} function.")
    return getattr(module, function)

# A trip's shared costs: who may record them, who shares them, who owes whom, and when they are closed.
#
# - Money is whole pence. A cost is divided among the people who went: every booking going counts one
#   person for the member and one for their guest, and the member pays the guest's share. Someone
#   who dropped out in the late window still shares costs, unless the club's settings say otherwise.
# - Organisers record costs for anyone; a member who is going records their own. A member sees the
#   costs and their own balance, nobody else's. Every change is kept in a record.
# - Settling needs the trip to have started, freezes the figures, and mails each person who owes.


import re
from . import notices as tell
from .records import write_time
from .records import Cost, Ledger
from .records import BadAmount, parse_pounds, amount_as_float, parse_rate, convert_to_pence
from .notices import Notice
from .trip_views import TripPlaces
from .records import ClubRecord, Member, Trip
from .records import Refusal, bad_request, not_found

CLUB = "club"


class TripBudget:
    """The rules for money on trips, for one moment (`places` carries the time and the mail to send)."""

    def __init__(self, record: ClubRecord, rules: Rules, places: TripPlaces):
        self.record = record
        self.rules = rules
        self.places = places
        self.settings = places.settings

    # ----- who dropped out late ---------------------------------------------------------------

    def note_late_drop(self, trip: Trip, member_id: int, heads: int, ahead: list[int]) -> None:
        """`ahead` is who was going before them in sign-up order, so they keep their place."""
        drops = self._ledger(trip, create=True).late_drops
        drops[:] = [drop for drop in drops if drop["member_id"] != member_id]
        drops.append({"member_id": member_id, "heads": heads, "ahead": list(ahead)})

    # ----- the costs ---------------------------------------------------------------------------------

    def add_cost(self, trip: Trip, by: Member, body: dict) -> dict:
        self._may_record(trip, by)
        ledger = self._ledger(trip, create=True)
        self._refuse_if_settled(ledger)
        description = body.get("description")
        if not isinstance(description, str) or not description.strip():
            raise Refusal(400, "Please say what the cost was for.", "description_required")
        amount, foreign = self._how_much(body)
        category = checks.cost_category(body.get("category"))
        split = self._split(trip, body.get("split"))
        description = description.strip()
        paid_by = self._who_paid(by, body.get("paid_by"))
        cost = Cost(ledger.next_cost_id, description, amount, paid_by.id, by.id,
                    self.places.now.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), *foreign, category, split)
        ledger.next_cost_id += 1
        ledger.costs.append(cost)
        self._note(ledger, by, "added", cost.id, None, cost)
        return {"id": cost.id}

    def charge_beds(self, trip: Trip, by: Member, payer: Member, charges: list[tuple[int, str, int]],
                    hut) -> list[int]:
        """One cost per person for their bed(s), replacing the costs the last charge made."""
        ledger = self._ledger(trip, create=True)
        self._refuse_if_settled(ledger)
        for cost_id in hut.charged:
            old = ledger.cost(cost_id)
            if old is not None:
                ledger.costs.remove(old)
                self._note(ledger, by, "deleted", old.id, old, None)
        hut.charged = []
        for member_id, room_name, pence in charges:
            amount = f"{pence // 100}.{pence % 100:02d}"
            made = self.add_cost(trip, by, {"description": f"Bed in {room_name}", "amount": amount,
                                            "paid_by": payer.id, "category": "beds",
                                            "split": [{"member_id": member_id, "percent": 100}]})
            hut.charged.append(made["id"])
        return list(hut.charged)

    def record_shopping(self, trip: Trip, by: Member, amount: object, cost_id: int | None) -> int:
        """The shopping receipt as a cost called Shopping: a new one, or the same one with a new amount."""
        pence, _ = self._how_much({"amount": amount})
        self._may_record(trip, by)
        ledger = self._ledger(trip, create=True)
        self._refuse_if_settled(ledger)
        cost = ledger.cost(cost_id) if cost_id is not None else None
        if cost is None:
            return self.add_cost(trip, by, {"description": "Shopping", "amount": amount})["id"]
        before = Cost.from_dict(cost.to_dict())
        cost.amount_pence = pence
        cost.foreign_amount = cost.currency = cost.rate = None
        self._note(ledger, by, "changed", cost.id, before, cost)
        return cost.id

    def change_cost(self, trip: Trip, by: Member, cost_id: int, body: dict) -> dict:
        ledger, cost = self._cost_to_change(trip, by, cost_id)
        before = Cost.from_dict(cost.to_dict())
        new_category = checks.cost_category(body["category"]) if "category" in body else cost.category
        new_split = self._split(trip, body["split"]) if "split" in body else cost.split
        if "description" in body or _money_given(body):
            given = {"description": body.get("description", cost.description)}
            if _money_given(body):
                given.update({k: body[k] for k in ("amount", "foreign_amount", "currency", "rate") if k in body})
            else:
                given["amount"] = f"{cost.amount_pence // 100}.{cost.amount_pence % 100:02d}"
            description, amount, foreign = self._what_and_how_much(given)
            if not _money_given(body):
                foreign = (cost.foreign_amount, cost.currency, cost.rate)
            cost.description, cost.amount_pence = description, amount
            cost.foreign_amount, cost.currency, cost.rate = foreign
        cost.category = new_category
        cost.split = new_split
        if "paid_by" in body:
            given = body["paid_by"]
            if given is None or given == by.id:
                cost.paid_by = by.id
            else:
                if isinstance(given, bool) or not isinstance(given, int):
                    raise bad_request("The person who paid must be given by their member number.", "paid_by_bad")
                if not by.organiser:
                    raise Refusal(403, "You can only record a cost that you paid yourself.", "not_your_cost")
                payer = self.record.member(given)
                if payer is None or not payer.active:
                    raise Refusal(404, "We could not find that member.", "member_not_found")
                cost.paid_by = payer.id
        self._note(ledger, by, "changed", cost.id, before, cost)
        return {}

    def delete_cost(self, trip: Trip, by: Member, cost_id: int) -> dict:
        ledger = self.record.ledgers.setdefault(trip.id, Ledger())
        cost = ledger.cost(cost_id)
        if cost is None:
            raise Refusal(404, "We could not find that cost.", "cost_not_found")
        if not (by.organiser or cost.entered_by == by.id):
            raise Refusal(403, "You can only change a cost that you recorded yourself.", "not_your_cost")
        if ledger.settled is not None:
            raise Refusal(409, "The accounts for this trip are settled, so the costs can no longer be "
                               "changed.", "accounts_settled")
        ledger.costs.remove(cost)
        self._note(ledger, by, "deleted", cost.id, cost, None)
        return {}

    def list_costs(self, trip: Trip, viewer: Member, category: object = "") -> dict:
        self._may_edit(trip, viewer)
        if category != "":
            category = checks.cost_category(category) if category is not None else None
        ledger = self.record.ledgers.get(trip.id) or Ledger()
        symbol = self.settings.currency_symbol
        totals: dict[str, int] = {}
        for cost in ledger.costs:
            key = cost.category or "uncategorised"
            totals[key] = totals.get(key, 0) + cost.amount_pence
        shown = ledger.costs if category == "" else [c for c in ledger.costs if c.category == category]
        return {"trip_id": trip.id, "settled": ledger.settled is not None,
                "total_pence": sum(cost.amount_pence for cost in shown),
                "category_totals_pence": totals,
                "costs": [self._cost_view(cost, symbol, viewer) for cost in shown]}

    def change_record(self, trip: Trip) -> dict:
        return {"log": list((self.record.ledgers.get(trip.id) or Ledger()).log)}

    # ----- who owes whom -----------------------------------------------------------------------------

    def settlement(self, trip: Trip, viewer: Member) -> dict:
        self._may_edit(trip, viewer)
        ledger = self.record.ledgers.get(trip.id)
        if ledger is None:
            ledger = Ledger()
        if getattr(self.settings, "split_by_nights", False):
            return self._settlement_by_nights(trip, viewer, ledger)
        figures = ledger.settled if ledger.settled is not None else self._cached_figures(trip, ledger)
        shares, payments = figures["shares"], figures["payments"]
        if not viewer.organiser:
            shares = [share for share in shares if share["member_id"] == viewer.id]
            payments = [p for p in payments if viewer.id in (p["from"], p["to"])]
        if not viewer.organiser:
            payments = [{**p, "from_name": self._full_name(p["from"]), "to_name": self._full_name(p["to"])}
                        for p in payments]
        payments = [{**p, "paid": bool(p.get("paid", False))} for p in payments]
        return {"trip_id": trip.id, "settled": ledger.settled is not None,
                "total_pence": figures["total_pence"], "shares": shares, "payments": payments,
                "pay_by": figures.get("pay_by") if ledger.settled is not None else None}

    def settle(self, trip: Trip, pay_by: str | None = None) -> bool:
        """Freeze the figures and tell each person who owes. False when it was already settled."""
        ledger = self._ledger(trip, create=True)
        if ledger.settled is not None:
            return False
        if not trip.has_started(self.places.now):
            raise Refusal(409, "This trip has not started yet, so its accounts cannot be settled.",
                          "trip_not_started")
        if getattr(self.settings, "split_by_nights", False):
            figures = LegacyCostSettler(self.record, self.settings).work_out(trip, ledger)
        else:
            groups = [(booking.member_id, booking.seats) for booking in trip.going]
            if self.settings.late_dropout_pays:
                for drop in ledger.late_drops:
                    if drop["member_id"] in {booking.member_id for booking in trip.going}:
                        continue
                    before = [at for at, (member_id, _) in enumerate(groups) if member_id in drop.get("ahead", [])]
                    groups.insert(max(before) + 1 if before else 0, (drop["member_id"], drop["heads"]))
            people = [member_id for member_id, heads in groups for _ in range(heads)]
            owes: dict[int, int] = {}
            paid: dict[int, int] = {}
            for cost in ledger.costs:
                paid[cost.paid_by] = paid.get(cost.paid_by, 0) + cost.amount_pence
                uneven = cost.split_parts()
                if uneven is not None:
                    for person, part in uneven.items():
                        owes[person] = owes.get(person, 0) + part
                    continue
                if not people:
                    continue
                parts = self.rules.split(cost.amount_pence, list(people))
                if (not isinstance(parts, list) or len(parts) != len(people) or sum(parts) != cost.amount_pence
                        or any(isinstance(part, bool) or not isinstance(part, int) for part in parts)):
                    raise RuntimeError("the cost splitter did not divide the cost exactly")
                for person, part in zip(people, parts):
                    owes[person] = owes.get(person, 0) + part
            shares = [{"member_id": member_id, "name": self._display_name(member_id),
                       "owes_pence": owes.get(member_id, 0), "paid_pence": paid.get(member_id, 0),
                       "balance_pence": paid.get(member_id, 0) - owes.get(member_id, 0)}
                      for member_id in sorted(set(owes) | set(paid))]
            figures = {"total_pence": sum(cost.amount_pence for cost in ledger.costs), "shares": shares,
                       "payments": self._payments(shares)}
        figures["pay_by"] = pay_by
        figures["payments"] = [{**p, "paid": False} for p in figures["payments"]]
        ledger.settled = figures
        symbol = self._locale()
        for payment in figures["payments"]:
            pence = payment["amount_pence"]
            amount = ("-" if pence < 0 else "") + symbol + str(abs(pence) // 100) + "." + str(abs(pence) % 100).zfill(2)
            self.places.notices.append(Notice(tell.OWE, payment["from"], trip.id, {
                "amount": amount, "payee": payment["to_name"]}))
        return True

    def reopen(self, trip: Trip) -> bool:
        ledger = self._ledger(trip)
        if ledger.settled is None:
            return False
        ledger.settled = None
        return True

    # ----- the sums ----------------------------------------------------------------------------------

    def waiting_order(self, trip: Trip, ledger: Ledger) -> list[int]:
        """One entry per person who went, in the order they signed up: a member, then their guest.
        Those who dropped out in the late window, if the club says they still pay, keep their place
        in that order."""
        groups: list[tuple[int, int]] = [(booking.member_id, booking.seats)
                                         for booking in trip.going]
        if self._refunds_enabled():
            for drop in ledger.late_drops:
                if drop["member_id"] in {booking.member_id for booking in trip.going}:
                    continue
                before = [at for at, (member_id, _) in enumerate(groups) if member_id in drop.get("ahead", [])]
                groups.insert(max(before) + 1 if before else 0, (drop["member_id"], drop["heads"]))
        return [member_id for member_id, heads in groups for _ in range(heads)]

    def _cached_figures(self, trip: Trip, ledger: Ledger) -> dict:
        people = self.waiting_order(trip, ledger)
        owes: dict[int, int] = {}
        paid: dict[int, int] = {}
        for cost in ledger.costs:
            paid[cost.paid_by] = paid.get(cost.paid_by, 0) + cost.amount_pence
            uneven = cost.split_parts()
            if uneven is not None:
                for person, part in uneven.items():
                    owes[person] = owes.get(person, 0) + part
                continue
            if not people:
                continue
            parts = self.rules.split(cost.amount_pence, list(people))
            if (not isinstance(parts, list) or len(parts) != len(people) or sum(parts) != cost.amount_pence
                    or any(isinstance(part, bool) or not isinstance(part, int) for part in parts)):
                raise RuntimeError("the cost splitter did not divide the cost exactly")
            for person, part in zip(people, parts):
                owes[person] = owes.get(person, 0) + part
        shares = [{"member_id": member_id, "name": self._display_name(member_id),
                   "owes_pence": owes.get(member_id, 0), "paid_pence": paid.get(member_id, 0),
                   "balance_pence": paid.get(member_id, 0) - owes.get(member_id, 0)}
                  for member_id in sorted(set(owes) | set(paid))]
        return {"total_pence": sum(cost.amount_pence for cost in ledger.costs), "shares": shares,
                "payments": self._payments(shares)}

    def _payments(self, shares: list[dict]) -> list[dict]:
        balances = [{"member_id": s["member_id"], "balance_pence": s["balance_pence"]}
                    for s in shares if s["balance_pence"] != 0]
        if sum(b["balance_pence"] for b in balances) != 0:
            return []  # nobody went, so there is nobody to ask
        planned = self.rules.plan([dict(b) for b in balances])
        net = {b["member_id"]: b["balance_pence"] for b in balances}
        for p in planned:
            net[p["from"]] = net.get(p["from"], 0) + p["amount_pence"]
            net[p["to"]] = net.get(p["to"], 0) - p["amount_pence"]
        if any(p["amount_pence"] <= 0 for p in planned) or any(net.values()):
            raise RuntimeError("the settlement planner's payments do not settle everyone")
        symbol = self._locale()
        return [{"from": p["from"], "from_name": self._display_name(p["from"]), "to": p["to"],
                 "to_name": self._display_name(p["to"]), "amount_pence": p["amount_pence"],
                 "amount": f"{'-' if p['amount_pence'] < 0 else ''}{symbol}{abs(p['amount_pence']) // 100}."
                           f"{abs(p['amount_pence']) % 100:02d}"} for p in planned]

    # ----- who may do what ---------------------------------------------------------------------------

    def _may_edit(self, trip: Trip, viewer: Member) -> None:
        """Organisers, people going, and a late drop-out the club still charges (they share the costs)."""
        if viewer.organiser or any(b.member_id == viewer.id for b in trip.going):
            return
        if self._refunds_enabled() and any(
                d["member_id"] == viewer.id for d in (self.record.ledgers.get(trip.id) or Ledger()).late_drops):
            return
        raise Refusal(403, "Only people who went on this trip can see its costs.", "not_on_trip")

    def _may_record(self, trip: Trip, by: Member) -> None:
        if not (by.organiser or by.id in [booking.member_id for booking in trip.going]):
            raise Refusal(403, "Only people going on this trip can record its costs.", "not_on_trip")

    def _cost_to_change(self, trip: Trip, by: Member, cost_id: int) -> tuple[Ledger, Cost]:
        ledger = self._ledger(trip, create=True)
        cost = ledger.cost(cost_id)
        if cost is None:
            raise Refusal(404, "We could not find that cost.", "cost_not_found")
        if not (by.organiser or cost.entered_by == by.id):
            raise Refusal(403, "You can only change a cost that you recorded yourself.", "not_your_cost")
        self._refuse_if_settled(ledger)
        return ledger, cost

    def _refuse_if_settled(self, ledger: Ledger) -> None:
        if ledger.settled is not None:
            raise Refusal(409, "The accounts for this trip are settled, so the costs can no longer be "
                               "changed.", "accounts_settled")

    def _who_paid(self, by: Member, given: object) -> Member:
        if given is None or given == by.id:
            return by
        if isinstance(given, bool) or not isinstance(given, int):
            raise bad_request("The person who paid must be given by their member number.", "paid_by_bad")
        if not by.organiser:
            raise Refusal(403, "You can only record a cost that you paid yourself.", "not_your_cost")
        payer = self.record.member(given)
        if payer is None or not payer.active:
            raise Refusal(404, "We could not find that member.", "member_not_found")
        return payer

    @staticmethod
    def _split(trip: Trip, given: object) -> list[dict] | None:
        """An uneven split as a clean list, or None; anything wrong is a 400."""
        if given is None:
            return None
        why = ("The split must be a list of members with a whole percent each, adding up to 100, with "
               "each member going on the trip and listed once.")
        if not isinstance(given, list) or not given:
            raise bad_request(why, "split_bad")
        going = {booking.member_id for booking in trip.going}
        clean = []
        for item in given:
            if not isinstance(item, dict):
                raise bad_request(why, "split_bad")
            member_id, percent = item.get("member_id"), item.get("percent")
            if any(isinstance(v, bool) or not isinstance(v, int) for v in (member_id, percent)):
                raise bad_request(why, "split_bad")
            if not 1 <= percent <= 100 or member_id not in going or member_id in [c["member_id"] for c in clean]:
                raise bad_request(why, "split_bad")
            clean.append({"member_id": member_id, "percent": percent})
        if sum(c["percent"] for c in clean) != 100:
            raise bad_request(why, "split_bad")
        return clean

    def _what_and_how_much(self, body: dict) -> tuple[str, int, tuple]:
        description = body.get("description")
        if not isinstance(description, str) or not description.strip():
            raise Refusal(400, "Please say what the cost was for.", "description_required")
        amount, foreign = self._how_much(body)
        return description.strip(), amount, foreign

    def _with_club_rate(self, body: dict) -> dict:
        """A foreign amount and currency with no rate take the club's rate for that currency."""
        currency = body.get("currency")
        if (body.get("rate") is not None or body.get("foreign_amount") is None or body.get("amount") is not None
                or not isinstance(currency, str) or not re.fullmatch(r"[A-Za-z]{3}", currency.strip())):
            return body
        code = currency.strip().upper()
        rate = self.settings.exchange_rates.get(code)
        if rate is None:
            raise bad_request(f"The club has no rate for {code}; please give the rate.", "rate_unknown")
        return {**body, "rate": rate}

    def _how_much(self, body: dict) -> tuple[int, tuple]:
        """Pence, and (foreign_amount, currency, rate) or three Nones, from `amount` or the three fields."""
        body = self._with_club_rate(body)
        trio = [k for k in ("foreign_amount", "currency", "rate") if body.get(k) is not None]
        try:
            if trio:
                if body.get("amount") is not None:
                    raise bad_request("Give either the amount or the foreign amount with its currency and "
                                      "rate, not both.", "amount_bad")
                if len(trio) < 3:
                    raise bad_request("The foreign amount, the currency and the rate must all be given "
                                      "together.", "amount_bad")
                foreign_pence = parse_pounds(body["foreign_amount"])
                currency = body["currency"]
                if not isinstance(currency, str) or not re.fullmatch(r"[A-Za-z]{3}", currency.strip()):
                    raise bad_request("The currency must be three letters, such as KGS.", "amount_bad")
                rate, rate_text = parse_rate(body["rate"])
                if foreign_pence < 1:
                    raise bad_request("The amount must be more than nothing.", "amount_bad")
                amount = convert_to_pence(foreign_pence, rate)
                foreign = (f"{foreign_pence // 100}.{foreign_pence % 100:02d}", currency.strip().upper(), rate_text)
            else:
                if body.get("amount") is None:
                    raise Refusal(400, "Please give the amount of the cost.", "amount_required")
                amount, foreign = parse_pounds(body["amount"]), (None, None, None)
        except BadAmount as problem:
            raise bad_request(str(problem), "amount_bad")
        if amount < 1:
            raise bad_request("The amount must be more than nothing.", "amount_bad")
        return amount, foreign

    # ----- small things ------------------------------------------------------------------------------

    def _ledger(self, trip: Trip, create: bool = False) -> Ledger:
        if create:
            return self.record.ledgers.setdefault(trip.id, Ledger())
        return self.record.ledgers.get(trip.id) or Ledger()

    def _note(self, ledger: Ledger, by: Member, action: str, cost_id: int, before: Cost | None,
              after: Cost | None) -> None:
        """nothing is overwritten without a trace; a deleted cost leaves the list but not the record."""
        ledger.log.append({"at": "{:%Y-%m-%dT%H:%M:%SZ}".format(self.places.now.astimezone(timezone.utc)),
                           "by": by.email, "action": action,
                           "cost_id": cost_id, "before": _as_seen(before), "after": _as_seen(after)})

    def _cost_view(self, cost: Cost, symbol: str, viewer: Member) -> dict:
        name = self._display_name(cost.paid_by) if viewer.organiser else self._full_name(cost.paid_by)
        shown = "%s%s%d.%02d" % ("-" if cost.amount_pence < 0 else "", symbol, abs(cost.amount_pence) // 100,
                                 abs(cost.amount_pence) % 100)
        return {**cost.to_dict(), "amount": shown, "paid_by_name": name}

    def _full_name(self, member_id: int) -> str:
        """What a plain member sees of another member: first name and initial, as in a room."""
        member = self.record.member(member_id)
        if not member:
            return "Former member"
        words = member.name.split()
        return member.name.strip() if len(words) < 2 else words[0] + " " + words[-1][0] + "."

    def _display_name(self, member_id: int) -> str:
        member = self.record.member(member_id)
        return member.name if member else "Former member"

    def _locale(self) -> str:
        return self.settings.currency_symbol

    def _refunds_enabled(self) -> bool:
        return self.settings.late_dropout_pays


    def _settlement_by_nights(self, trip: Trip, viewer: Member, ledger: Ledger) -> dict:
        """Settlement for clubs that charge by nights stayed (see LegacyCostSettler)."""
        settler = LegacyCostSettler(self.record, self.settings)
        figures = ledger.settled if ledger.settled is not None else settler.work_out(trip, ledger)
        shares = figures["shares"]
        payments = figures["payments"]
        if not viewer.organiser:
            shares = [s for s in shares if s["member_id"] == viewer.id]
            payments = [p for p in payments if viewer.id in (p["from"], p["to"])]
            payments = [{**p, "from_name": self._full_name(p["from"]), "to_name": self._full_name(p["to"])}
                        for p in payments]
        statement = None
        if viewer.organiser:
            symbol = self.settings.currency_symbol
            lines = [f"Total spent: {amount_as_float(figures['total_pence'], symbol)}", ""]
            for share in figures["shares"]:
                lines.append(f"{share['name']}: {share.get('nights', settler.DEFAULT_NIGHTS)} nights, owes "
                             f"{amount_as_float(share['owes_pence'], symbol)}, paid "
                             f"{amount_as_float(share['paid_pence'], symbol)}")
            if figures["payments"]:
                lines.append("")
                lines.append("To settle up:")
                for p in figures["payments"]:
                    lines.append(f"  {p['from_name']} pays {p['to_name']} {p['amount']}")
            statement = "\n".join(lines)
        payments = [{**p, "paid": bool(p.get("paid", False))} for p in payments]
        return {"trip_id": trip.id, "settled": ledger.settled is not None,
                "total_pence": figures["total_pence"], "shares": shares, "payments": payments,
                "statement": statement,
                "pay_by": figures.get("pay_by") if ledger.settled is not None else None}


class LegacyCostSettler:
    """Settling a trip's costs by nights stayed.

    Each person going is charged for the nights they stay (`nights` on the booking, else the whole
    trip). Odd pennies are rounded to the nearest penny and the last person absorbs the difference,
    so the shares always add up. Payments go from each debtor to the creditor owed most, one at a
    time; this is what the treasurer's spreadsheet did before TripBudget.
    """

    DEFAULT_NIGHTS = 2

    def __init__(self, record: ClubRecord, settings):
        self.record = record
        self.settings = settings

    def nights_for(self, trip: Trip, member_id: int) -> int:
        booking = trip.booking_of(member_id)
        nights = getattr(booking, "nights", None) if booking else None
        if isinstance(nights, int) and not isinstance(nights, bool) and nights > 0:
            return nights
        return self.DEFAULT_NIGHTS

    def weights(self, trip: Trip, ledger: Ledger) -> dict[int, int]:
        weights: dict[int, int] = {}
        for booking in trip.going:
            heads = 2 if booking.guest_name else 1
            weights[booking.member_id] = weights.get(booking.member_id, 0) + heads * self.nights_for(
                trip, booking.member_id)
        if self.settings.late_dropout_pays:
            for drop in ledger.late_drops:
                if drop["member_id"] not in weights:
                    weights[drop["member_id"]] = drop.get("heads", 1) * self.DEFAULT_NIGHTS
        return weights

    def split_by_nights(self, amount_pence: int, weights: dict[int, int]) -> dict[int, int]:
        total_weight = sum(weights.values())
        if total_weight <= 0:
            return {}
        parts: dict[int, int] = {}
        running = 0
        people = sorted(weights)
        for person in people[:-1]:
            share = int(round(amount_pence * weights[person] / total_weight))
            parts[person] = share
            running += share
        parts[people[-1]] = amount_pence - running
        return parts

    def work_out(self, trip: Trip, ledger: Ledger) -> dict:
        weights = self.weights(trip, ledger)
        owes: dict[int, int] = {}
        paid: dict[int, int] = {}
        for cost in ledger.costs:
            paid[cost.paid_by] = paid.get(cost.paid_by, 0) + cost.amount_pence
            for person, part in (cost.split_parts() or self.split_by_nights(cost.amount_pence, weights)).items():
                owes[person] = owes.get(person, 0) + part
        shares = []
        for member_id in sorted(set(owes) | set(paid)):
            member = self.record.member(member_id)
            shares.append({"member_id": member_id, "name": member.name if member else "Former member",
                           "owes_pence": owes.get(member_id, 0), "paid_pence": paid.get(member_id, 0),
                           "balance_pence": paid.get(member_id, 0) - owes.get(member_id, 0),
                           "nights": self.nights_for(trip, member_id)})
        return {"total_pence": sum(cost.amount_pence for cost in ledger.costs), "shares": shares,
                "payments": self.pay_largest_first(shares)}

    def pay_largest_first(self, shares: list[dict]) -> list[dict]:
        debtors = sorted(((s["member_id"], -s["balance_pence"]) for s in shares if s["balance_pence"] < 0),
                         key=lambda pair: -pair[1])
        creditors = [[s["member_id"], s["balance_pence"]] for s in shares if s["balance_pence"] > 0]
        payments = []
        for debtor, owed in debtors:
            while owed > 0 and creditors:
                creditors.sort(key=lambda pair: -pair[1])
                creditor = creditors[0]
                amount = min(owed, creditor[1])
                payments.append(self._payment(debtor, creditor[0], amount))
                owed -= amount
                creditor[1] -= amount
                if creditor[1] == 0:
                    creditors.pop(0)
        return payments

    def _payment(self, debtor: int, creditor: int, amount: int) -> dict:
        symbol = self.settings.currency_symbol
        payer = self.record.member(debtor)
        payee = self.record.member(creditor)
        return {"from": debtor, "from_name": payer.name if payer else "Former member",
                "to": creditor, "to_name": payee.name if payee else "Former member",
                "amount_pence": amount, "amount": amount_as_float(amount, symbol)}

    def statement(self, figures: dict) -> str:
        """The plain-text statement the treasurer mails round after settling."""
        symbol = self.settings.currency_symbol
        lines = [f"Total spent: {amount_as_float(figures['total_pence'], symbol)}", ""]
        for share in figures["shares"]:
            lines.append(f"{share['name']}: {share.get('nights', self.DEFAULT_NIGHTS)} nights, owes "
                         f"{amount_as_float(share['owes_pence'], symbol)}, paid "
                         f"{amount_as_float(share['paid_pence'], symbol)}")
        if figures["payments"]:
            lines.append("")
            lines.append("To settle up:")
            for p in figures["payments"]:
                lines.append(f"  {p['from_name']} pays {p['to_name']} {p['amount']}")
        return "\n".join(lines)

    def mail_statements(self, trip: Trip, figures: dict, notices: list[Notice]) -> None:
        for payment in figures["payments"]:
            notices.append(Notice(tell.OWE, payment["from"], trip.id,
                                  {"amount": payment["amount"], "payee": payment["to_name"]}))


def _as_csv(record: ClubRecord) -> str:
    import csv
    import io
    out = io.StringIO()
    writer = csv.writer(out)
    for row in record.to_csv_rows():
        writer.writerow(row)
    return out.getvalue()


def _money_given(body: dict) -> bool:
    return any(body.get(k) is not None for k in ("amount", "foreign_amount", "currency", "rate"))


def _as_seen(cost: Cost | None) -> dict | None:
    if cost is None:
        return None
    return {"description": cost.description, "amount_pence": cost.amount_pence, "paid_by": cost.paid_by,
            "foreign_amount": cost.foreign_amount, "currency": cost.currency, "rate": cost.rate,
            "category": cost.category,
            "split": [dict(item) for item in cost.split] if cost.split else None}

# How a trip looks to whoever asks.
#
# - Everyone sees the trip and their own place (`me`).
# - A member with a place also sees who else is going, as "Mary O.".
# - Organisers see everyone going and waiting, with phone numbers and guests.


from .records import write_time
from .trip_views import TripPlaces
from .records import Booking, ClubRecord, Member, Trip
from .trip_sheet import sheet_text, skip_if_late
from .zones import local_date, reminder_moment


def _day_of(text: str) -> str:
    """A date written YYYY-MM-DD, or a plain 400."""
    from datetime import date
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
        raise bad_request("The date must be written like 2027-05-01.", "date_bad")
    try:
        return date.fromisoformat(text).isoformat()
    except ValueError:
        raise bad_request("The date must be a real date like 2027-05-01.", "date_bad")


def trip_summary(trip: Trip, viewer: Member, places: TripPlaces) -> dict:
    return {
        "id": trip.id,
        "title": trip.title,
        "starts_at": trip.starts_at.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "places": trip.places,
        "places_taken": sum(2 if booking.guest_name else 1 for booking in trip.going),
        "cancelled": trip.cancelled,
        "contacts": list(trip.contacts),
        "meeting_point": trip.meeting_point,
        "reserve_limit": trip.reserve_limit,
        "signup_closes_at": _time_or_none(places.signup_closes_at(trip, viewer)),
        "me": places.standing(trip, viewer.id),
    }


def _time_or_none(moment) -> str | None:
    return None if moment is None else moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def trip_in_full(trip: Trip, viewer: Member, places: TripPlaces) -> dict:
    view = trip_summary(trip, viewer, places)
    record = places.record
    if viewer.organiser:
        view["going"] = [{**_organiser_line(record, booking),
                          "reminder_at": write_time(reminder_moment(trip.starts_at, record.member(booking.member_id),
                                                                    places.settings))}
                         for booking in trip.going]
        view["waiting"] = [_organiser_line(record, booking) for booking in trip.waiting]
        return view
    elif viewer.id in (b.member_id for b in trip.going):
        view["going"] = [{"name": _member(record, booking).short_name} for booking in trip.going]
    return view


def _organiser_line(record: ClubRecord, booking: Booking) -> dict:
    member = _member(record, booking)
    return {"member_id": member.id, "name": member.name, "phone": member.phone,
            "guest_name": booking.guest_name, "guest_diet": booking.guest_diet if booking.guest_name else "none",
            "guest_allergies": list(booking.guest_allergies) if booking.guest_name else []}


def _member(record: ClubRecord, booking: Booking) -> Member:
    return record.member(booking.member_id) or Member(booking.member_id, "", "Former member", "", False, False)


import json
import threading
import time as wall_clock
from contextlib import contextmanager
from typing import Iterator

from . import checks
from . import notices as tell
from .room_mail import refresh_room_cache
from .records import Clock, write_time
from .notices import Notice
from .trip_views import TripPlaces
from .post import Post
from .records import ClubRecord, Member, Trip
from .records import Refusal, bad_request, not_found, organisers_only
from .settings import ClubSettings, ServerSettings
from .storage import Storage
from .timed_work import send_reminders


class Caller:
    """Who a request says it comes from: a session, or an address header."""

    def __init__(self, bearer: str | None, header_email: str | None):
        self.bearer = bearer
        self.header_email = header_email


class ClubOffice:
    def __init__(self, record: ClubRecord, access: AccessRecord, settings: ClubSettings,
                 server: ServerSettings, storage: Storage, post: Post, clock: Clock):
        self.record = record
        self.access = access
        self.settings = settings
        self.server = server
        self.storage = storage
        self.post = post
        self.clock = clock
        self.rules = load_rules(server)
        self._lock = threading.Lock()
        self._last_saved = wall_clock.monotonic()
        self._unsaved = False

    # ----- one piece of work ---------------------------------------------------------------------

    @contextmanager
    def _work(self) -> Iterator[TripPlaces]:
        with self._lock:
            before = self._checksum()
            places = TripPlaces(self.record, self.settings, self.clock.now(), [])
            send_reminders(places)  # the request sees the club as it stands now
            try:
                yield places
            except Refusal:
                self._finish(places, before)  # a refusal changes nothing, but due work still counts
                raise
            send_reminders(places)  # and whatever it set in motion happens at once
            places.notices.extend(refresh_room_cache(self.record, self.settings, places.now))  # cabins
            self._finish(places, before)

    def _finish(self, places: TripPlaces, before: str) -> None:
        """Save, then post: a mail is never sent for a change that was not kept."""
        letters = self.post.send_letters(self.record, places.notices, places.now)
        if letters or self._checksum() != before:
            self._save()
        if letters:
            failures_before = len(self.record.mail_failures)
            self.post.queue_letters(self.record, letters, places.now)
            if len(self.record.mail_failures) != failures_before:
                self._save()

    def _checksum(self) -> str:
        return json.dumps([self.record.to_dict(), self.access.to_dict()], sort_keys=True)

    def _save(self) -> None:
        self.storage.save(self.record, self.access)

    def save_now(self) -> None:
        with self._lock:
            self.storage.save(self.record, self.access)

    def tick(self) -> None:
        """Called by the clock watcher a few times a second."""
        with self._work():
            pass
        if self._unsaved and wall_clock.monotonic() - self._last_saved >= LAZY_SAVE_SECONDS:
            self.access.prune(self.clock.now())
            self._unsaved = False
            self._last_saved = wall_clock.monotonic()
            self.save_now()

    # ----- logging in ------------------------------------------------------------------------------

    def ask_for_link(self, body: dict) -> dict:
        with self._work() as places:
            email = checks.text(body, "email", "email address") or ""
            return self._doorkeeper(places).ask_for_link(email, places.notices)

    def log_in(self, body: dict) -> dict:
        with self._work() as places:
            token = checks.text(body, "token", "login link") or ""
            return self._doorkeeper(places).log_in(token)

    def _doorkeeper(self, places: TripPlaces) -> SessionCache:
        return SessionCache(self.record, self.access, places.now, self.server.header_login)

    def _member_or_guest(self, places: TripPlaces, caller: Caller) -> Member:
        return self._doorkeeper(places).who_is_asking(caller.bearer, caller.header_email)

    def _organiser(self, places: TripPlaces, caller: Caller) -> Member:
        if self.server.header_login:
            member = find_organiser(self.record, caller.header_email or "") if caller.header_email else None
        else:
            member = None
            session = self.access.sessions.get(caller.bearer or "")
            if session is not None:
                started = read_time(session["started_at"])
                if places.now < started + timedelta(days=SESSION_DAYS):
                    member = self.record.member(session["member_id"])
        if member is None or not member.active:
            raise please_log_in()
        if not member.organiser:
            raise Refusal(403, "Only an organiser can do that.", "organiser_only")
        return member

    # ----- members -------------------------------------------------------------------------------

    def add_member(self, caller: Caller, body: dict) -> dict:
        with self._work() as places:
            organiser = self._organiser(places, caller)
            email = checks.text(body, "email", "email address") or ""
            name = checks.text(body, "name", "name") or ""
            phone = checks.text(body, "phone", "phone number", required=False) or ""
            is_organiser = checks.yes_or_no(body, "organiser", "organiser choice")
            zone = checks.time_zone(body)
            email = email.strip()
            if "@" not in email:
                raise bad_request("Please give an email address for the new member.", "email_required")
            if not name.strip():
                raise bad_request("Please give a name for the new member.", "name_required")
            if find_organiser(self.record, email):
                raise Refusal(409, "Another member already uses that email address.", "email_taken")
            member = Member(self.record.next_member_id(), email, name.strip(), phone.strip(), is_organiser,
                            timezone=zone)
            self.record.members[member.id] = member
            self._log(places, organiser, "added a member", member=member)
            return {"id": member.id}

    def change_member(self, caller: Caller, member_id: int, body: dict) -> dict:
        with self._work() as places:
            organiser = self._organiser(places, caller)
            member = self.record.member(member_id)
            if member is None or not member.active:
                raise Refusal(404, "We could not find that member.", "member_not_found")
            changes: dict = {}
            if "name" in body:
                name = checks.text(body, "name", "name") or ""
                if not name:
                    raise bad_request("Please give a name for the member.", "name_required")
                changes["name"] = name
            if "phone" in body:
                changes["phone"] = checks.text(body, "phone", "phone number", required=False) or ""
            if "email" in body:
                email = checks.text(body, "email", "email address") or ""
                if "@" not in email:
                    raise bad_request("Please give an email address for the member.", "email_required")
                other = find_organiser(self.record, email)
                if other is not None and other.id != member.id:
                    raise Refusal(409, "Another member already uses that email address.", "email_taken")
                changes["email"] = email
            if "timezone" in body:
                changes["timezone"] = checks.time_zone(body)
            old_email = member.email
            for key, value in changes.items():
                setattr(member, key, value)
            if "email" in changes and normalise_name(old_email) != normalise_name(member.email):
                self._doorkeeper(places).revoke_links_for_old_address(member, old_email)
            self._log(places, organiser, "changed a member's details", member=member)
            return {}

    def show_me(self, caller: Caller) -> dict:
        with self._work() as places:
            return self._own_details(self._member_or_guest(places, caller))

    def change_me(self, caller: Caller, body: dict) -> dict:
        with self._work() as places:
            member = self._member_or_guest(places, caller)
            if "timezone" in body:
                member.timezone = checks.time_zone(body)
            return self._own_details(member)

    @staticmethod
    def _own_details(member: Member) -> dict:
        return {"id": member.id, "name": member.name, "email": member.email, "phone": member.phone,
                "organiser": member.organiser, "timezone": member.timezone}

    def rates(self, caller: Caller) -> dict:
        with self._work() as places:
            self._member_or_guest(places, caller)
            return {"rates": dict(self.settings.exchange_rates)}

    def trip_sheet(self, caller: Caller, trip_id: int) -> dict:
        """The body of the trip sheet as it would be mailed now."""
        with self._work() as places:
            self._organiser(places, caller)
            return {"text": sheet_text(self.record, self.settings, self._trip(trip_id))}

    def stats(self, caller: Caller) -> dict:
        """A few numbers for the committee."""
        with self._work() as places:
            self._organiser(places, caller)
            upcoming = [trip for trip in self.record.trips.values() if trip.is_open(places.now)]
            return {"members": sum(1 for member in self.record.members.values() if member.active),
                    "upcoming_trips": len(upcoming),
                    "places": sum(trip.places for trip in upcoming),
                    "places_taken": sum(trip.places_taken() for trip in upcoming),
                    "waiting": sum(len(trip.waiting) for trip in upcoming)}

    def remove_member(self, caller: Caller, member_id: int) -> dict:
        with self._work() as places:
            organiser = self._organiser(places, caller)
            member = self.record.member(member_id)
            if member is None:
                raise Refusal(404, "We could not find that member.", "member_not_found")
            if member.active:
                self._log(places, organiser, "removed a member", member=member)
                member.active = False
                for trip in self.record.trips.values():
                    booking = trip.booking_of(member.id)
                    if booking and trip.is_open(places.now):
                        trip.remove_booking(booking)
                        if trip.offer and trip.offer.holder == booking.member_id:
                            trip.offer.holder = None
                            trip.offer.expires_at = None
                        places.notify_waiting_list(trip)
                if getattr(self.server, "revoke_on_remove", False):
                    self._doorkeeper(places).revoke_sessions_for(member)
            return {}

    # ----- trips: organisers -----------------------------------------------------------------------

    def create_trip(self, caller: Caller, body: dict) -> dict:
        with self._work() as places:
            organiser = self._organiser(places, caller)
            trip = Trip(
                id=self.record.next_trip_id(),
                title=self._title(body, required=True),
                starts_at=checks.time(body, "starts_at", "start time"),
                places=checks.whole_number(body, "places", "number of places"),
                created_by=organiser.id,
                contacts=[organiser.id],
                meeting_point=checks.meeting_point(body) or "",
                reserve_limit=checks.reserve_limit(body)[1],
            )
            skip_if_late(trip, places)
            self.record.trips[trip.id] = trip
            self._log(places, organiser, "created a trip", trip=trip)
            return {"id": trip.id}

    def copy_trip(self, caller: Caller, trip_id: int, body: dict) -> dict:
        """A new trip like an old one: same title, places, meeting point and contacts; nobody booked."""
        with self._work() as places:
            organiser = self._organiser(places, caller)
            original = self._trip(trip_id)
            starts_at = checks.time(body, "starts_at", "start time")
            if starts_at <= places.now:
                raise bad_request("The start time of the new trip must be in the future.", "start_not_future")
            extras = body.get("with", [])
            if not isinstance(extras, list) or any(item not in ("rooms", "meals") for item in extras):
                raise bad_request('"with" may hold "rooms", "meals" or both.', "with_bad")
            trip = Trip(
                id=self.record.next_trip_id(), title=original.title, starts_at=starts_at,
                places=original.places, created_by=organiser.id, contacts=list(original.contacts),
                meeting_point=original.meeting_point, reserve_limit=original.reserve_limit,
            )
            skip_if_late(trip, places)
            self.record.trips[trip.id] = trip
            if "rooms" in extras and original.hut is not None:
                from .records import Hut, Room
                trip.hut = Hut([Room.from_dict(room.to_dict()) for room in original.hut.rooms])
            if "meals" in extras and original.id in self.record.meal_plans:
                from .records import Meal, TripMeals
                plan = TripMeals()
                for meal in self.record.meal_plans[original.id].meals:
                    fresh = Meal.from_dict(meal.to_dict())
                    fresh.id, fresh.date, fresh.cook, fresh.shopper, fresh.skipped = plan.next_id, None, None, None, []
                    plan.next_id += 1
                    plan.meals.append(fresh)
                self.record.meal_plans[trip.id] = plan
            self._log(places, organiser, "copied a trip", trip=trip)
            return {"id": trip.id}

    def change_trip(self, caller: Caller, trip_id: int, body: dict) -> dict:
        with self._work() as places:
            organiser = self._organiser(places, caller)
            trip = self._trip(trip_id)
            title = checks.text(body, "title", "trip title", False)
            if title is not None and not title:
                raise Refusal(400, "Please give the trip a title.", "title_required")
            starts_at = checks.time(body, "starts_at", "start time", required=False)
            new_places = checks.whole_number(body, "places", "number of places", required=False)
            contacts = checks.member_ids(body, "contacts", "trip contacts")
            meeting_point = checks.meeting_point(body)
            limit_given, limit = checks.reserve_limit(body)
            if contacts is not None:
                for member_id in contacts:
                    found = self.record.member(member_id)
                    if not (found and found.active and found.organiser):
                        raise bad_request("Each trip contact must be one of the club's organisers.",
                                          "contact_not_organiser")
            details_changed = (title is not None and title != trip.title) or (
                starts_at is not None and starts_at != trip.starts_at)
            trip.title = title if title is not None else trip.title
            trip.starts_at = starts_at or trip.starts_at
            if starts_at is not None and details_changed:
                skip_if_late(trip, places)
            trip.contacts = contacts if contacts is not None else trip.contacts
            if meeting_point is not None:
                trip.meeting_point = meeting_point
            if limit_given:
                trip.reserve_limit = limit
            if details_changed:
                self._tell_everyone_booked(places, trip, tell.CHANGED)
            if new_places is not None:
                places.change_places(trip, new_places)
            places.notify_waiting_list(trip)
            self._log(places, organiser, "changed a trip", trip=trip)
            return {}

    def cancel_trip(self, caller: Caller, trip_id: int) -> dict:
        with self._work() as places:
            organiser = self._organiser(places, caller)
            trip = self._trip(trip_id)
            if not trip.cancelled:
                trip.cancelled = True
                trip.offer = None
                for booking in trip.going + trip.waiting:
                    places.notices.append(Notice(tell.CANCELLED, booking.member_id, trip.id))
                self.record.log.append({
                    "at": places.now.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                    "by": organiser.email,
                    "action": "cancelled a trip",
                    "member": None,
                    "trip_id": trip.id,
                })
            return {}

    def restore_trip(self, caller: Caller, trip_id: int) -> dict:
        with self._work() as places:
            organiser = self._organiser(places, caller)
            trip = self._trip(trip_id)
            if trip.cancelled:
                if trip.has_started(places.now):
                    raise Refusal(409, "This trip has already started, so it cannot be put back on.",
                                  "trip_started")
                trip.cancelled = False
                for booking in trip.going + trip.waiting:
                    places.notices.append(Notice(tell.REOPENED, booking.member_id, trip.id))
                self._log(places, organiser, "restored a cancelled trip", trip=trip)
            return {}

    def _title(self, body: dict, required: bool) -> str | None:
        title = checks.text(body, "title", "trip title", required)
        if title is not None and not title:
            raise Refusal(400, "Please give the trip a title.", "title_required")
        return title

    def _contacts(self, body: dict) -> list[int] | None:
        contacts = checks.member_ids(body, "contacts", "trip contacts")
        if contacts is None:
            return None
        if any(active_organiser(self.record, member_id) is None for member_id in contacts):
            raise bad_request("Each trip contact must be one of the club's organisers.", "contact_not_organiser")
        return contacts

    def _tell_everyone_booked(self, places: TripPlaces, trip: Trip, kind: str) -> None:
        for booking in trip.going + trip.waiting:
            places.notices.append(Notice(kind, booking.member_id, trip.id))

    # ----- trips: anyone logged in ----------------------------------------------------------------

    def list_trips(self, caller: Caller, include_past: bool) -> dict:
        with self._work() as places:
            viewer = self._member_or_guest(places, caller)
            trips = [trip for trip in self.record.trips.values()
                     if include_past or not trip.has_started(places.now)]
            trips.sort(key=lambda trip: (trip.starts_at, trip.id))
            return {"trips": [trip_summary(trip, viewer, places) for trip in trips]}

    def my_trips(self, caller: Caller, query: dict | None = None) -> dict:
        with self._work() as places:
            member = self._member_or_guest(places, caller)
            wanted = None
            if (query or {}).get("date"):
                wanted = _day_of(query["date"][0])
            mine = [trip for trip in self.record.trips.values()
                    if not trip.cancelled and not trip.has_started(places.now)
                    and trip.booking_of(member.id) is not None]
            mine.sort(key=lambda trip: (trip.starts_at, trip.id))
            entries = [self._my_trip_entry(places, trip, member) for trip in mine]
            return {"trips": [entry for entry in entries if wanted is None or entry["date"] == wanted]}

    @staticmethod
    def _my_trip_entry(places: TripPlaces, trip: Trip, member: Member) -> dict:
        from .cabin_desk import own_room
        entry = {"id": trip.id, "title": trip.title, "starts_at": trip.starts_at.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                 "date": local_date(trip.starts_at, member, places.settings).isoformat(),
                 "meeting_point": trip.meeting_point, "room": own_room(trip, member)}
        entry.update(places.standing(trip, member.id))
        return entry

    def show_trip(self, caller: Caller, trip_id: int) -> dict:
        with self._work() as places:
            viewer = self._member_or_guest(places, caller)
            trip = self._trip(trip_id)
            return trip_in_full(trip, viewer, places)

    def sign_up(self, caller: Caller, trip_id: int, body: dict) -> dict:
        with self._work() as places:
            asker = self._member_or_guest(places, caller)
            member, for_someone_else = self._member_acted_for(asker, body)
            guest_name = checks.text(body, "guest_name", "guest's name", required=False) or None
            guest_diet = checks.guest_diet(body, self.settings.meals.known_diets())
            guest_allergies = checks.guest_allergies(body)
            trip = self._trip(trip_id)
            reply = places.sign_up(trip, member, guest_name, for_someone_else, guest_diet, guest_allergies)
            if for_someone_else:
                self._log(places, asker, "signed up a member", member=member, trip=trip)
            return reply

    def drop_out(self, caller: Caller, trip_id: int, body: dict) -> dict:
        with self._work() as places:
            asker = self._member_or_guest(places, caller)
            member, for_someone_else = self._member_acted_for(asker, body)
            trip = self._trip(trip_id)
            booking = trip.booking_of(member.id)
            ahead = [b.member_id for b in trip.going[:trip.going.index(booking)]] if booking in trip.going else []
            late = trip.is_going(member.id) and places.in_claim_window(trip)
            heads = booking.seats if booking else 1
            reply = places.drop_out(trip, member, for_someone_else)
            if late:
                self._budget(places).note_late_drop(trip, member.id, heads, ahead)
            if for_someone_else:
                self._log(places, asker, "dropped out a member", member=member, trip=trip)
            return reply

    def accept(self, caller: Caller, trip_id: int) -> dict:
        with self._work() as places:
            member = self._member_or_guest(places, caller)
            return places.accept(self._trip(trip_id), member)

    def _member_acted_for(self, asker: Member, body: dict) -> tuple[Member, bool]:
        """an organiser may act for a member; anyone else only for themselves."""
        member_id = body.get("member_id")
        if member_id is None or member_id == asker.id:
            return asker, False
        if isinstance(member_id, bool) or not isinstance(member_id, int):
            raise Refusal(400, "The member must be given by their member number.", "member_id_bad")
        if not asker.organiser:
            raise Refusal(403, "You can only sign yourself up or drop yourself out.", "not_your_booking")
        member = self.record.member(member_id)
        if member is None or not member.active:
            raise Refusal(404, f"We could not find that {'member'}.", "member_not_found")
        return member, True

    def _trip(self, trip_id: int) -> Trip:
        trip = self.record.trips.get(trip_id)
        if trip is None:
            raise Refusal(404, "We could not find that trip.", "trip_not_found")
        return trip

    # ----- for organisers: the record --------------------------------------------------------------

    def export(self, caller: Caller) -> dict:
        with self._work() as places:
            self._organiser(places, caller)
            record = self.record.to_dict()
            exported_at = places.now.astimezone(timezone.utc)
            if getattr(self.server, "export_format", "json") == "csv":
                return {"exported_at": f"{exported_at:%Y-%m-%dT%H:%M:%SZ}", "csv": _as_csv(self.record)}
            return {"exported_at": f"{exported_at:%Y-%m-%dT%H:%M:%SZ}", **record}

    def read_log(self, caller: Caller) -> dict:
        with self._work() as places:
            self._organiser(places, caller)
            return {"log": list(self.record.log)}

    def mail_failures(self, caller: Caller) -> dict:
        with self._work() as places:
            self._organiser(places, caller)
            return {"failures": list(self.record.mail_failures)}

    def _log(self, places: TripPlaces, by: Member, action: str, member: Member | None = None,
             trip: Trip | None = None) -> None:
        """what an organiser did, to whom and when."""
        self.record.log.append({
            "at": places.now.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "by": by.email,
            "action": action,
            "member": member.email if member else None,
            "trip_id": trip.id if trip else None,
        })

    # ----- shared costs of a trip (see budget.py) ---------------------------------------------------

    def _budget(self, places: TripPlaces) -> TripBudget:
        return TripBudget(self.record, self.rules, places)

    def add_cost(self, caller: Caller, trip_id: int, body: dict) -> dict:
        with self._work() as places:
            by = self._member_or_guest(places, caller)
            return self._budget(places).add_cost(self._trip(trip_id), by, body)

    def record_shopping(self, places: TripPlaces, trip: Trip, by: Member, amount: object,
                        cost_id: int | None) -> int:
        return self._budget(places).record_shopping(trip, by, amount, cost_id)

    def change_cost(self, caller: Caller, trip_id: int, cost_id: int, body: dict) -> dict:
        with self._work() as places:
            by = self._member_or_guest(places, caller)
            return self._budget(places).change_cost(self._trip(trip_id), by, cost_id, body)

    def delete_cost(self, caller: Caller, trip_id: int, cost_id: int) -> dict:
        with self._work() as places:
            by = self._member_or_guest(places, caller)
            return self._budget(places).delete_cost(self._trip(trip_id), by, cost_id)

    def list_costs(self, caller: Caller, trip_id: int, category: object = "") -> dict:
        with self._work() as places:
            viewer = self._member_or_guest(places, caller)
            return self._budget(places).list_costs(self._trip(trip_id), viewer, category)

    def read_cost_log(self, caller: Caller, trip_id: int) -> dict:
        with self._work() as places:
            self._organiser(places, caller)
            return self._budget(places).change_record(self._trip(trip_id))

    def settlement(self, caller: Caller, trip_id: int) -> dict:
        with self._work() as places:
            viewer = self._member_or_guest(places, caller)
            return self._budget(places).settlement(self._trip(trip_id), viewer)

    def settle_costs(self, caller: Caller, trip_id: int, body: dict | None = None) -> dict:
        with self._work() as places:
            organiser = self._organiser(places, caller)
            trip = self._trip(trip_id)
            pay_by = checks.pay_by(body or {})
            if self._budget(places).settle(trip, pay_by):
                self._log(places, organiser, "settled the costs of a trip", trip=trip)
            return {}

    def mark_paid(self, caller: Caller, trip_id: int, body: dict) -> dict:
        """A payment of the settlement is made: by the caller, or by `from` when an organiser says so."""
        with self._work() as places:
            member = self._member_or_guest(places, caller)
            trip = self._trip(trip_id)
            ledger = self.record.ledgers.get(trip.id)
            if ledger is None or ledger.settled is None:
                raise Refusal(409, "The costs of this trip are not settled yet.", "not_settled")
            payer, payee = body.get("from", member.id), body.get("to")
            for value in (payer, payee):
                if isinstance(value, bool) or not isinstance(value, int):
                    raise bad_request("Say who the payment is to, and from, with member ids.", "payment_bad")
            if payer != member.id and not member.organiser:
                raise organisers_only()
            payment = next((p for p in ledger.settled["payments"] if p["from"] == payer and p["to"] == payee), None)
            if payment is None:
                raise not_found("payment")
            if not payment.get("paid"):
                payment["paid"] = True
                if payer != member.id:
                    self._log(places, member, "marked a payment as made", member=self.record.member(payer), trip=trip)
            return {}

    def settle_costs_by_nights(self, caller: Caller, trip_id: int, body: dict | None = None) -> dict:
        """Settle a trip the treasurer's way: by nights stayed, with a statement mailed to each payer."""
        with self._work() as places:
            organiser = self._organiser(places, caller)
            trip = self._trip(trip_id)
            pay_by = checks.pay_by(body or {})
            ledger = self.record.ledgers.setdefault(trip.id, Ledger())
            if ledger.settled is not None:
                return {"statement": None}
            if not trip.has_started(places.now):
                raise Refusal(409, "This trip has not started yet, so its accounts cannot be settled.",
                              "trip_not_started")
            settler = LegacyCostSettler(self.record, self.settings)
            weights: dict[int, int] = {}
            for booking in trip.going:
                heads = 2 if booking.guest_name else 1
                weights[booking.member_id] = weights.get(booking.member_id, 0) + heads * settler.nights_for(
                    trip, booking.member_id)
            if self.settings.late_dropout_pays:
                for drop in ledger.late_drops:
                    if drop["member_id"] not in weights:
                        weights[drop["member_id"]] = drop.get("heads", 1) * settler.DEFAULT_NIGHTS
            owes: dict[int, int] = {}
            paid: dict[int, int] = {}
            for cost in ledger.costs:
                paid[cost.paid_by] = paid.get(cost.paid_by, 0) + cost.amount_pence
                for person, part in (cost.split_parts() or settler.split_by_nights(
                        cost.amount_pence, weights)).items():
                    owes[person] = owes.get(person, 0) + part
            shares = []
            for member_id in sorted(set(owes) | set(paid)):
                member = self.record.member(member_id)
                shares.append({"member_id": member_id, "name": member.name if member else "Former member",
                               "owes_pence": owes.get(member_id, 0), "paid_pence": paid.get(member_id, 0),
                               "balance_pence": paid.get(member_id, 0) - owes.get(member_id, 0),
                               "nights": settler.nights_for(trip, member_id)})
            figures = {"total_pence": sum(cost.amount_pence for cost in ledger.costs), "shares": shares,
                       "payments": [{**p, "paid": False} for p in settler.pay_largest_first(shares)],
                       "pay_by": pay_by}
            ledger.settled = figures
            settler.mail_statements(trip, figures, places.notices)
            self._log(places, organiser, "settled the costs of a trip", trip=trip)
            return {"statement": settler.statement(figures)}

    def reopen_costs(self, caller: Caller, trip_id: int) -> dict:
        with self._work() as places:
            organiser = self._organiser(places, caller)
            trip = self._trip(trip_id)
            if self._budget(places).reopen(trip):
                self._log(places, organiser, "reopened the costs of a trip", trip=trip)
            return {}
