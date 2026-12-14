"""Expense claims.

A claim goes submitted -> approved -> paid, or submitted -> rejected.
Members see their own claims; treasurers see everyone's.
"""

from datetime import timedelta

from . import validate
from .clock import to_text
from .errors import Conflict, Forbidden, NotFound

SELECT = """
SELECT claims.*, members.name AS member_name, members.email AS member_email
FROM claims JOIN members ON members.id = claims.member_id
"""


def _pounds(pence):
    return f"{pence // 100}.{pence % 100:02d}"


def _as_json(row):
    claim = {key: row[key] for key in (
        "id", "member_id", "member_name", "description", "spent_on", "status", "submitted_at")}
    claim["amount"] = _pounds(row["amount_pence"])
    # These appear only once they have happened.
    for key in ("decided_at", "decided_by", "rejection_reason", "paid_at", "paid_by"):
        if row[key] is not None:
            claim[key] = row[key]
    return claim


def _find(request, claim_id):
    """The claim, if the person asking is allowed to see it."""
    row = request.conn.execute(SELECT + "WHERE claims.id = ?", (claim_id,)).fetchone()
    # Someone else's claim looks the same as a missing one.
    if not row or not (request.member["treasurer"] or row["member_id"] == request.member["id"]):
        raise NotFound("No such claim")
    return row


def submit(request):
    amount = validate.pence(request.body)
    description = validate.text(request.body, "description", 1000)
    # The extra hour allows for British Summer Time just after midnight.
    today = (request.now + timedelta(hours=1)).date()
    spent_on = validate.past_date(request.body, "spent_on", today)

    claim_id = request.conn.execute(
        "INSERT INTO claims (member_id, amount_pence, description, spent_on, submitted_at) "
        "VALUES (?, ?, ?, ?, ?)",
        (request.member["id"], amount, description, spent_on, to_text(request.now))).lastrowid

    treasurers = request.conn.execute(
        "SELECT email FROM members WHERE treasurer AND active AND id != ?",
        (request.member["id"],)).fetchall()
    for treasurer in treasurers:
        request.outbox.send(
            treasurer["email"], f"New claim #{claim_id} to look at",
            f"{request.member['name']} has claimed £{_pounds(amount)}, spent on {spent_on}:\n\n"
            f"{description}\n",
            "submitted")
    return 201, {"id": claim_id}


def list_visible(request):
    if request.member["treasurer"]:
        rows = request.conn.execute(SELECT + "ORDER BY claims.id")
    else:
        rows = request.conn.execute(SELECT + "WHERE member_id = ? ORDER BY claims.id",
                                    (request.member["id"],))
    return 200, {"claims": [_as_json(row) for row in rows]}


def show(request, claim_id):
    return 200, _as_json(_find(request, claim_id))


def _require_status(claim, status):
    if claim["status"] != status:
        raise Conflict(f"This claim is {claim['status']}; only a claim that is {status} "
                       "can be changed this way")


def _tell_claimant(request, claim, kind, outcome, extra=""):
    request.outbox.send(
        claim["member_email"], f"Your claim #{claim['id']} {outcome}",
        f"Hello {claim['member_name']},\n\nYour claim for £{_pounds(claim['amount_pence'])} "
        f"(spent on {claim['spent_on']}) {outcome}.\n\n{claim['description']}\n{extra}",
        kind)


def _decide(request, claim_id, status, reason=None):
    claim = _find(request, claim_id)
    if claim["member_id"] == request.member["id"]:
        raise Forbidden("You cannot decide your own claim; another treasurer needs to do it")
    _require_status(claim, "submitted")
    request.conn.execute(
        "UPDATE claims SET status = ?, decided_at = ?, decided_by = ?, rejection_reason = ? "
        "WHERE id = ?",
        (status, to_text(request.now), request.member["id"], reason, claim_id))
    return claim


def approve(request, claim_id):
    claim = _decide(request, claim_id, "approved")
    _tell_claimant(request, claim, "approved", "has been approved")
    return 200, {}


def reject(request, claim_id):
    reason = validate.text(request.body, "reason", 1000)
    claim = _decide(request, claim_id, "rejected", reason)
    _tell_claimant(request, claim, "rejected", "has been turned down", f"\nReason: {reason}\n")
    return 200, {}


def mark_paid(request, claim_id):
    claim = _find(request, claim_id)
    _require_status(claim, "approved")
    request.conn.execute(
        "UPDATE claims SET status = 'paid', paid_at = ?, paid_by = ? WHERE id = ?",
        (to_text(request.now), request.member["id"], claim_id))
    _tell_claimant(request, claim, "paid", "has been paid")
    return 200, {}
