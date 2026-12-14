"""Claims and their life: submitted -> approved -> paid, or submitted -> rejected.

Members see only their own claims; treasurers see them all.
A treasurer cannot approve or reject their own claim.
"""

from . import validation
from .clock import stamp
from .errors import Refused


def _as_json(row) -> dict:
    claim = dict(row)
    claim["amount"] = validation.pounds_string(claim.pop("pence"))
    return claim


def _find(app, request, claim_id):
    """The claim, if it exists and the caller may see it."""
    row = app.db.execute("SELECT * FROM claims WHERE id = ?", (claim_id,)).fetchone()
    # "Not found" for other people's claims, so that ids reveal nothing.
    if not row or not (request.member["treasurer"] or row["member_id"] == request.member["id"]):
        raise Refused(404, "No such claim")
    return row


def submit(app, request):
    amount = validation.pence(request.body)
    description = validation.text(request.body, "description", 1000)
    spent_on = validation.spent_on(request.body, app.clock.today())
    added = app.db.execute(
        "INSERT INTO claims (member_id, pence, description, spent_on, submitted_at) "
        "VALUES (?, ?, ?, ?, ?)",
        (request.member["id"], amount, description, spent_on, stamp(app.clock.now())),
    )
    return 201, {"id": added.lastrowid}


def list_visible(app, request):
    rows = app.db.execute(
        "SELECT * FROM claims WHERE ? OR member_id = ? ORDER BY id",
        (request.member["treasurer"], request.member["id"]),
    )
    return 200, {"claims": [_as_json(row) for row in rows]}


def show(app, request, claim_id):
    return 200, _as_json(_find(app, request, claim_id))


def _require(claim, status: str) -> None:
    if claim["status"] != status:
        raise Refused(409, f"This claim is {claim['status']}; it must be {status} to do that")


def _refuse_own(request, claim) -> None:
    if claim["member_id"] == request.member["id"]:
        raise Refused(403, "Another treasurer has to decide on your own claim")


def _tell_claimant(app, claim, kind: str, subject: str, news: str) -> None:
    # Sent even to people who have since been removed: it is still their money.
    member = app.db.execute("SELECT * FROM members WHERE id = ?", (claim["member_id"],)).fetchone()
    amount = validation.pounds_string(claim["pence"])
    app.outbox.send(
        member["email"],
        kind,
        subject,
        f"Hello {member['name']},\n\nYour claim for £{amount}, spent on {claim['spent_on']}:\n\n"
        f"{claim['description']}\n\n{news}\n",
    )


def approve(app, request, claim_id):
    claim = _find(app, request, claim_id)
    _refuse_own(request, claim)
    _require(claim, "submitted")
    app.db.execute(
        "UPDATE claims SET status = 'approved', decided_at = ?, decided_by = ? WHERE id = ?",
        (stamp(app.clock.now()), request.member["id"], claim_id),
    )
    _tell_claimant(app, claim, "approved", "Your claim has been approved",
                   "has been approved. We will email you again when it has been paid.")
    return 200, {}


def reject(app, request, claim_id):
    claim = _find(app, request, claim_id)
    _refuse_own(request, claim)
    _require(claim, "submitted")
    reason = validation.text(request.body, "reason", 1000)
    app.db.execute(
        "UPDATE claims SET status = 'rejected', decided_at = ?, decided_by = ?, "
        "rejection_reason = ? WHERE id = ?",
        (stamp(app.clock.now()), request.member["id"], reason, claim_id),
    )
    _tell_claimant(app, claim, "rejected", "Your claim has been turned down",
                   f"has been turned down. The reason given was:\n\n{reason}")
    return 200, {}


def mark_paid(app, request, claim_id):
    claim = _find(app, request, claim_id)
    _require(claim, "approved")
    app.db.execute(
        "UPDATE claims SET status = 'paid', paid_at = ?, paid_by = ? WHERE id = ?",
        (stamp(app.clock.now()), request.member["id"], claim_id),
    )
    _tell_claimant(app, claim, "paid", "Your claim has been paid", "has been paid.")
    return 200, {}
