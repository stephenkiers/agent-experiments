"""Claims and what can happen to them.

    submitted -> approved -> paid            (paid is final)
    submitted or approved -> rejected -> submitted again
    submitted -> withdrawn                   (final)
"""
import csv
import io
import json
import re
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

from . import mail, members, settings
from .common import Refused, parse_date, pence, pounds, stamp, text, uk_date

CSV_COLUMNS = ["number", "member", "category", "spent_on", "amount", "status", "paid_on",
               "reference"]


def sees_everything(member):
    return bool(member["treasurer"] or member["examiner"])


def _find(db, viewer, claim_id):
    claim = db.execute("SELECT * FROM claims WHERE id = ?", (claim_id,)).fetchone()
    # Another member's claim looks exactly like one that does not exist.
    if not claim or (claim["member_id"] != viewer["id"] and not sees_everything(viewer)):
        raise Refused(404, "No such claim.")
    return claim


def _require_status(claim, *allowed):
    if claim["status"] not in allowed:
        raise Refused(409, f"This claim is {claim['status']}, so that cannot be done.")


def _require_owner(claim, member):
    if claim["member_id"] != member["id"]:
        raise Refused(403, "Only the person whose claim it is can do that.")


def _record(db, claim_id, now, actor, what, **detail):
    db.execute("INSERT INTO history (claim_id, at, who, what, detail) VALUES (?, ?, ?, ?, ?)",
               (claim_id, stamp(now), actor["id"], what, json.dumps(detail)))


def public(db, claim):
    steps = db.execute(
        "SELECT history.*, members.name FROM history JOIN members ON members.id = history.who "
        "WHERE claim_id = ? ORDER BY history.id", (claim["id"],))
    result = {
        "id": claim["id"],
        "member_id": claim["member_id"],
        "member_name": members.get(db, claim["member_id"])["name"],
        "amount": pounds(claim["amount"]),
        **{name: claim[name] for name in ("category", "description", "spent_on", "status")},
        "history": [{"at": s["at"], "who": s["who"], "name": s["name"], "what": s["what"],
                     **json.loads(s["detail"])} for s in steps],
        "approved_by": [r[0] for r in db.execute(
            "SELECT treasurer_id FROM approvals WHERE claim_id = ?", (claim["id"],))],
    }
    for name in ("receipt", "miles", "rejection_reason", "paid_on", "reference"):
        if claim[name] is not None:
            result[name] = claim[name]
    return result


def visible(db, viewer):
    rows = db.execute("SELECT * FROM claims ORDER BY id").fetchall()
    return [public(db, c) for c in rows
            if sees_everything(viewer) or c["member_id"] == viewer["id"]]


def one(db, viewer, claim_id):
    return public(db, _find(db, viewer, claim_id))


# --- what members do ---------------------------------------------------------

def _mileage(data, rate):
    """(miles as text, amount in pence) for a claim given as a distance."""
    miles = str(data["miles"])
    if not re.fullmatch(r"[0-9]{1,5}(\.[0-9])?", miles):
        raise Refused(400, "'miles' must be a distance like \"12\" or \"12.5\"")
    return miles, int((Decimal(miles) * rate).quantize(Decimal(1), ROUND_HALF_UP))


def _checked_fields(db, data, categories, old=None):
    """The claim's contents after applying `data`, checked against today's rules.

    `old` is the rejected claim being corrected; anything not sent is kept from it.
    """
    limits = settings.load(db)
    fields = {n: old[n] if old else None
              for n in ("amount", "miles", "description", "spent_on", "category", "receipt")}

    if "amount" in data:
        fields["amount"], fields["miles"] = pence(data["amount"], "amount"), None
    elif "miles" in data:
        fields["miles"], fields["amount"] = _mileage(data, limits["mileage_rate"])
    if fields["amount"] is None:
        raise Refused(400, "'amount' is required")
    if fields["amount"] <= 0:
        raise Refused(400, "The amount must be more than nothing.")
    if fields["amount"] > limits["largest_claim"]:
        raise Refused(400, f"The most for one claim is £{pounds(limits['largest_claim'])}. "
                           "Bigger sums go to the committee and are paid by invoice.")

    if "description" in data or not old:
        fields["description"] = text(data, "description", 500)
    if "spent_on" in data or not old:
        fields["spent_on"] = text(data, "spent_on", 10)

    if data.get("category") not in (None, ""):
        fields["category"] = data["category"]
    fields["category"] = fields["category"] or "other"
    if fields["category"] not in categories:
        raise Refused(400, "That category is not on the list.", categories=categories)

    if "receipt" in data:
        blank = data["receipt"] is None or data["receipt"] == ""
        fields["receipt"] = None if blank else text(data, "receipt", 200)
    if fields["amount"] >= limits["receipt_from"] and not fields["receipt"]:
        raise Refused(400, f"A claim of £{pounds(limits['receipt_from'])} or more must say "
                           "where its receipt is, in 'receipt'.")
    return fields


def _check_date(db, spent_on, first_sent, today):
    spent = parse_date(spent_on, "spent_on")
    if spent > today:
        raise Refused(400, "'spent_on' is in the future.")
    window = settings.load(db)["claim_window_days"]
    if first_sent - spent > timedelta(days=window):
        raise Refused(400, f"Claims must be sent within {window} days of spending the money.")


def _check_not_duplicate(db, member_id, fields, own_id=None):
    def plain(description):
        return " ".join(description.split()).casefold()

    rows = db.execute(
        "SELECT id, description FROM claims WHERE member_id = ? AND amount = ? AND spent_on = ? "
        "AND status NOT IN ('rejected', 'withdrawn') ORDER BY id",
        (member_id, fields["amount"], fields["spent_on"]))
    for row in rows:
        if row["id"] != own_id and plain(row["description"]) == plain(fields["description"]):
            raise Refused(409, f"This looks the same as claim {row['id']}.",
                          duplicate_of=row["id"])


def submit(db, now, member, data, categories):
    fields = _checked_fields(db, data, categories)
    today = uk_date(now)
    _check_date(db, fields["spent_on"], today, today)
    _check_not_duplicate(db, member["id"], fields)
    columns = {**fields, "member_id": member["id"], "status": "submitted",
               "first_sent": today.isoformat(), "waiting_since": stamp(now)}
    claim_id = db.execute(
        f"INSERT INTO claims ({', '.join(columns)}) VALUES ({', '.join('?' * len(columns))})",
        list(columns.values())).lastrowid
    _record(db, claim_id, now, member, "submitted")
    return claim_id


def resubmit(db, now, member, claim_id, data, categories):
    claim = _find(db, member, claim_id)
    _require_owner(claim, member)
    _require_status(claim, "rejected")
    fields = _checked_fields(db, data, categories, old=claim)
    # The time limit was met by the first submission; only a new date is checked.
    if fields["spent_on"] != claim["spent_on"]:
        _check_date(db, fields["spent_on"], date.fromisoformat(claim["first_sent"]), uk_date(now))
    _check_not_duplicate(db, member["id"], fields, own_id=claim_id)
    previous = {n: pounds(claim[n]) if n == "amount" else claim[n]
                for n in fields if fields[n] != claim[n]}
    columns = {**fields, "status": "submitted", "waiting_since": stamp(now),
               "approved_at": None, "rejection_reason": None}
    db.execute(f"UPDATE claims SET {', '.join(c + ' = ?' for c in columns)} WHERE id = ?",
               [*columns.values(), claim_id])
    _record(db, claim_id, now, member, "resubmitted", previous=previous)


def withdraw(db, now, member, claim_id):
    claim = _find(db, member, claim_id)
    _require_owner(claim, member)
    _require_status(claim, "submitted")
    db.execute("UPDATE claims SET status = 'withdrawn' WHERE id = ?", (claim_id,))
    _record(db, claim_id, now, member, "withdrawn")


# --- what treasurers do ------------------------------------------------------

def _tell_member(db, claim, kind, subject, message):
    # Removed members are still told, at the address we have for them.
    owner = members.get(db, claim["member_id"])
    mail.queue(db, owner["email"], kind, subject,
               f"Hello {owner['name']},\n\nYour claim {claim['id']} for "
               f"£{pounds(claim['amount'])} ({claim['description']}) {message}\n")


def approve(db, now, treasurer, claim_id):
    claim = _find(db, treasurer, claim_id)
    _require_status(claim, "submitted")
    if claim["member_id"] == treasurer["id"]:
        raise Refused(403, "You cannot approve your own claim; another treasurer has to.")

    # Only people who are still treasurers count towards the two.
    approvers = {r[0] for r in db.execute(
        "SELECT treasurer_id FROM approvals JOIN members ON members.id = treasurer_id "
        "WHERE claim_id = ? AND members.treasurer", (claim_id,))}
    limit = settings.load(db)["second_approval_over"]
    needed = 2 if claim["amount"] > limit else 1
    if treasurer["id"] in approvers and len(approvers) < needed:
        raise Refused(409, "You have already approved this; a second treasurer has to.")
    approvers.add(treasurer["id"])
    db.execute("INSERT OR IGNORE INTO approvals VALUES (?, ?)", (claim_id, treasurer["id"]))
    _record(db, claim_id, now, treasurer, "approved", second_approval_over=pounds(limit))
    if len(approvers) >= needed:
        db.execute("UPDATE claims SET status = 'approved', approved_at = ? WHERE id = ?",
                   (stamp(now), claim_id))
        _tell_member(db, claim, "approved", f"Claim {claim_id} approved", "has been approved.")


def reject(db, now, treasurer, claim_id, data):
    claim = _find(db, treasurer, claim_id)
    _require_status(claim, "submitted", "approved")
    reason = text(data, "reason", 500)
    db.execute("UPDATE claims SET status = 'rejected', rejection_reason = ?, approved_at = NULL "
               "WHERE id = ?", (reason, claim_id))
    db.execute("DELETE FROM approvals WHERE claim_id = ?", (claim_id,))
    _record(db, claim_id, now, treasurer, "rejected", reason=reason)
    _tell_member(db, claim, "rejected", f"Claim {claim_id} turned down",
                 f"has been turned down.\n\nReason: {reason}\n\nYou can correct it and send "
                 "it again.")


def mark_paid(db, now, treasurer, claim_id, data):
    claim = _find(db, treasurer, claim_id)
    _require_status(claim, "approved")
    if claim["member_id"] == treasurer["id"]:
        raise Refused(403, "Another treasurer has to mark your own claim as paid.")
    reference = text(data, "reference", 100, one_line=True).strip()
    today = uk_date(now)
    given = data.get("paid_on")
    paid_on = today if given in (None, "") else parse_date(given, "paid_on")
    if paid_on > today or paid_on < date.fromisoformat(claim["spent_on"]):
        raise Refused(400, "'paid_on' must be between the day the money was spent and today.")
    db.execute("UPDATE claims SET status = 'paid', paid_on = ?, reference = ? WHERE id = ?",
               (paid_on.isoformat(), reference, claim_id))
    _record(db, claim_id, now, treasurer, "paid", paid_on=paid_on.isoformat(),
            reference=reference)
    _tell_member(db, claim, "paid", f"Claim {claim_id} paid",
                 f"was paid on {paid_on.isoformat()}, bank reference {reference}.")


# --- the accounts ------------------------------------------------------------

def _spreadsheet_safe(value):
    """Stop a spreadsheet running a name or reference as a formula."""
    return "'" + value if value.startswith(("=", "+", "-", "@", "\t", "\r")) else value


def export_csv(db, year=None):
    """Every claim, oldest first; with `year`, those spent from 1 April that year to 31 March."""
    where, values = "", ()
    if year is not None:
        if not re.fullmatch(r"[0-9]{4}", year):
            raise Refused(400, "'year' is the year the financial year starts, like 2026")
        where = "WHERE spent_on BETWEEN ? AND ?"
        values = (f"{year}-04-01", f"{int(year) + 1:04d}-03-31")
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(CSV_COLUMNS)
    for c in db.execute(f"SELECT claims.*, members.name FROM claims JOIN members "
                        f"ON members.id = member_id {where} ORDER BY claims.id", values):
        writer.writerow([c["id"], _spreadsheet_safe(c["name"]), _spreadsheet_safe(c["category"]),
                         c["spent_on"], pounds(c["amount"]), c["status"], c["paid_on"] or "",
                         _spreadsheet_safe(c["reference"] or "")])
    return output.getvalue()
