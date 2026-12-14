"""Claims and what can happen to them.

    submitted -> approved -> paid
    submitted -> withdrawn
    submitted or approved -> rejected -> (resubmit) submitted

A claim over ``second_approval_over`` stays "submitted" until two different
treasurers have approved it. Nobody approves or rejects their own claim.
"""

import json
import re
from datetime import date, timedelta

from . import mail, members, money, settings
from .clock import parse, stamp, uk_date
from .errors import bad_request, conflict, forbidden, not_found

SUBMITTED, APPROVED, REJECTED, PAID, WITHDRAWN = (
    "submitted", "approved", "rejected", "paid", "withdrawn",
)
MAX_DESCRIPTION = 140
MAX_TEXT = 500  # receipt notes, rejection reasons, bank references
_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")


# --- Reading ---------------------------------------------------------------

def sees_all(actor):
    return bool(actor["treasurer"] or actor["examiner"])


def _find(ctx, actor, claim_id):
    """The claim, if this person may see it. Otherwise it "cannot be found"."""
    claim = ctx.db.execute("SELECT * FROM claims WHERE id = ?", (claim_id,)).fetchone()
    if not claim or not (sees_all(actor) or claim["member_id"] == actor["id"]):
        raise not_found("That claim cannot be found.")
    return claim


def approvals_needed(ctx, claim):
    return 2 if claim["amount"] > settings.get(ctx)["second_approval_over"] else 1


def _approvers(ctx, claim_id):
    rows = ctx.db.execute("SELECT member_id FROM approvals WHERE claim_id = ?", (claim_id,))
    return [row["member_id"] for row in rows]


def _view(ctx, claim):
    history = []
    for row in ctx.db.execute("SELECT * FROM history WHERE claim_id = ? ORDER BY id", (claim["id"],)):
        history.append({
            "when": row["at"],
            "who": members.display_name(members.by_id(ctx, row["member_id"])),
            "member_id": row["member_id"],
            "what": row["action"],
            **json.loads(row["detail"]),
        })
    view = {
        "id": claim["id"],
        "member_id": claim["member_id"],
        "member_name": members.display_name(members.by_id(ctx, claim["member_id"])),
        **_fields(claim),
        "status": claim["status"],
        "approved_by": _approvers(ctx, claim["id"]),
        "rejection_reason": claim["rejection_reason"],
        "paid_on": claim["paid_on"],
        "reference": claim["reference"],
        "history": history,
    }
    if claim["status"] == SUBMITTED:
        view["approvals_needed"] = approvals_needed(ctx, claim)
    return view


def _fields(claim):
    """The parts of a claim its member filled in."""
    rate = claim["mileage_rate"]
    return {
        "amount": money.show(claim["amount"]),
        "miles": claim["miles"],
        "mileage_rate": None if rate is None else money.show(rate),
        "description": claim["description"],
        "spent_on": claim["spent_on"],
        "category": claim["category"],
        "receipt": claim["receipt"],
    }


def view(ctx, actor, claim_id):
    return _view(ctx, _find(ctx, actor, claim_id))


def listing(ctx, actor):
    if sees_all(actor):
        rows = ctx.db.execute("SELECT * FROM claims ORDER BY id")
    else:
        rows = ctx.db.execute("SELECT * FROM claims WHERE member_id = ? ORDER BY id", (actor["id"],))
    return [_view(ctx, claim) for claim in rows.fetchall()]


# --- What a member fills in ------------------------------------------------

def _given(data, field):
    return data.get(field) not in (None, "")


def _text(value, field, limit):
    if not isinstance(value, str) or not value.strip():
        raise bad_request(f"Give a {field}.")
    if len(value) > limit:
        raise bad_request(f"The {field} can be at most {limit} characters.")
    return value


def _date(value, field):
    if isinstance(value, str) and _DATE.fullmatch(value):
        try:
            return date.fromisoformat(value)
        except ValueError:
            pass
    raise bad_request(f'{field} must be a real date written like "2027-01-09".')


def _miles(value):
    if isinstance(value, str) and re.fullmatch(r"[0-9]{1,6}", value.strip()):
        value = int(value)
    if type(value) is not int or not 1 <= value <= 1_000_000:
        raise bad_request("miles must be a whole number of miles, more than zero.")
    return value


def _category(ctx, value):
    if value in (None, ""):
        value = "other"
    if isinstance(value, str):
        for name in ctx.categories:
            if name.casefold() == value.strip().casefold():
                return name
    raise bad_request("The category must be one of: " + ", ".join(ctx.categories) + ".")


def _entry(ctx, data, old=None):
    """Check what was sent and return the columns to store.

    ``old`` is the rejected claim being sent again: anything not sent stays.
    """
    limits = settings.get(ctx)

    if _given(data, "miles") and _given(data, "amount"):
        raise bad_request("Give either miles or an amount, not both.")
    if _given(data, "miles"):
        miles = _miles(data["miles"])
    elif _given(data, "amount") or not old:
        miles = None
    else:
        miles = old["miles"]

    if miles is not None:
        rate = limits["mileage_rate"]
        amount = miles * rate
    else:
        rate = None
        if _given(data, "amount") or not old:
            amount = money.parse(data.get("amount"), "amount")
        else:
            amount = old["amount"]
    if amount > limits["largest_claim"]:
        raise bad_request(
            f"The most for one claim is £{money.show(limits['largest_claim'])}. "
            "Bigger sums go to the committee."
        )

    def pick(field):
        value = data.get(field)
        return old[field] if value is None and old else value

    description = _text(pick("description"), "description", MAX_DESCRIPTION)

    spent_on = _date(pick("spent_on"), "spent_on")
    if not old or spent_on.isoformat() != old["spent_on"]:
        if spent_on > ctx.today:
            raise bad_request("The date the money was spent cannot be in the future.")
        # A claim sent again is measured from the day it was first sent.
        sent = uk_date(parse(old["first_sent_at"])) if old else ctx.today
        window = limits["claim_window_days"]
        if sent - spent_on > timedelta(days=window):
            raise bad_request(f"Claims must be sent within {window} days of spending the money.")

    category = pick("category")
    if old and category == "":
        category = old["category"]

    receipt = pick("receipt")
    if receipt is not None and not isinstance(receipt, str):
        raise bad_request("receipt must be a short piece of text saying where it is.")
    receipt = _text(receipt, "receipt note", MAX_TEXT) if receipt and receipt.strip() else None
    if miles is None and receipt is None and amount >= limits["receipt_from"]:
        raise bad_request(
            f"A claim of £{money.show(limits['receipt_from'])} or more must say where the receipt is."
        )

    return {
        "amount": amount,
        "miles": miles,
        "mileage_rate": rate,
        "description": description,
        "spent_on": spent_on.isoformat(),
        "category": _category(ctx, category),
        "receipt": receipt,
    }


def _same_words(text):
    return " ".join(text.split()).casefold()


def _refuse_duplicate(ctx, member_id, entry, ignoring=None):
    rows = ctx.db.execute(
        "SELECT id, description FROM claims WHERE member_id = ? AND amount = ? AND spent_on = ?"
        " AND status NOT IN (?, ?) AND id IS NOT ? ORDER BY id",
        (member_id, entry["amount"], entry["spent_on"], REJECTED, WITHDRAWN, ignoring),
    )
    for row in rows:
        if _same_words(row["description"]) == _same_words(entry["description"]):
            raise conflict(
                f"This looks the same as claim {row['id']}. If it is a different purchase, "
                "say how in the description.",
                duplicate_of=row["id"],
            )


# --- Actions ---------------------------------------------------------------

def _record(ctx, claim_id, actor, action, **detail):
    ctx.db.execute(
        "INSERT INTO history (claim_id, at, member_id, action, detail) VALUES (?, ?, ?, ?, ?)",
        (claim_id, stamp(ctx.now), actor["id"], action, json.dumps(detail)),
    )


def _update(ctx, claim_id, **columns):
    # Column names come from this module, never from a request.
    assignments = ", ".join(f"{name} = ?" for name in columns)
    ctx.db.execute(f"UPDATE claims SET {assignments} WHERE id = ?", (*columns.values(), claim_id))


def _record_entry(ctx, claim_id, actor, action):
    """Keep what was claimed at each sending, since sending again overwrites it."""
    claim = ctx.db.execute("SELECT * FROM claims WHERE id = ?", (claim_id,)).fetchone()
    _record(ctx, claim_id, actor, action, claim=_fields(claim))


def _not_examiner(actor):
    if actor["examiner"]:
        raise forbidden("The independent examiner can read claims but not change anything.")


def submit(ctx, actor, data):
    _not_examiner(actor)
    entry = _entry(ctx, data)
    _refuse_duplicate(ctx, actor["id"], entry)
    columns = {**entry, "member_id": actor["id"], "status": SUBMITTED, "first_sent_at": stamp(ctx.now)}
    claim_id = ctx.db.execute(
        f"INSERT INTO claims ({', '.join(columns)}) VALUES ({', '.join('?' * len(columns))})",
        tuple(columns.values()),
    ).lastrowid
    _record_entry(ctx, claim_id, actor, "submitted")
    return claim_id


def _own_claim(ctx, actor, claim_id):
    _not_examiner(actor)
    claim = _find(ctx, actor, claim_id)
    if claim["member_id"] != actor["id"]:
        raise forbidden("Only the person who made a claim can do that.")
    return claim


def resubmit(ctx, actor, claim_id, data):
    claim = _own_claim(ctx, actor, claim_id)
    if claim["status"] != REJECTED:
        raise conflict("Only a rejected claim can be sent again.")
    entry = _entry(ctx, data, old=claim)
    _refuse_duplicate(ctx, actor["id"], entry, ignoring=claim_id)
    _update(ctx, claim_id, **entry, status=SUBMITTED, rejection_reason=None, approved_at=None)
    _record_entry(ctx, claim_id, actor, "resubmitted")


def withdraw(ctx, actor, claim_id):
    claim = _own_claim(ctx, actor, claim_id)
    if claim["status"] != SUBMITTED:
        raise conflict("A claim can only be withdrawn while it is waiting for a decision.")
    _update(ctx, claim_id, status=WITHDRAWN)
    _record(ctx, claim_id, actor, "withdrawn")


def approve(ctx, actor, claim_id):
    claim = _find(ctx, actor, claim_id)
    if claim["member_id"] == actor["id"]:
        raise forbidden("You cannot approve your own claim. Another treasurer has to.")
    if claim["status"] != SUBMITTED:
        raise conflict(f"This claim is {claim['status']}, so it cannot be approved.")
    approvers = _approvers(ctx, claim_id)
    needed = approvals_needed(ctx, claim)
    if actor["id"] not in approvers:
        approvers.append(actor["id"])
        ctx.db.execute("INSERT INTO approvals VALUES (?, ?)", (claim_id, actor["id"]))
    elif len(approvers) < needed:
        # (If the limit has since gone up, a first approver may press again.)
        raise conflict("You have already approved this claim. A different treasurer must too.")
    _record(ctx, claim_id, actor, "approved")
    if len(approvers) >= needed:
        _update(ctx, claim_id, status=APPROVED, approved_at=stamp(ctx.now))
        _tell_member(ctx, claim, "approved", "was approved", "It will be paid to you.")


def reject(ctx, actor, claim_id, data):
    claim = _find(ctx, actor, claim_id)
    if claim["member_id"] == actor["id"]:
        raise forbidden("You cannot turn down your own claim.")
    if claim["status"] not in (SUBMITTED, APPROVED):
        raise conflict(f"This claim is {claim['status']}, so it cannot be rejected.")
    reason = _text(data.get("reason"), "reason", MAX_TEXT)
    _update(ctx, claim_id, status=REJECTED, rejection_reason=reason, approved_at=None)
    ctx.db.execute("DELETE FROM approvals WHERE claim_id = ?", (claim_id,))
    _record(ctx, claim_id, actor, "rejected", reason=reason)
    _tell_member(
        ctx, claim, "rejected", "was turned down",
        f"Reason: {reason}\n\nYou can correct it and send it again.",
    )


def mark_paid(ctx, actor, claim_id, data):
    claim = _find(ctx, actor, claim_id)
    if claim["status"] != APPROVED:
        raise conflict(f"This claim is {claim['status']}. Only an approved claim can be marked as paid.")
    reference = _text(data.get("reference"), "bank reference", MAX_TEXT).strip()
    paid_on = _date(data["paid_on"], "paid_on") if _given(data, "paid_on") else ctx.today
    if paid_on > ctx.today:
        raise bad_request("The payment date cannot be in the future.")
    if paid_on < date.fromisoformat(claim["spent_on"]):
        raise bad_request("The payment date cannot be before the money was spent.")
    paid_on = paid_on.isoformat()
    _update(ctx, claim_id, status=PAID, paid_on=paid_on, reference=reference)
    _record(ctx, claim_id, actor, "paid", paid_on=paid_on, reference=reference)
    _tell_member(
        ctx, claim, "paid", "has been paid",
        f"Paid on {paid_on}. Bank reference: {reference}",
    )


def summary(claim):
    return f"£{money.show(claim['amount'])}, {claim['description']} (spent {claim['spent_on']})"


def _tell_member(ctx, claim, kind, happened, extra):
    # Removed members are still owed their money, so they still hear about it.
    mail.queue(
        ctx,
        members.by_id(ctx, claim["member_id"]),
        kind,
        f"Your claim {claim['id']} {happened}",
        f"Your claim {claim['id']} {happened}: {summary(claim)}.\n\n{extra}",
    )
