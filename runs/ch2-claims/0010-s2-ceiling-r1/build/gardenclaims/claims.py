"""Claims and the rules about them.

A claim moves: submitted -> approved -> paid, with these side roads:
submitted or approved -> rejected -> (sent again) submitted
submitted -> withdrawn
Functions here change the state they are given; the caller saves it.
"""
import re
from datetime import date

from . import notices
from .clock import format_time, parse_time, uk_date
from .errors import Refusal, conflict, forbidden, invalid
from .money import format_money, parse_money, pounds

STATUSES = ("submitted", "approved", "rejected", "paid", "withdrawn")
_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")


# ---- Reading ----------------------------------------------------------------

def view(state, claim):
    """A claim as the service shows it (also what goes in its file)."""
    return {
        "id": claim["id"],
        "member_id": claim["member_id"],
        "member_name": state["members"][str(claim["member_id"])]["name"],
        "amount": format_money(claim["pence"]),
        **{key: claim[key] for key in (
            "description", "spent_on", "status", "category", "receipt", "miles",
            "reference", "paid_on", "rejection_reason", "history")},
    }


def in_order(state):
    """All claims, oldest first by when each was first sent in."""
    return sorted(state["claims"].values(), key=lambda c: (c["sent_at"], c["seq"]))


def sees_all(member):
    return member["treasurer"] or member["examiner"]


def find(state, actor, claim_id):
    """The claim, if it exists and `actor` may know that it does.

    Someone else's claim and no claim at all must look exactly the same.
    """
    claim = state["claims"].get(claim_id)
    if not claim or not (sees_all(actor) or claim["member_id"] == actor["id"]):
        raise Refusal(404, "There is no claim with that number.")
    return claim


def visible(state, actor, status=None):
    if status is not None and status not in STATUSES:
        raise invalid("status", "Status must be one of: " + ", ".join(STATUSES) + ".")
    return [c for c in in_order(state)
            if (sees_all(actor) or c["member_id"] == actor["id"])
            and status in (None, c["status"])]


# ---- Checking what a member typed -------------------------------------------

def _text(value, field, what, limit):
    if not isinstance(value, str) or not value.strip():
        raise invalid(field, f"Give {what}.")
    if len(value) > limit:
        raise invalid(field, f"Please use at most {limit} characters.")
    return value


def _date(value, field):
    if isinstance(value, str) and _DATE.fullmatch(value):
        try:
            return date.fromisoformat(value)
        except ValueError:
            pass
    raise invalid(field, "Give the date as year-month-day, for example 2027-01-09.")


def _given(body, key):
    return body.get(key) not in (None, "")


def _cost(state, body, existing):
    """(pence, miles, field at fault) from what was sent, else what the claim already had."""
    has_amount, has_miles = body.get("amount") is not None, body.get("miles") is not None
    if has_amount and has_miles:
        raise invalid("miles", "Give either miles or an amount, not both.")
    if has_miles:
        miles = body["miles"]
        if type(miles) is not int or not 0 < miles <= 1_000_000:
            raise invalid("miles", "Give the miles as a whole number, more than zero.")
        return miles * state["settings"]["mileage_rate"], miles, "miles"
    if has_amount or not existing:
        return parse_money(body.get("amount"), "amount"), None, "amount"
    return existing["pence"], existing["miles"], "miles" if existing["miles"] else "amount"


def _details(state, body, categories, today, window_from, existing=None):
    """Validate a new claim, or a corrected one, and return its contents.

    `window_from` is the day the claim was first sent: the time limit is measured
    to then, so sending a rejected claim again never makes it too late.
    """
    merged = dict(existing or {})
    merged.update({k: body[k] for k in ("description", "spent_on") if k in body})

    pence, miles, cost_field = _cost(state, body, existing)
    limits = state["settings"]
    if pence <= 0:
        raise invalid(cost_field, "The amount must be more than zero.")
    if pence > limits["largest_claim"]:
        raise invalid(cost_field, f"The largest claim is {pounds(limits['largest_claim'])}. "
                                  "Ask the committee about anything bigger.")

    description = _text(merged.get("description"), "description", "a short description", 140)

    spent = _date(merged.get("spent_on"), "spent_on")
    if spent > today:
        raise invalid("spent_on", "The date the money was spent cannot be in the future.")
    if (window_from - spent).days > limits["claim_window_days"]:
        raise invalid("spent_on", "Claims must be sent within "
                                  f"{limits['claim_window_days']} days of spending the money.")

    receipt = body["receipt"] if body.get("receipt") is not None else merged.get("receipt")
    if receipt is not None and not isinstance(receipt, str):
        raise invalid("receipt", "Say in words where the receipt is.")
    receipt = receipt if receipt and receipt.strip() else None
    if receipt and len(receipt) > 200:
        raise invalid("receipt", "Please use at most 200 characters.")
    if not receipt and miles is None and pence >= limits["receipt_from"]:
        raise invalid("receipt", f"For {pounds(limits['receipt_from'])} or more, "
                                 "say where the receipt is.")

    if _given(body, "category"):
        category = body["category"]
        if category not in categories:
            raise invalid("category", "Choose a category from the list.")
    else:
        category = merged.get("category") or ("travel" if miles is not None else "other")

    return {"pence": pence, "miles": miles, "description": description,
            "spent_on": spent.isoformat(), "receipt": receipt, "category": category}


def _refuse_duplicate(state, member_id, details, own_id=None):
    def key(claim):
        return claim["pence"], claim["spent_on"], claim["description"].strip().casefold()

    for claim in in_order(state):
        if (claim["id"] != own_id and claim["member_id"] == member_id
                and claim["status"] not in ("rejected", "withdrawn")
                and key(claim) == key(details)):
            raise conflict(f"You have already sent this claim: it is number {claim['id']}.",
                           duplicate_of=claim["id"])


# ---- Changing ---------------------------------------------------------------

def _record(claim, now, actor, what):
    claim["history"].append({"at": format_time(now), "by": actor["id"], "what": what})


def submit(state, now, actor, body, categories):
    today = uk_date(now)
    details = _details(state, body, categories, today, window_from=today)
    _refuse_duplicate(state, actor["id"], details)
    year = str(today.year)
    count = state["counters"].get(year, 0) + 1
    state["counters"][year] = count
    claim = {
        "id": f"{year}-{count:03d}", "member_id": actor["id"],
        "seq": len(state["claims"]) + 1, "sent_at": format_time(now),
        "status": "submitted", "approvals": [], "approved_at": None,
        "overdue_sent": False, "reference": None, "paid_on": None,
        "rejection_reason": None, "history": [], **details,
    }
    _record(claim, now, actor, "submitted")
    state["claims"][claim["id"]] = claim
    return claim["id"]


def _own(claim, actor):
    if claim["member_id"] != actor["id"]:
        raise forbidden("Only the member who sent a claim can do that.")


def resubmit(state, now, actor, claim_id, body, categories):
    claim = find(state, actor, claim_id)
    _own(claim, actor)
    if claim["status"] != "rejected":
        raise conflict("Only a claim that was turned down can be sent again.")
    first_sent = uk_date(parse_time(claim["sent_at"]))
    details = _details(state, body, categories, uk_date(now), first_sent, existing=claim)
    _refuse_duplicate(state, actor["id"], details, own_id=claim_id)
    claim.update(details, status="submitted", approvals=[], approved_at=None,
                 rejection_reason=None)
    _record(claim, now, actor, "resubmitted")


def withdraw(state, now, actor, claim_id):
    claim = find(state, actor, claim_id)
    _own(claim, actor)
    if claim["status"] != "submitted":
        raise conflict("Only a claim that is still waiting can be withdrawn.")
    claim["status"] = "withdrawn"
    _record(claim, now, actor, "withdrawn")


def approve(state, now, actor, claim_id):
    claim = find(state, actor, claim_id)
    if claim["member_id"] == actor["id"]:
        raise forbidden("You cannot approve your own claim. Another treasurer has to.")
    if claim["status"] != "submitted":
        raise conflict(f"This claim is {claim['status']}, so it cannot be approved.")
    needed = 2 if claim["pence"] > state["settings"]["second_approval_over"] else 1
    if actor["id"] not in claim["approvals"]:
        claim["approvals"].append(actor["id"])
    elif needed > 1 and len(claim["approvals"]) < needed:
        raise conflict("You have already approved this claim. A second treasurer has to.")
    if len(claim["approvals"]) < needed:
        _record(claim, now, actor, "first approval")
        return
    claim["status"] = "approved"
    claim["approved_at"] = format_time(now)
    _record(claim, now, actor, "approved")
    notices.approved(state, claim)


def reject(state, now, actor, claim_id, body):
    claim = find(state, actor, claim_id)
    if claim["status"] not in ("submitted", "approved"):
        raise conflict(f"This claim is {claim['status']}, so it cannot be turned down.")
    reason = _text(body.get("reason"), "reason", "a reason, so the member can put it right", 1000)
    claim.update(status="rejected", rejection_reason=reason, approvals=[], approved_at=None)
    _record(claim, now, actor, "rejected")
    notices.rejected(state, claim, reason)


def mark_paid(state, now, actor, claim_id, body):
    claim = find(state, actor, claim_id)
    if claim["status"] != "approved":
        raise conflict(f"This claim is {claim['status']}; only an approved claim can be paid.")
    reference = _text(body.get("reference"), "reference", "the bank reference", 100).strip()
    today = uk_date(now)
    paid_on = _date(body["paid_on"], "paid_on") if _given(body, "paid_on") else today
    if paid_on > today:
        raise invalid("paid_on", "The date paid cannot be in the future.")
    claim.update(status="paid", reference=reference, paid_on=paid_on.isoformat())
    _record(claim, now, actor, "paid")
    notices.paid(state, claim)
