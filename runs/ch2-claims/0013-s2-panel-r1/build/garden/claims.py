"""Claims and the steps they go through.

    submitted -> approved -> paid
    submitted or approved -> rejected -> (resubmit) submitted
    submitted -> withdrawn
"""

import json

from . import fields, mail, members, settings
from .clock import stamp
from .errors import Refused


# ---- reading ---------------------------------------------------------------

def _find(app, request, claim_id):
    """The claim, if this person may see it. Otherwise it 'does not exist'."""
    claim = app.db.execute("SELECT * FROM claims WHERE id = ?", (claim_id,)).fetchone()
    if claim is None or not (request.reads_all or claim["member_id"] == request.member["id"]):
        raise Refused(404, "no such claim")
    return claim


def _view(app, claim):
    steps = app.db.execute(
        "SELECT history.*, members.name FROM history JOIN members ON members.id = history.who"
        " WHERE claim_id = ? ORDER BY history.id", (claim["id"],)).fetchall()
    view = {
        "id": claim["id"],
        "member_id": claim["member_id"],
        "amount": fields.pounds(claim["pence"]),
        **{key: claim[key] for key in ("description", "spent_on", "category", "status")},
        "history": [{"when": step["at"], "who": step["who"], "who_name": step["name"],
                     "what": step["what"], **json.loads(step["details"])} for step in steps],
    }
    for key in ("receipt", "reason", "paid_on", "reference"):
        if claim[key] is not None:
            view[key] = claim[key]
    return view


def listing(app, request):
    if request.reads_all:
        rows = app.db.execute("SELECT * FROM claims ORDER BY id").fetchall()
    else:
        rows = app.db.execute("SELECT * FROM claims WHERE member_id = ? ORDER BY id",
                              (request.member["id"],)).fetchall()
    return 200, {"claims": [_view(app, row) for row in rows]}


def show(app, request, claim_id):
    return 200, _view(app, _find(app, request, claim_id))


# ---- what a member sends in -------------------------------------------------

def _category(app, value):
    if value is None or value == "":
        value = "other"
    if isinstance(value, str):
        for name in app.categories:
            if name.casefold() == value.strip().casefold():
                return name
    raise Refused(400, "that category is not on the list", categories=app.categories)


def _checked(app, body, old=None):
    """Validate a new claim, or a correction to the rejected claim `old`."""
    limits = settings.current(app.db)
    today = app.clock.today()
    if old:  # anything not sent again stays as it was
        body = {"amount": fields.pounds(old["pence"]), "description": old["description"],
                "spent_on": old["spent_on"], "receipt": old["receipt"], **body}

    pence = fields.pence(body.get("amount"), "amount")
    if pence == 0:
        raise Refused(400, "amount must be more than zero")
    if pence > limits["largest_claim"]:
        raise Refused(400, f"the most for one claim is {fields.pounds(limits['largest_claim'])}; "
                           "bigger sums go to the committee and are paid by invoice")

    description = fields.text(body.get("description"), "description")

    spent_on = fields.day(body.get("spent_on"), "spent_on")
    if spent_on > today:
        raise Refused(400, "spent_on cannot be in the future")
    # The time limit applies to the first time a claim is sent, not to
    # resubmitting; a changed date is judged as if it had been sent then.
    if not old or body["spent_on"] != old["spent_on"]:
        sent = fields.day(old["submitted_on"], "submitted_on") if old else today
        if (sent - spent_on).days > limits[settings.WINDOW]:
            raise Refused(400, f"claims must be sent within {limits[settings.WINDOW]} days "
                               "of the money being spent")

    # A claim keeps its category even if that has since left the list.
    if old and "category" not in body:
        category = old["category"]
    else:
        category = _category(app, body.get("category"))

    receipt = body.get("receipt")
    if receipt is not None and receipt != "":
        receipt = fields.text(receipt, "receipt", 200)
    else:
        receipt = None
    if pence >= limits["receipt_from"] and not (receipt and receipt.strip()):
        raise Refused(400, f"a claim of {fields.pounds(limits['receipt_from'])} or more must say "
                           "where its receipt is, in the field 'receipt'")

    return {"pence": pence, "description": description, "spent_on": body["spent_on"],
            "category": category, "receipt": receipt}


def _refuse_duplicate(app, member_id, new, claim_id=None):
    def normal(description):
        return " ".join(description.split()).casefold()

    rows = app.db.execute(
        "SELECT id, description FROM claims WHERE member_id = ? AND pence = ? AND spent_on = ?"
        " AND status NOT IN ('rejected', 'withdrawn') AND id IS NOT ? ORDER BY id",
        (member_id, new["pence"], new["spent_on"], claim_id))
    for row in rows:
        if normal(row["description"]) == normal(new["description"]):
            raise Refused(409, f"this looks the same as claim {row['id']}",
                          duplicate_of=row["id"])


def _record(app, request, claim_id, what, **details):
    app.db.execute(
        "INSERT INTO history (claim_id, at, who, what, details) VALUES (?, ?, ?, ?, ?)",
        (claim_id, stamp(app.clock.now()), request.member["id"], what, json.dumps(details)))


def _as_sent(new):
    """The content of a claim, kept in its history so corrections can be traced."""
    details = {key: value for key, value in new.items() if key != "pence" and value is not None}
    return {"amount": fields.pounds(new["pence"]), **details}


def submit(app, request):
    request.require_claimant()
    member_id = request.member["id"]
    new = _checked(app, request.body)
    _refuse_duplicate(app, member_id, new)
    claim_id = app.db.execute(
        "INSERT INTO claims (member_id, pence, description, spent_on, category, receipt,"
        " status, submitted_on) VALUES (?, ?, ?, ?, ?, ?, 'submitted', ?)",
        (member_id, new["pence"], new["description"], new["spent_on"], new["category"],
         new["receipt"], app.clock.today().isoformat())).lastrowid
    _record(app, request, claim_id, "submitted", **_as_sent(new))
    return 201, {"id": claim_id}


def _own_claim(app, request, claim_id, status, action):
    """A claim the caller sent in and that is at the step `action` applies to."""
    request.require_claimant()
    claim = _find(app, request, claim_id)
    if claim["member_id"] != request.member["id"]:
        raise Refused(403, f"only the person who sent a claim can have it {action}")
    if claim["status"] != status:
        raise Refused(409, f"only a claim that is {status} can be {action}")
    return claim


def resubmit(app, request, claim_id):
    claim = _own_claim(app, request, claim_id, "rejected", "resubmitted")
    new = _checked(app, request.body, old=claim)
    _refuse_duplicate(app, claim["member_id"], new, claim_id)
    app.db.execute(
        "UPDATE claims SET pence = ?, description = ?, spent_on = ?, category = ?, receipt = ?,"
        " status = 'submitted', reason = NULL, approved_at = NULL WHERE id = ?",
        (new["pence"], new["description"], new["spent_on"], new["category"], new["receipt"],
         claim_id))
    _record(app, request, claim_id, "resubmitted", **_as_sent(new))
    return 200, {}


def withdraw(app, request, claim_id):
    _own_claim(app, request, claim_id, "submitted", "withdrawn")
    app.db.execute("UPDATE claims SET status = 'withdrawn' WHERE id = ?", (claim_id,))
    _record(app, request, claim_id, "withdrawn")
    return 200, {}


# ---- what a treasurer does --------------------------------------------------

def _tell_owner(app, claim, kind, subject, news):
    # Looked up directly: removed members are still told about their claims.
    owner = app.db.execute("SELECT * FROM members WHERE id = ?", (claim["member_id"],)).fetchone()
    mail.queue(app.db, owner["email"], kind, subject,
               f"Hello {owner['name']},\n\nYour claim {claim['id']} for "
               f"£{fields.pounds(claim['pence'])} ({claim['description']}) {news}\n")


def approve(app, request, claim_id):
    request.require_treasurer()
    claim = _find(app, request, claim_id)
    treasurer_id = request.member["id"]
    if claim["member_id"] == treasurer_id:
        raise Refused(403, "another treasurer has to approve your claim")
    if claim["status"] != "submitted":
        raise Refused(409, f"this claim is already {claim['status']}")

    given = {row[0] for row in app.db.execute(
        "SELECT treasurer_id FROM approvals WHERE claim_id = ?", (claim_id,))}
    # Judged against the limit as it is now, at each approval.
    needed = 2 if claim["pence"] > settings.current(app.db)["second_approval_over"] else 1
    if treasurer_id in given and len(given) < needed:
        raise Refused(409, "you have approved this; a different treasurer must give the second")

    app.db.execute("INSERT OR IGNORE INTO approvals VALUES (?, ?)", (claim_id, treasurer_id))
    _record(app, request, claim_id, "approved")
    if len(given | {treasurer_id}) >= needed:
        app.db.execute("UPDATE claims SET status = 'approved', approved_at = ? WHERE id = ?",
                       (stamp(app.clock.now()), claim_id))
        _tell_owner(app, claim, "approved", "Your claim was approved", "has been approved.")
    return 200, {}


def reject(app, request, claim_id):
    request.require_treasurer()
    claim = _find(app, request, claim_id)
    if claim["status"] not in ("submitted", "approved"):
        raise Refused(409, f"a {claim['status']} claim cannot be rejected")
    reason = fields.text(request.body.get("reason"), "reason")
    app.db.execute("UPDATE claims SET status = 'rejected', reason = ?, approved_at = NULL"
                   " WHERE id = ?", (reason, claim_id))
    app.db.execute("DELETE FROM approvals WHERE claim_id = ?", (claim_id,))
    _record(app, request, claim_id, "rejected", reason=reason)
    _tell_owner(app, claim, "rejected", "Your claim was turned down",
                f"was turned down.\n\nReason: {reason}")
    return 200, {}


def mark_paid(app, request, claim_id):
    request.require_treasurer()
    claim = _find(app, request, claim_id)
    if claim["member_id"] == request.member["id"]:
        raise Refused(403, "another treasurer has to mark your claim as paid")
    if claim["status"] != "approved":
        raise Refused(409, "only an approved claim can be marked as paid")
    reference = fields.text(request.body.get("reference"), "reference", 100)
    today = app.clock.today()
    paid_on = request.body.get("paid_on")
    if paid_on is None or paid_on == "":
        paid_on = today.isoformat()
    when = fields.day(paid_on, "paid_on")
    if not fields.day(claim["spent_on"], "spent_on") <= when <= today:
        raise Refused(400, "paid_on must be between the day the money was spent and today")

    app.db.execute("UPDATE claims SET status = 'paid', paid_on = ?, reference = ? WHERE id = ?",
                   (paid_on, reference, claim_id))
    _record(app, request, claim_id, "paid", paid_on=paid_on, reference=reference)
    _tell_owner(app, claim, "paid", "Your claim has been paid",
                f"was paid on {paid_on}, bank reference {reference}.")
    return 200, {}


def waiting(db):
    return db.execute("SELECT claims.*, members.name FROM claims JOIN members"
                      " ON members.id = claims.member_id WHERE status = 'submitted'"
                      " ORDER BY claims.id").fetchall()


def summary(claim):
    return (f"Claim {claim['id']}: £{fields.pounds(claim['pence'])}, {claim['name']}, "
            f"{claim['description']}")
