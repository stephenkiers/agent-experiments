"""Claims and the rules for moving them along.

    submitted --approve--> approved --pay--> paid (final)
    submitted --approve--> submitted (first of two approvals)
    submitted --withdraw--> withdrawn (final)
    submitted or approved --reject--> rejected --resubmit--> submitted
"""

import re
from datetime import date

from . import members, notices
from .clock import format_time, uk_date
from .errors import Refusal, invalid
from .money import format_pounds, parse_pounds

EDITABLE = ("amount", "description", "spent_on", "receipt", "category", "miles")
_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")


# ---- reading ---------------------------------------------------------------

def sees_everything(member):
    return bool(member["treasurer"] or member["examiner"])


def as_json(db, claim):
    name = members.find(db, claim["member_id"])["name"]
    approvals = db.all(
        "SELECT a.member_id, m.name, a.at FROM approvals a JOIN members m ON m.id = a.member_id "
        "WHERE a.claim_id = ? ORDER BY a.rowid", claim["id"],
    )
    history = db.all(
        "SELECT at, member_id AS \"by\", what FROM history WHERE claim_id = ? ORDER BY rowid",
        claim["id"],
    )
    return {
        "id": claim["id"],
        "member_id": claim["member_id"],
        "member_name": name,
        "amount": format_pounds(claim["amount"]),
        "description": claim["description"],
        "spent_on": claim["spent_on"],
        "status": claim["status"],
        "category": claim["category"],
        "receipt": claim["receipt"],
        "miles": claim["miles"],
        "rejection_reason": claim["rejection_reason"],
        "paid_on": claim["paid_on"],
        "reference": claim["reference"],
        "approvals": [dict(row) for row in approvals],
        "history": [dict(row) for row in history],
    }


def list_for(db, actor):
    if sees_everything(actor):
        rows = db.all("SELECT * FROM claims ORDER BY seq")
    else:
        rows = db.all("SELECT * FROM claims WHERE member_id = ? ORDER BY seq", actor["id"])
    return [as_json(db, row) for row in rows]


def get_for(db, actor, claim_id):
    claim = db.one("SELECT * FROM claims WHERE id = ?", claim_id)
    # Someone else's claim looks the same as one that doesn't exist.
    if not claim or not (sees_everything(actor) or claim["member_id"] == actor["id"]):
        raise Refusal(404, "There is no such claim.")
    return claim


# ---- checking what a member sends -------------------------------------------

def _given(value):
    return value is not None and value != ""


def _parse_date(value, field):
    if isinstance(value, str) and _DATE.fullmatch(value):
        try:
            return date.fromisoformat(value)
        except ValueError:
            pass
    raise invalid(field, "Give the date as year-month-day, for example 2027-01-09.")


def _required_text(value, field, message):
    if not isinstance(value, str) or not value.strip():
        raise invalid(field, message)
    if len(value) > 2000:
        raise invalid(field, "That is too long. Please keep it under 2000 characters.")
    return value


def _build(app, data, previous=None):
    """Check a claim's details and return them ready to store.

    For a resubmission `previous` is the rejected claim, and anything not in
    `data` stays as it was.
    """
    if _given(data.get("amount")) and _given(data.get("miles")):
        raise invalid("miles", "Give either the miles or an amount, not both.")

    def value(key):
        if key in data:
            return data[key]
        return previous[key] if previous else None

    rules = app.settings

    miles = None
    amount_field = "amount"
    if _given(data.get("miles")):
        miles = data["miles"]
        if type(miles) is not int or miles <= 0:
            raise invalid("miles", "Give the miles as a whole number above zero.")
        amount = miles * rules.pence("mileage_rate")
        amount_field = "miles"
    elif _given(data.get("amount")):
        amount = parse_pounds(data["amount"])
        if amount is None or amount == 0:
            raise invalid("amount", "Give the amount in pounds, above zero, for example 12.50.")
    elif previous:
        amount, miles = previous["amount"], previous["miles"]
        amount_field = "miles" if miles else "amount"
    else:
        raise invalid("amount", "Give the amount spent, or the miles travelled.")

    largest = rules.pence("largest_claim")
    if amount > largest:
        raise invalid(amount_field, f"The most for one claim is £{format_pounds(largest)}.")

    description = _required_text(value("description"), "description", "Say what the money was spent on.")
    spent_on = _check_spent_on(app, value("spent_on"), previous)

    receipt = value("receipt")
    if _given(receipt) and not isinstance(receipt, str):
        raise invalid("receipt", "Say in words where the receipt is.")
    receipt = receipt.strip() if receipt else None
    if receipt and len(receipt) > 2000:
        raise invalid("receipt", "That is too long. Please keep it under 2000 characters.")
    receipt_from = rules.pence("receipt_from")
    if not receipt and miles is None and amount >= receipt_from:
        raise invalid(
            "receipt",
            f"Claims of £{format_pounds(receipt_from)} or more must say where the receipt is.",
        )

    category = value("category")
    if not _given(category):
        category = "other"
    elif category != "other" and category not in app.categories:
        raise invalid("category", "Choose a category from the list.")

    return {
        "amount": amount, "description": description, "spent_on": spent_on,
        "category": category, "receipt": receipt, "miles": miles,
    }


def _check_spent_on(app, value, previous):
    spent = _parse_date(value, "spent_on")
    # An unchanged date on a resubmission was in time when the claim was first sent.
    if previous and value == previous["spent_on"]:
        return value
    if spent > app.clock.today():
        raise invalid("spent_on", "The date spent cannot be in the future.")
    # A changed date is judged against the day the claim was first sent.
    sent_on = date.fromisoformat(previous["first_sent_on"]) if previous else app.clock.today()
    window = app.settings.read()["claim_window_days"]
    if (sent_on - spent).days > window:
        raise invalid("spent_on", f"Claims must be sent within {window} days of spending the money.")
    return value


def _refuse_duplicate(db, member_id, details, own_id=None):
    def normal(text):
        return text.strip().casefold()

    rows = db.all(
        "SELECT id, description FROM claims WHERE member_id = ? AND amount = ? AND spent_on = ? "
        "AND status NOT IN ('rejected', 'withdrawn') ORDER BY seq",
        member_id, details["amount"], details["spent_on"],
    )
    for row in rows:
        if row["id"] != own_id and normal(row["description"]) == normal(details["description"]):
            raise Refusal(409, f"This looks the same as claim {row['id']}.", duplicate_of=row["id"])


# ---- what people do with claims ---------------------------------------------

def _record(app, claim_id, actor, what):
    app.db.run(
        "INSERT INTO history VALUES (?,?,?,?)",
        claim_id, format_time(app.clock.now()), actor["id"], what,
    )


def _next_number(db, year):
    db.run(
        "INSERT INTO claim_numbers VALUES (?, 1) ON CONFLICT (year) DO UPDATE SET last = last + 1",
        year,
    )
    last = db.one("SELECT last FROM claim_numbers WHERE year = ?", year)["last"]
    return f"{year}-{last:03d}"


def submit(app, actor, data):
    details = _build(app, data)
    _refuse_duplicate(app.db, actor["id"], details)
    today = app.clock.today()
    claim_id = _next_number(app.db, today.year)
    columns = {
        "id": claim_id, "member_id": actor["id"], "status": "submitted",
        "first_sent_on": today.isoformat(), **details,
    }
    app.db.run(
        f"INSERT INTO claims ({', '.join(columns)}) VALUES ({', '.join('?' * len(columns))})",
        *columns.values(),
    )
    _record(app, claim_id, actor, "submitted")
    return claim_id


def _update(db, claim_id, **columns):
    assignments = ", ".join(f"{name} = ?" for name in columns)
    db.run(f"UPDATE claims SET {assignments} WHERE id = ?", *columns.values(), claim_id)


def _for_decision(db, actor, claim_id):
    """A claim a treasurer is about to act on, which must not be their own."""
    claim = get_for(db, actor, claim_id)
    if claim["member_id"] == actor["id"]:
        raise Refusal(403, "Another treasurer has to deal with your own claim.")
    return claim


def approve(app, actor, claim_id, data):
    db = app.db
    claim = _for_decision(db, actor, claim_id)
    if claim["status"] != "submitted":
        raise Refusal(409, f"This claim is {claim['status']}, so it cannot be approved.")
    given = {row["member_id"] for row in db.all(
        "SELECT member_id FROM approvals WHERE claim_id = ?", claim_id)}
    if actor["id"] in given:
        raise Refusal(409, "You have already approved this claim. Another treasurer must give the second.")

    now = format_time(app.clock.now())
    db.run("INSERT INTO approvals VALUES (?,?,?)", claim_id, actor["id"], now)
    # Judged against the limit as it is now, not as it was when the claim was sent.
    needed = 2 if claim["amount"] > app.settings.pence("second_approval_over") else 1
    if len(given) + 1 < needed:
        _record(app, claim_id, actor, "first approval")
        return
    _update(db, claim_id, status="approved", approved_at=now)
    _record(app, claim_id, actor, "approved")
    notices.approved(app.mailer, members.find(db, claim["member_id"]), claim)


def reject(app, actor, claim_id, data):
    db = app.db
    claim = _for_decision(db, actor, claim_id)
    if claim["status"] not in ("submitted", "approved"):
        raise Refusal(409, f"This claim is {claim['status']}, so it cannot be turned down.")
    reason = _required_text(data.get("reason"), "reason", "Say why the claim is being turned down.")
    _update(db, claim_id, status="rejected", rejection_reason=reason, approved_at=None)
    _record(app, claim_id, actor, "rejected")
    notices.rejected(app.mailer, members.find(db, claim["member_id"]), claim, reason)


def pay(app, actor, claim_id, data):
    db = app.db
    claim = _for_decision(db, actor, claim_id)
    if claim["status"] != "approved":
        raise Refusal(409, f"Only an approved claim can be paid; this one is {claim['status']}.")
    reference = _required_text(
        data.get("reference"), "reference", "Give the bank reference for the payment.").strip()
    today = app.clock.today()
    paid_on = today
    if _given(data.get("paid_on")):
        paid_on = _parse_date(data["paid_on"], "paid_on")
        if paid_on > today:
            raise invalid("paid_on", "The payment date cannot be in the future.")
        if paid_on < date.fromisoformat(claim["spent_on"]):
            raise invalid("paid_on", "The payment date cannot be before the money was spent.")
    _update(db, claim_id, status="paid", paid_on=paid_on.isoformat(), reference=reference)
    _record(app, claim_id, actor, "paid")
    notices.paid(app.mailer, members.find(db, claim["member_id"]), claim,
                 paid_on.isoformat(), reference)


def _own_claim(db, actor, claim_id):
    claim = get_for(db, actor, claim_id)
    if claim["member_id"] != actor["id"]:
        raise Refusal(403, "Only the person who sent this claim can do that.")
    return claim


def withdraw(app, actor, claim_id, data):
    claim = _own_claim(app.db, actor, claim_id)
    if claim["status"] != "submitted":
        raise Refusal(409, f"This claim is {claim['status']}, so it cannot be withdrawn.")
    _update(app.db, claim_id, status="withdrawn")
    _record(app, claim_id, actor, "withdrawn")


def resubmit(app, actor, claim_id, data):
    db = app.db
    claim = _own_claim(db, actor, claim_id)
    if claim["status"] != "rejected":
        raise Refusal(409, "Only a claim that was turned down can be sent again.")
    details = _build(app, {k: data[k] for k in EDITABLE if k in data}, previous=claim)
    _refuse_duplicate(db, actor["id"], details, own_id=claim_id)
    _update(db, claim_id, status="submitted", rejection_reason=None, **details)
    db.run("DELETE FROM approvals WHERE claim_id = ?", claim_id)
    _record(app, claim_id, actor, "resubmitted")


def approved_before(db, moment):
    """Approved, unpaid claims approved at or before `moment`, not yet chased."""
    return db.all(
        "SELECT * FROM claims WHERE status = 'approved' AND NOT overdue_notified "
        "AND approved_at <= ? ORDER BY seq", format_time(moment),
    )
