"""The life of a claim.

    submitted -> approved -> paid
    submitted -> withdrawn
    submitted or approved -> rejected -> (resubmit) submitted

A claim over `second_approval_over` stays `submitted` after its first approval.
"""

from . import categories, claim_store, members, messages, money, settings, validate
from .clock import format_time
from .errors import Refusal

STATUSES = ("submitted", "approved", "rejected", "paid", "withdrawn")
# What a claimant may change when sending a rejected claim again.
EDITABLE = ("amount", "description", "spent_on", "receipt", "category", "miles")


# --- reading ---------------------------------------------------------------

def _sees_everything(user):
    return user["treasurer"] or user["examiner"]


def _visible_claim(app, request):
    """The claim in the path. Someone else's looks exactly like a missing one."""
    claim = claim_store.get(app.db, request.params["id"])
    user = request.user
    if not claim or not (_sees_everything(user) or claim["member_id"] == user["id"]):
        raise Refusal("There is no claim with that number.", status=404)
    return claim


def _own_claim(app, request):
    claim = _visible_claim(app, request)
    if claim["member_id"] != request.user["id"]:
        raise Refusal("Only the person who sent this claim can do that.", status=403)
    return claim


def show(app, request):
    return 200, claim_store.view(app.db, _visible_claim(app, request))


def listing(app, request):
    status = request.query.get("status")
    if status is not None and status not in STATUSES:
        raise Refusal("That is not a claim status.", "status")
    only = None if _sees_everything(request.user) else request.user["id"]
    found = claim_store.select(app.db, member_id=only, status=status)
    return 200, {"claims": [claim_store.view(app.db, claim) for claim in found]}


# --- sending in ------------------------------------------------------------

def _checked_fields(app, data, current=None):
    """Validate what was sent and return the column values for the claim.

    `current` is the claim being sent again; anything not sent stays as it was.
    """
    limits = settings.load(app.db)
    sent = {name: data[name] for name in EDITABLE if data.get(name) is not None}

    amount, miles = sent.get("amount"), sent.get("miles")
    if amount is not None and miles is not None:
        raise Refusal("Please give either miles or an amount, not both.", "miles")
    if miles is not None:
        if type(miles) is not int or not 1 <= miles <= 1_000_000:
            raise Refusal("Please give the miles as a whole number.", "miles")
        pence = miles * limits["mileage_rate"]
    elif amount is not None or not current:
        pence = money.parse(amount)
        if pence is None:
            raise Refusal('Please give the amount in pounds and pence, like "12.50".', "amount")
    else:
        pence, miles = current["amount"], current["miles"]
    if pence <= 0:
        raise Refusal("The amount must be more than nothing.", "amount")
    if pence > limits["largest_claim"]:
        raise Refusal(
            f"The largest claim is {money.pounds(limits['largest_claim'])}. "
            "Anything bigger goes to the committee.",
            "miles" if miles is not None else "amount",
        )

    values = {**(dict(current) if current else {}), **sent}
    description = validate.text(values.get("description"), "description", "a description", 140)
    spent_on = validate.day(values.get("spent_on"), "spent_on", "the date you spent the money")
    today = app.clock.today()
    if spent_on > today:
        raise Refusal("The date you spent the money cannot be in the future.", "spent_on")
    # The time limit applies to a claim's first sending only.
    if not current and (today - spent_on).days > limits[settings.DAYS]:
        raise Refusal(
            f"Claims must be sent within {limits[settings.DAYS]} days of spending the money.",
            "spent_on",
        )

    receipt = values.get("receipt")
    if receipt is not None and not (isinstance(receipt, str) and not receipt.strip()):
        receipt = validate.text(receipt, "receipt", "where the receipt is", 200)
    else:
        receipt = None
    if miles is None and not receipt and pence >= limits["receipt_from"]:
        raise Refusal(
            f"For {money.pounds(limits['receipt_from'])} or more, please say where the receipt is.",
            "receipt",
        )

    if current and "category" not in sent:
        category = current["category"]  # even if since dropped from the list
    else:
        category = categories.choose(app.categories, sent.get("category"), miles is not None)

    return {
        "amount": pence,
        "miles": miles,
        "description": description,
        "spent_on": spent_on.isoformat(),
        "receipt": receipt,
        "category": category,
    }


def _refuse_duplicate(app, member_id, fields, own_id=None):
    """Stop the same purchase being claimed, and so paid, twice."""
    def normal(description):
        return description.strip().casefold()

    candidates = app.db.all(
        "SELECT id, description FROM claims WHERE member_id = ? AND amount = ? AND spent_on = ? "
        "AND status NOT IN ('rejected', 'withdrawn') ORDER BY seq",
        member_id, fields["amount"], fields["spent_on"],
    )
    for other in candidates:
        if other["id"] != own_id and normal(other["description"]) == normal(fields["description"]):
            raise Refusal(
                f"You have already sent this claim: it is number {other['id']}.",
                status=409, duplicate_of=other["id"],
            )


def _next_number(app):
    year = app.clock.today().year
    row = app.db.one("SELECT last FROM claim_numbers WHERE year = ?", year)
    count = row["last"] + 1 if row else 1
    app.db.run("INSERT OR REPLACE INTO claim_numbers VALUES (?, ?)", year, count)
    return f"{year}-{count:03d}"


def _save(app, claim_id, actor, what, **changes):
    """Apply a change, add it to the history, and refresh the claim's file."""
    if changes:
        assignments = ", ".join(f"{column} = ?" for column in changes)
        app.db.run(f"UPDATE claims SET {assignments} WHERE id = ?", *changes.values(), claim_id)
    app.db.run(
        "INSERT INTO history (claim_id, at, by, what) VALUES (?, ?, ?, ?)",
        claim_id, format_time(app.clock.now()), actor["id"], what,
    )
    claim = claim_store.get(app.db, claim_id)
    shown = claim_store.view(app.db, claim)
    app.db.after_commit(lambda: app.claim_files.write(shown))
    return claim


def submit(app, request):
    fields = _checked_fields(app, request.data)
    _refuse_duplicate(app, request.user["id"], fields)
    claim_id = _next_number(app)
    row = {
        "id": claim_id,
        "member_id": request.user["id"],
        "created_at": format_time(app.clock.now()),
        "status": "submitted",
        **fields,
    }
    app.db.run(
        f"INSERT INTO claims ({', '.join(row)}) VALUES ({', '.join('?' * len(row))})",
        *row.values(),
    )
    _save(app, claim_id, request.user, "submitted")
    return 201, {"id": claim_id}


def resubmit(app, request):
    claim = _own_claim(app, request)
    _require_status(claim, "Only a claim that was turned down can be sent again.", "rejected")
    fields = _checked_fields(app, request.data, current=claim)
    _refuse_duplicate(app, claim["member_id"], fields, own_id=claim["id"])
    _save(app, claim["id"], request.user, "resubmitted",
          status="submitted", rejection_reason=None, **fields)
    return 200, {}


# --- decisions -------------------------------------------------------------

def _require_status(claim, message, *allowed):
    if claim["status"] not in allowed:
        raise Refusal(f"{message} This one is {claim['status']}.", status=409)


def _claimant(app, claim):
    return members.get(app.db, claim["member_id"])


def withdraw(app, request):
    claim = _own_claim(app, request)
    _require_status(claim, "Only a claim still waiting can be withdrawn.", "submitted")
    _save(app, claim["id"], request.user, "withdrawn", status="withdrawn", first_approver=None)
    return 200, {}


def approve(app, request):
    claim = _visible_claim(app, request)
    _require_status(claim, "Only a claim still waiting can be approved.", "submitted")
    treasurer = request.user
    if claim["member_id"] == treasurer["id"]:
        raise Refusal("You cannot approve your own claim. Another treasurer has to.", status=403)

    # Judged against the limit as it is now, not as it was when sent in.
    if claim["amount"] > settings.load(app.db)["second_approval_over"]:
        if claim["first_approver"] is None:
            _save(app, claim["id"], treasurer, "first approval", first_approver=treasurer["id"])
            return 200, {}
        if claim["first_approver"] == treasurer["id"]:
            raise Refusal(
                "You have already approved this. A second treasurer has to approve it too.",
                status=409,
            )
    claim = _save(app, claim["id"], treasurer, "approved",
                  status="approved", approved_at=format_time(app.clock.now()))
    messages.approved(app.mailer, _claimant(app, claim), claim)
    return 200, {}


def reject(app, request):
    claim = _visible_claim(app, request)
    _require_status(claim, "Only a claim not yet paid can be turned down.", "submitted", "approved")
    reason = validate.text(request.data.get("reason"), "reason", "a reason", 1000)
    claim = _save(app, claim["id"], request.user, "rejected", status="rejected",
                  rejection_reason=reason, first_approver=None, approved_at=None)
    messages.rejected(app.mailer, _claimant(app, claim), claim)
    return 200, {}


def mark_paid(app, request):
    claim = _visible_claim(app, request)
    _require_status(claim, "Only an approved claim can be marked paid.", "approved")
    reference = validate.text(request.data.get("reference"), "reference", "the bank reference", 100)
    today = app.clock.today()
    paid_on = today
    if request.data.get("paid_on") is not None:
        paid_on = validate.day(request.data["paid_on"], "paid_on", "the date it was paid")
        if paid_on > today:
            raise Refusal("The date it was paid cannot be in the future.", "paid_on")
    claim = _save(app, claim["id"], request.user, "paid", status="paid",
                  reference=reference.strip(), paid_on=paid_on.isoformat())
    messages.paid(app.mailer, _claimant(app, claim), claim)
    return 200, {}
