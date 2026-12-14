"""The life of a claim.

    submitted -> approved -> paid
    submitted or approved -> rejected -> (resubmit) -> submitted
    submitted -> withdrawn

A treasurer may not approve, reject or pay their own claim.
"""

import json
from datetime import timedelta

from . import fields, mail, settings
from .clock import parse_stamp, stamp, uk_date
from .errors import Refused

DESCRIPTION_LIMIT = 140  # the width of the column in the group's spreadsheet
RECEIPT_LIMIT = 200
REASON_LIMIT = 500
REFERENCE_LIMIT = 100


def sees_all(member):
    return bool(member["treasurer"] or member["examiner"])


# Reading -------------------------------------------------------------------

def find(db, viewer, claim_id):
    """A member who asks for someone else's claim is told it does not exist."""
    claim = db.execute("SELECT * FROM claims WHERE id = ?", (claim_id,)).fetchone()
    if not claim or (claim["member_id"] != viewer["id"] and not sees_all(viewer)):
        raise Refused(404, "There is no such claim.")
    return claim


def public(db, claim):
    name = db.execute("SELECT name FROM members WHERE id = ?", (claim["member_id"],)).fetchone()[0]
    history = db.execute(
        "SELECT history.*, members.name FROM history JOIN members ON members.id = member_id"
        " WHERE claim_id = ? ORDER BY history.id", (claim["id"],))
    approvals = db.execute(
        "SELECT approvals.*, members.name FROM approvals JOIN members ON members.id = treasurer_id"
        " WHERE claim_id = ? ORDER BY approved_at, treasurer_id", (claim["id"],))
    return {
        "id": claim["id"],
        "member_id": claim["member_id"],
        "member_name": name,
        "amount": fields.pounds(claim["amount"]),
        "miles": claim["miles"],
        "category": claim["category"],
        "description": claim["description"],
        "spent_on": claim["spent_on"],
        "receipt": claim["receipt"],
        "status": claim["status"],
        "submitted_at": claim["submitted_at"],
        "reason": claim["reason"],
        "paid_on": claim["paid_on"],
        "reference": claim["reference"],
        "approvals": [{"who_id": row["treasurer_id"], "who": row["name"],
                       "when": row["approved_at"]} for row in approvals],
        "history": [{"when": row["at"], "who_id": row["member_id"], "who": row["name"],
                     "what": row["what"], **json.loads(row["details"])} for row in history],
    }


def list_claims(db, viewer):
    rows = db.execute("SELECT * FROM claims WHERE ? OR member_id = ? ORDER BY submitted_at, id",
                      (sees_all(viewer), viewer["id"])).fetchall()
    return {"claims": [public(db, row) for row in rows]}


# Sending in ----------------------------------------------------------------

def _category(value, categories):
    if value is None or (isinstance(value, str) and not value.strip()):
        return "other"
    if isinstance(value, str):
        wanted = value.strip().casefold()
        for category in categories:
            if category.casefold() == wanted:
                return category
    raise Refused(400, "category must be one of: " + ", ".join(categories))


def _checked_details(body, limits, categories):
    """Everything about a claim that today's rules decide, apart from its date."""
    miles = body.get("miles")
    if miles is not None:
        if body.get("amount") is not None:
            raise Refused(400, "Send miles or an amount, not both.")
        miles = fields.whole_number(miles, "miles", 1, 1_000_000)
        amount = miles * limits["mileage_rate"]
    else:
        amount = fields.money(body.get("amount"), "amount")
    if amount > limits["largest_claim"]:
        raise Refused(400, f"The most for one claim is £{fields.pounds(limits['largest_claim'])}. "
                           "Bigger sums go to the committee and are paid by invoice.")

    description = fields.text(body.get("description"), "description", DESCRIPTION_LIMIT)
    receipt = body.get("receipt")
    needs_receipt = miles is None and amount >= limits["receipt_from"]
    if needs_receipt or (receipt is not None and receipt != ""):
        receipt = fields.text(receipt, "receipt (say where it is)", RECEIPT_LIMIT)
    else:
        receipt = None
    return {"amount": amount, "miles": miles, "description": description, "receipt": receipt,
            "category": _category(body.get("category"), categories)}


def _check_spent_on(value, sent_on, window):
    """sent_on is the UK date the claim was first sent; window is in days."""
    spent_on = fields.a_date(value, "spent_on")
    if spent_on < sent_on - timedelta(days=window):
        raise Refused(400, f"Claims must be sent within {window} days of spending the money.")
    return spent_on


def _same_words(description):
    return " ".join(description.split()).casefold()


def _check_not_duplicate(db, member_id, details, claim_id=None):
    rows = db.execute(
        "SELECT id, description FROM claims WHERE member_id = ? AND amount = ? AND spent_on = ?"
        " AND status NOT IN ('rejected', 'withdrawn') AND id IS NOT ? ORDER BY submitted_at, id",
        (member_id, details["amount"], details["spent_on"], claim_id))
    for row in rows:
        if _same_words(row["description"]) == _same_words(details["description"]):
            raise Refused(409, f"This looks the same as claim {row['id']}.",
                          duplicate_of=row["id"])


def _record(db, claim_id, now, actor, what, **details):
    db.execute("INSERT INTO history (claim_id, at, member_id, what, details) VALUES (?, ?, ?, ?, ?)",
               (claim_id, stamp(now), actor["id"], what, json.dumps(details)))


def _snapshot(details):
    """What was sent in, for the history."""
    return {**details, "amount": fields.pounds(details["amount"])}


def submit(db, now, actor, body, categories):
    limits = settings.load(db)
    details = _checked_details(body, limits, categories)
    today = uk_date(now)
    spent_on = _check_spent_on(body.get("spent_on"), today, limits["claim_window_days"])
    if spent_on > today:
        raise Refused(400, "spent_on cannot be in the future.")
    details["spent_on"] = body["spent_on"]
    _check_not_duplicate(db, actor["id"], details)
    claim_id = db.execute(
        "INSERT INTO claims (member_id, amount, miles, category, description, spent_on, receipt,"
        " status, submitted_at) VALUES (:member_id, :amount, :miles, :category, :description,"
        " :spent_on, :receipt, 'submitted', :submitted_at)",
        {**details, "member_id": actor["id"], "submitted_at": stamp(now)}).lastrowid
    _record(db, claim_id, now, actor, "submitted", **_snapshot(details))
    return {"id": claim_id}


def resubmit(db, now, actor, claim_id, body, categories):
    """Fields left out of the body keep their old values."""
    claim = _own(db, actor, claim_id)
    _require_status(claim, "rejected")
    merged = {name: claim[name] for name in
              ("description", "spent_on", "receipt", "category", "miles")}
    merged["amount"] = None if claim["miles"] is not None else fields.pounds(claim["amount"])
    # Sending one of amount and miles replaces the other.
    if body.get("amount") is not None:
        merged["miles"] = None
    if body.get("miles") is not None:
        merged["amount"] = None
    merged.update({name: body[name] for name in merged if name in body})

    limits = settings.load(db)
    details = _checked_details(merged, limits, categories)
    details["spent_on"] = merged["spent_on"]
    if merged["spent_on"] != claim["spent_on"]:
        first_sent = uk_date(parse_stamp(claim["submitted_at"]))
        spent_on = _check_spent_on(merged["spent_on"], first_sent, limits["claim_window_days"])
        if spent_on > uk_date(now):
            raise Refused(400, "spent_on cannot be in the future.")
    _check_not_duplicate(db, actor["id"], details, claim_id)
    db.execute("UPDATE claims SET amount = :amount, miles = :miles, category = :category,"
               " description = :description, spent_on = :spent_on, receipt = :receipt,"
               " status = 'submitted', reason = NULL WHERE id = :id",
               {**details, "id": claim_id})
    _record(db, claim_id, now, actor, "resubmitted", **_snapshot(details))


def withdraw(db, now, actor, claim_id):
    claim = _own(db, actor, claim_id)
    _require_status(claim, "submitted")
    db.execute("UPDATE claims SET status = 'withdrawn' WHERE id = ?", (claim_id,))
    _record(db, claim_id, now, actor, "withdrawn")


def _own(db, actor, claim_id):
    claim = find(db, actor, claim_id)
    if claim["member_id"] != actor["id"]:
        raise Refused(403, "Only the person who sent a claim can do that.")
    return claim


def _require_status(claim, *allowed):
    if claim["status"] not in allowed:
        raise Refused(409, f"That cannot be done: the claim is {claim['status']}.")


# Treasurers' decisions -----------------------------------------------------

def _for_decision(db, treasurer, claim_id):
    claim = find(db, treasurer, claim_id)
    if claim["member_id"] == treasurer["id"]:
        raise Refused(403, "This is your own claim. Another treasurer has to deal with it.")
    return claim


def _claimant(db, claim):
    return db.execute("SELECT * FROM members WHERE id = ?", (claim["member_id"],)).fetchone()


def approve(db, now, treasurer, claim_id):
    claim = _for_decision(db, treasurer, claim_id)
    _require_status(claim, "submitted")
    approvers = {row[0] for row in db.execute(
        "SELECT treasurer_id FROM approvals WHERE claim_id = ?", (claim_id,))}
    needed = 2 if claim["amount"] > settings.load(db)["second_approval_over"] else 1
    complete = len(approvers | {treasurer["id"]}) >= needed
    if treasurer["id"] in approvers and not complete:
        raise Refused(409, "You have already approved this claim. "
                           "It needs a second treasurer.")
    db.execute("INSERT OR IGNORE INTO approvals (claim_id, treasurer_id, approved_at)"
               " VALUES (?, ?, ?)", (claim_id, treasurer["id"], stamp(now)))
    _record(db, claim_id, now, treasurer, "approved", final=complete)
    if complete:
        db.execute("UPDATE claims SET status = 'approved', approved_at = ? WHERE id = ?",
                   (stamp(now), claim_id))
        mail.claim_approved(db, _claimant(db, claim), claim)


def reject(db, now, treasurer, claim_id, body):
    claim = _for_decision(db, treasurer, claim_id)
    _require_status(claim, "submitted", "approved")
    reason = fields.text(body.get("reason"), "reason", REASON_LIMIT).strip()
    db.execute("DELETE FROM approvals WHERE claim_id = ?", (claim_id,))
    db.execute("UPDATE claims SET status = 'rejected', approved_at = NULL, reason = ?"
               " WHERE id = ?", (reason, claim_id))
    _record(db, claim_id, now, treasurer, "rejected", reason=reason)
    mail.claim_rejected(db, _claimant(db, claim), claim, reason)


def mark_paid(db, now, treasurer, claim_id, body):
    claim = _for_decision(db, treasurer, claim_id)
    _require_status(claim, "approved")
    reference = fields.text(body.get("reference"), "reference (from the bank)",
                            REFERENCE_LIMIT).strip()
    today = uk_date(now)
    paid_on = today
    if body.get("paid_on") not in (None, ""):
        paid_on = fields.a_date(body["paid_on"], "paid_on")
    if paid_on > today:
        raise Refused(400, "paid_on cannot be in the future.")
    if paid_on < fields.a_date(claim["spent_on"], "spent_on"):
        raise Refused(400, "paid_on cannot be before the money was spent.")
    db.execute("UPDATE claims SET status = 'paid', paid_on = ?, reference = ? WHERE id = ?",
               (paid_on.isoformat(), reference, claim_id))
    _record(db, claim_id, now, treasurer, "paid",
            paid_on=paid_on.isoformat(), reference=reference)
    mail.claim_paid(db, _claimant(db, claim), find(db, treasurer, claim_id))
