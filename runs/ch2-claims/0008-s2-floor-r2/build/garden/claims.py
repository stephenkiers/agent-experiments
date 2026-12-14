"""Claims and their life: submitted -> approved or rejected; approved -> paid."""

from . import clock, validate
from .errors import Refused
from .mail import Email

SELECT = "SELECT c.*, m.name AS member_name FROM claims c JOIN members m ON m.id = c.member_id"


def _public(row):
    claim = {key: row[key] for key in (
        "id", "member_id", "member_name", "description", "spent_on", "status",
        "submitted_at", "decided_at", "decided_by", "reason", "paid_at", "paid_by",
    )}
    claim["amount"] = validate.pounds_text(row["amount_pence"])
    return claim


def _find(req, claim_id):
    """A claim the caller may see. Other people's look as if they do not exist."""
    row = req.db.execute(f"{SELECT} WHERE c.id = ?", (claim_id,)).fetchone()
    if not row or not (req.member["treasurer"] or row["member_id"] == req.member["id"]):
        raise Refused(404, "No such claim")
    return row


def list_claims(req):
    if req.member["treasurer"]:
        rows = req.db.execute(f"{SELECT} ORDER BY c.id")
    else:
        rows = req.db.execute(f"{SELECT} WHERE c.member_id = ? ORDER BY c.id", (req.member["id"],))
    return 200, {"claims": [_public(row) for row in rows]}


def show(req, claim_id):
    return 200, _public(_find(req, claim_id))


def submit(req):
    amount = validate.pence(req.body)
    description = validate.text(req.body, "description", 500)
    spent = validate.spent_on(req.body, req.now)
    claim_id = req.db.execute(
        "INSERT INTO claims (member_id, amount_pence, description, spent_on, submitted_at) "
        "VALUES (?, ?, ?, ?, ?)",
        (req.member["id"], amount, description, spent, clock.stamp(req.now)),
    ).lastrowid

    others = req.db.execute(
        "SELECT * FROM members WHERE treasurer = 1 AND active = 1 AND id != ?", (req.member["id"],)
    )
    for treasurer in others:
        req.outbox.append(Email(
            to=treasurer["email"],
            subject=f"New expense claim #{claim_id} to look at",
            body=(
                f"Hello {treasurer['name']},\n\n{req.member['name']} has claimed "
                f"£{validate.pounds_text(amount)} for:\n\n{description}\n\nSpent on {spent}.\n"
            ),
            kind="new_claim",
        ))
    return 201, {"id": claim_id}


def approve(req, claim_id):
    row = _find(req, claim_id)
    _forbid_own(req, row)
    _move(req, row, "submitted", "approved",
          decided_at=clock.stamp(req.now), decided_by=req.member["id"])
    _tell_claimant(req, row, "approved", "has been approved. It will be paid to you soon.")
    return 200, {}


def reject(req, claim_id):
    row = _find(req, claim_id)
    _forbid_own(req, row)
    reason = validate.text(req.body, "reason", 500)
    _move(req, row, "submitted", "rejected",
          decided_at=clock.stamp(req.now), decided_by=req.member["id"], reason=reason)
    _tell_claimant(req, row, "rejected", f"has been turned down.\n\nReason: {reason}")
    return 200, {}


def mark_paid(req, claim_id):
    row = _find(req, claim_id)
    _move(req, row, "approved", "paid", paid_at=clock.stamp(req.now), paid_by=req.member["id"])
    _tell_claimant(req, row, "paid", "has been paid.")
    return 200, {}


def _forbid_own(req, row):
    if row["member_id"] == req.member["id"]:
        raise Refused(403, "Another treasurer has to decide your own claim")


def _move(req, row, from_status, to_status, **changes):
    if row["status"] != from_status:
        raise Refused(409, f"This claim is {row['status']}, so it cannot be marked {to_status}")
    changes["status"] = to_status
    # Column names come from the keyword arguments above, never from the caller.
    columns = ", ".join(f"{name} = ?" for name in changes)
    req.db.execute(f"UPDATE claims SET {columns} WHERE id = ?", (*changes.values(), row["id"]))


def _tell_claimant(req, row, kind, news):
    # Sent even to someone since removed from the group: it is still their money.
    member = req.db.execute("SELECT * FROM members WHERE id = ?", (row["member_id"],)).fetchone()
    req.outbox.append(Email(
        to=member["email"],
        subject=f"Your expense claim #{row['id']}: {kind}",
        body=(
            f"Hello {member['name']},\n\nYour claim for £{validate.pounds_text(row['amount_pence'])} "
            f"({row['description']}, spent on {row['spent_on']}) {news}\n"
        ),
        kind=kind,
    ))
