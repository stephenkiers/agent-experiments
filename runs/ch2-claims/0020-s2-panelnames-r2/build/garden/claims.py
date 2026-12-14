"""Claims and what can happen to them.

    submitted -> approved -> paid
    submitted -> withdrawn
    submitted or approved -> rejected -> (resubmit) -> submitted
"""

import json
from datetime import date

from . import fields, mail, settings
from .clock import format_time, parse_time, uk_date
from .errors import bad_input, conflict, forbidden, not_found
from .money import format_pounds, parse_pounds

MOST_MILES = 1_000_000


# Reading

def as_json(conn, row):
    owner = conn.execute("SELECT name FROM members WHERE id = ?", (row["member_id"],)).fetchone()
    approvals = conn.execute(
        "SELECT member_id, name, at FROM approvals JOIN members ON members.id = member_id "
        "WHERE claim_seq = ? ORDER BY at, approvals.rowid",
        (row["seq"],),
    ).fetchall()
    history = conn.execute(
        "SELECT history.*, name FROM history JOIN members ON members.id = member_id "
        "WHERE claim_seq = ? ORDER BY n",
        (row["seq"],),
    ).fetchall()
    return {
        "id": row["id"],
        "member_id": row["member_id"],
        "member_name": owner["name"],
        "amount": format_pounds(row["amount_pence"]),
        "miles": row["miles"],
        "description": row["description"],
        "spent_on": row["spent_on"],
        "category": row["category"],
        "receipt": row["receipt"],
        "status": row["status"],
        "submitted_at": row["submitted_at"],
        "rejection_reason": row["rejection_reason"],
        "paid_on": row["paid_on"],
        "reference": row["reference"],
        "approvals": [dict(approval) for approval in approvals],
        "history": [
            {
                "at": entry["at"],
                "by": entry["member_id"],
                "name": entry["name"],
                "what": entry["what"],
                "details": json.loads(entry["details"]),
            }
            for entry in history
        ],
    }


def all_rows(conn):
    """Oldest first, by when each was first sent in."""
    return conn.execute("SELECT * FROM claims ORDER BY submitted_at, seq").fetchall()


def _can_see(member, row):
    return member["treasurer"] or member["examiner"] or row["member_id"] == member["id"]


def _find(conn, member, claim_id):
    """A claim this member may see. Others' claims look as if they don't exist."""
    row = conn.execute("SELECT * FROM claims WHERE id = ?", (claim_id,)).fetchone()
    if row is None or not _can_see(member, row):
        raise not_found("There is no such claim.")
    return row


def list_for(conn, member):
    return 200, {"claims": [as_json(conn, r) for r in all_rows(conn) if _can_see(member, r)]}


def show(conn, member, claim_id):
    return 200, as_json(conn, _find(conn, member, claim_id))


# Checking what was sent

def _check_category(app, value):
    if value is None or value == "":
        value = "other"
    if isinstance(value, str):
        for category in app.categories:
            if category.casefold() == value.strip().casefold():
                return category
    raise bad_input("Please choose a category from the list.", "category")


def _check_miles(value):
    if type(value) is not int or not 1 <= value <= MOST_MILES:
        raise bad_input("Please give the miles as a whole number, 1 or more.", "miles")
    return value


def _check_amount(value):
    pence = parse_pounds(value)
    if pence is None or pence == 0:
        raise bad_input('Please give an amount in pounds above zero, like "12.50".', "amount")
    return pence


def _check_spent_on(app, body, rules, sent_on):
    """`sent_on` is the UK date the claim was first sent in."""
    spent = fields.calendar_date(body, "spent_on", "Please give the date you spent the money.")
    if spent > uk_date(app.clock.now()):
        raise bad_input("The date you spent the money cannot be in the future.", "spent_on")
    window = rules["claim_window_days"]
    if (sent_on - spent).days > window:
        raise bad_input(
            f"Claims must be sent within {window} days of spending the money.", "spent_on"
        )
    return spent.isoformat()


def _build(app, conn, body, sent_on, old=None):
    """Check a new claim, or (given `old`) a corrected one, and return its columns.

    When correcting, anything left out (or null) stays as it was, and only
    changed amounts and dates are worked out or date-checked afresh.
    """
    rules = settings.read(conn)
    given = {key: value for key, value in body.items() if value is not None}
    claim = dict(old) if old else {"miles": None, "receipt": None, "category": None}

    if "miles" in given and "amount" in given:
        raise bad_input("Give either miles or an amount, not both.", "miles")
    if "miles" in given:
        claim["miles"] = _check_miles(given["miles"])
        claim["amount_pence"] = claim["miles"] * rules["mileage_rate"]
    elif "amount" in given or not old:
        claim["miles"] = None
        claim["amount_pence"] = _check_amount(given.get("amount"))

    if "description" in given or not old:
        claim["description"] = fields.text(
            given, "description", "Please say what you spent the money on."
        )
    if not old or given.get("spent_on", old["spent_on"]) != old["spent_on"]:
        claim["spent_on"] = _check_spent_on(app, given, rules, sent_on)

    claim["category"] = _check_category(app, given.get("category", claim["category"]))
    if "receipt" in given:
        receipt = given["receipt"]
        if isinstance(receipt, str) and not receipt.strip():
            claim["receipt"] = None
        else:
            claim["receipt"] = fields.text(
                given, "receipt", "Please say in words where the receipt is.", longest=500
            )

    if claim["amount_pence"] > rules["largest_claim"]:
        raise bad_input(
            f"The most for one claim is £{format_pounds(rules['largest_claim'])}; "
            "bigger sums go to the committee.",
            "miles" if claim["miles"] else "amount",
        )
    needs_receipt = not claim["miles"] and claim["amount_pence"] >= rules["receipt_from"]
    if needs_receipt and not claim["receipt"]:
        raise bad_input(
            f"Claims of £{format_pounds(rules['receipt_from'])} or more must say "
            "where the receipt is.",
            "receipt",
        )
    return claim


def _check_duplicate(conn, member_id, claim, own_seq=None):
    def normal(description):
        return " ".join(description.split()).casefold()

    candidates = conn.execute(
        "SELECT * FROM claims WHERE member_id = ? AND amount_pence = ? AND spent_on = ? "
        "AND status NOT IN ('rejected', 'withdrawn') ORDER BY seq",
        (member_id, claim["amount_pence"], claim["spent_on"]),
    )
    for row in candidates:
        if row["seq"] != own_seq and normal(row["description"]) == normal(claim["description"]):
            raise conflict(
                f"This looks the same as claim {row['id']}, which has already been sent in.",
                duplicate_of=row["id"],
            )


# Changing

_EDITABLE = ("amount_pence", "miles", "description", "spent_on", "category", "receipt")


def _update(conn, seq, **columns):
    assignments = ", ".join(f"{name} = ?" for name in columns)
    conn.execute(f"UPDATE claims SET {assignments} WHERE seq = ?", (*columns.values(), seq))


def _record(app, conn, seq, actor, what, details=None):
    conn.execute(
        "INSERT INTO history (claim_seq, at, member_id, what, details) VALUES (?, ?, ?, ?, ?)",
        (seq, format_time(app.clock.now()), actor["id"], what, json.dumps(details or {})),
    )


def _reply(conn, seq):
    return 200, as_json(conn, conn.execute("SELECT * FROM claims WHERE seq = ?", (seq,)).fetchone())


def _require_claimant(member):
    if member["examiner"]:
        raise forbidden("The examiner can read claims but not change them.")


def _next_id(conn, year):
    conn.execute(
        "INSERT INTO claim_counts VALUES (?, 1) ON CONFLICT (year) DO UPDATE SET last = last + 1",
        (year,),
    )
    last = conn.execute("SELECT last FROM claim_counts WHERE year = ?", (year,)).fetchone()[0]
    return f"{year}-{last:03d}"


def submit(app, conn, member, body):
    _require_claimant(member)
    now = app.clock.now()
    today = uk_date(now)
    claim = _build(app, conn, body, sent_on=today)
    _check_duplicate(conn, member["id"], claim)
    claim_id = _next_id(conn, today.year)
    columns = {name: claim[name] for name in _EDITABLE}
    columns.update(
        id=claim_id, member_id=member["id"], status="submitted", submitted_at=format_time(now)
    )
    seq = conn.execute(
        f"INSERT INTO claims ({', '.join(columns)}) VALUES ({', '.join('?' * len(columns))})",
        tuple(columns.values()),
    ).lastrowid
    _record(app, conn, seq, member, "submitted")
    return 201, {"id": claim_id}


def _find_own(conn, member, claim_id):
    _require_claimant(member)
    row = _find(conn, member, claim_id)
    if row["member_id"] != member["id"]:
        raise forbidden("Only the person who sent the claim can do that.")
    return row


def withdraw(app, conn, member, claim_id):
    row = _find_own(conn, member, claim_id)
    if row["status"] != "submitted":
        raise conflict("Only a claim still waiting for a decision can be withdrawn.")
    conn.execute("DELETE FROM approvals WHERE claim_seq = ?", (row["seq"],))
    _update(conn, row["seq"], status="withdrawn")
    _record(app, conn, row["seq"], member, "withdrawn")
    return _reply(conn, row["seq"])


def resubmit(app, conn, member, claim_id, body):
    row = _find_own(conn, member, claim_id)
    if row["status"] != "rejected":
        raise conflict("Only a claim that was turned down can be sent again.")
    first_sent = uk_date(parse_time(row["submitted_at"]))
    claim = _build(app, conn, body, sent_on=first_sent, old=row)
    _check_duplicate(conn, member["id"], claim, own_seq=row["seq"])

    def shown(values, name):
        return format_pounds(values[name]) if name == "amount_pence" else values[name]

    changes = {
        name.removesuffix("_pence"): {"old": shown(row, name), "new": shown(claim, name)}
        for name in _EDITABLE
        if claim[name] != row[name]
    }
    _update(
        conn,
        row["seq"],
        status="submitted",
        rejection_reason=None,
        approved_at=None,
        **{name: claim[name] for name in _EDITABLE},
    )
    _record(app, conn, row["seq"], member, "resubmitted", changes)
    return _reply(conn, row["seq"])


def _find_to_decide(conn, treasurer, claim_id):
    """A claim for this treasurer to act on: never their own."""
    row = _find(conn, treasurer, claim_id)
    if row["member_id"] == treasurer["id"]:
        raise forbidden("You cannot do that to your own claim; another treasurer has to.")
    return row


def _tell_claimant(conn, row, kind, subject, message):
    # Removed members are still told, at their old address.
    owner = conn.execute("SELECT * FROM members WHERE id = ?", (row["member_id"],)).fetchone()
    mail.queue(conn, owner["email"], kind, subject, f"Hello {owner['name']},\n\n{message}\n")


def _summary(row):
    return f"claim {row['id']} for £{format_pounds(row['amount_pence'])} ({row['description']})"


def approve(app, conn, treasurer, claim_id):
    row = _find_to_decide(conn, treasurer, claim_id)
    if row["status"] != "submitted":
        raise conflict("Only a claim waiting for a decision can be approved.")
    seq = row["seq"]
    approvers = {
        r[0] for r in conn.execute("SELECT member_id FROM approvals WHERE claim_seq = ?", (seq,))
    }
    if treasurer["id"] in approvers:
        raise conflict("You have already approved this claim; another treasurer has to.")
    now = format_time(app.clock.now())
    conn.execute("INSERT INTO approvals VALUES (?, ?, ?)", (seq, treasurer["id"], now))

    # The limit is checked against the setting as it is at each approval.
    needed = 2 if row["amount_pence"] > settings.read(conn)["second_approval_over"] else 1
    if len(approvers) + 1 < needed:
        _record(app, conn, seq, treasurer, "first approval")
    else:
        _update(conn, seq, status="approved", approved_at=now)
        _record(app, conn, seq, treasurer, "approved")
        _tell_claimant(
            conn, row, "approved", f"Claim {row['id']} approved",
            f"Your {_summary(row)} has been approved.",
        )
    return _reply(conn, seq)


def reject(app, conn, treasurer, claim_id, body):
    row = _find_to_decide(conn, treasurer, claim_id)
    if row["status"] not in ("submitted", "approved"):
        raise conflict("Only a claim that has not been paid or closed can be turned down.")
    reason = fields.text(body, "reason", "Please say why the claim is being turned down.")
    conn.execute("DELETE FROM approvals WHERE claim_seq = ?", (row["seq"],))
    _update(conn, row["seq"], status="rejected", rejection_reason=reason, approved_at=None)
    _record(app, conn, row["seq"], treasurer, "rejected", {"reason": reason})
    _tell_claimant(
        conn, row, "rejected", f"Claim {row['id']} turned down",
        f"Your {_summary(row)} was turned down.\n\nReason: {reason}\n\n"
        "You can correct it and send it again.",
    )
    return _reply(conn, row["seq"])


def mark_paid(app, conn, treasurer, claim_id, body):
    row = _find_to_decide(conn, treasurer, claim_id)
    if row["status"] != "approved":
        raise conflict("Only an approved claim can be marked as paid.")
    reference = fields.text(body, "reference", "Please give the bank reference.", longest=200)
    reference = reference.strip()
    today = uk_date(app.clock.now())
    paid_on = today
    if body.get("paid_on") is not None:
        paid_on = fields.calendar_date(body, "paid_on", "Please give the payment date.")
    if paid_on > today:
        raise bad_input("The payment date cannot be in the future.", "paid_on")
    if paid_on < date.fromisoformat(row["spent_on"]):
        raise bad_input("The payment date cannot be before the money was spent.", "paid_on")
    paid_on = paid_on.isoformat()

    _update(conn, row["seq"], status="paid", paid_on=paid_on, reference=reference)
    _record(app, conn, row["seq"], treasurer, "paid",
            {"reference": reference, "paid_on": paid_on})
    _tell_claimant(
        conn, row, "paid", f"Claim {row['id']} paid",
        f"Your {_summary(row)} was paid on {paid_on}.\nBank reference: {reference}",
    )
    return _reply(conn, row["seq"])
