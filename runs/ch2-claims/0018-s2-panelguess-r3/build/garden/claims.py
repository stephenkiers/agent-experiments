"""Claims and what can happen to them.

    submitted -> approved -> paid
    submitted -> withdrawn
    submitted or approved -> rejected -> (resubmit) -> submitted
"""
import csv
import io
import json
from datetime import datetime, timezone

from . import mail, rules, settings
from .clock import stamp, uk_date
from .errors import Refused

MAX_MILES = 1_000_000


def _sees_all(actor):
    return actor["treasurer"] or actor["examiner"]


def _find(db, actor, claim_id):
    claim = db.execute("SELECT * FROM claims WHERE id = ?", (claim_id,)).fetchone()
    # Other people's claims do not exist, as far as an ordinary member can tell.
    if not claim or not (_sees_all(actor) or claim["member_id"] == actor["id"]):
        raise Refused(404, "no such claim")
    return claim


def _owner(db, claim):
    return db.execute("SELECT * FROM members WHERE id = ?", (claim["member_id"],)).fetchone()


def _record(db, claim_id, now, actor, what, **details):
    db.execute("INSERT INTO history (claim_id, at, member_id, what, details) "
               "VALUES (?, ?, ?, ?, ?)",
               (claim_id, now.timestamp(), actor["id"], what, json.dumps(details)))


# --- reading ---------------------------------------------------------------

def _view(db, claim):
    history = []
    for row in db.execute(
            "SELECT h.*, m.name FROM history h JOIN members m ON m.id = h.member_id "
            "WHERE claim_id = ? ORDER BY h.id", (claim["id"],)):
        history.append({
            "when": stamp(datetime.fromtimestamp(row["at"], timezone.utc)),
            "who": row["name"], "who_id": row["member_id"], "what": row["what"],
            **json.loads(row["details"])})
    approvals = db.execute("SELECT COUNT(*) FROM approvals WHERE claim_id = ?",
                           (claim["id"],)).fetchone()[0]
    return {
        "id": claim["id"],
        "member_id": claim["member_id"],
        "member_name": _owner(db, claim)["name"],
        "amount": rules.pounds(claim["amount"]),
        "miles": claim["miles"],
        "description": claim["description"],
        "spent_on": claim["spent_on"],
        "category": claim["category"],
        "receipt": claim["receipt"],
        "status": claim["status"],
        "approvals": approvals,
        "rejection_reason": claim["rejection_reason"],
        "paid_on": claim["paid_on"],
        "reference": claim["reference"],
        "history": history,
    }


def get(db, actor, claim_id):
    return _view(db, _find(db, actor, claim_id))


def listing(db, actor):
    if _sees_all(actor):
        rows = db.execute("SELECT * FROM claims ORDER BY id").fetchall()
    else:
        rows = db.execute("SELECT * FROM claims WHERE member_id = ? ORDER BY id",
                          (actor["id"],)).fetchall()
    return [_view(db, row) for row in rows]


def _cell(value):
    """Stop a spreadsheet reading typed text as a formula."""
    value = "" if value is None else str(value)
    return "'" + value if value.startswith(("=", "+", "-", "@", "\t", "\r")) else value


def export_csv(db, actor):
    if not _sees_all(actor):
        raise Refused(403, "only treasurers and the examiner can export claims")
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["number", "member", "category", "spent_on", "amount", "status",
                     "paid_on", "reference"])
    for row in db.execute("SELECT c.*, m.name FROM claims c "
                          "JOIN members m ON m.id = c.member_id ORDER BY c.id"):
        writer.writerow([row["id"], _cell(row["name"]), _cell(row["category"]), row["spent_on"],
                         rules.pounds(row["amount"]), row["status"], row["paid_on"] or "",
                         _cell(row["reference"])])
    return out.getvalue()


# --- sending in ------------------------------------------------------------

def _sent_fields(body):
    """The claim fields actually given; null counts as left out."""
    names = ("amount", "miles", "description", "spent_on", "category", "receipt")
    return {name: body[name] for name in names if body.get(name) is not None}


def _checked(db, app, actor, fields, existing=None):
    """Check a new claim, or a rejected one being sent again, against today's rules.

    For a resubmission, anything not in `fields` stays as it was.
    """
    limits = settings.current(db)
    today = uk_date(app.clock.now())
    old = dict(existing) if existing else {}

    if "miles" in fields and "amount" in fields:
        raise Refused(400, "send either miles or an amount, not both")
    if "miles" in fields:
        miles = fields["miles"]
        if type(miles) is not int or not 0 < miles <= MAX_MILES:
            raise Refused(400, "miles must be a whole number above zero")
        amount = miles * limits["mileage_rate"]
    elif "amount" in fields:
        miles, amount = None, rules.pence(fields["amount"], "amount")
    elif existing:
        miles, amount = old["miles"], old["amount"]
    else:
        raise Refused(400, "amount or miles is required")
    if amount <= 0:
        raise Refused(400, "the amount must be more than zero")
    if amount > limits["largest_claim"]:
        raise Refused(400, f"the most for one claim is £{rules.pounds(limits['largest_claim'])}; "
                           "bigger sums go to the committee")

    description = rules.text(fields.get("description", old.get("description")),
                             "description", 140)

    spent_on = fields.get("spent_on", old.get("spent_on"))
    spent = rules.a_date(spent_on, "spent_on")
    if spent_on != old.get("spent_on"):
        # The window is counted from the day the claim was first sent.
        first_sent = today
        if existing:
            first_sent = uk_date(datetime.fromtimestamp(old["first_sent_at"], timezone.utc))
        if spent > first_sent:
            raise Refused(400, "spent_on cannot be after the day the claim is first sent")
        if (first_sent - spent).days > limits["claim_window_days"]:
            raise Refused(400, "claims must be sent within "
                               f"{limits['claim_window_days']} days of spending the money")

    category = settings.category(app.categories, fields.get("category", old.get("category")))

    receipt = fields.get("receipt", old.get("receipt"))
    if receipt is not None and not isinstance(receipt, str):
        raise Refused(400, "receipt must be text saying where the receipt is")
    receipt = receipt if receipt and receipt.strip() else None
    if receipt:
        rules.text(receipt, "receipt", 200)
    elif miles is None and amount >= limits["receipt_from"]:
        raise Refused(400, f"a claim of £{rules.pounds(limits['receipt_from'])} or more "
                           "must say where its receipt is")

    for other in db.execute(
            "SELECT id, description FROM claims WHERE member_id = ? AND amount = ? "
            "AND spent_on = ? AND status NOT IN ('rejected', 'withdrawn') AND id != ? "
            "ORDER BY id", (actor["id"], amount, spent_on, old.get("id", 0))):
        if rules.same_description(other["description"], description):
            raise Refused(409, "this looks like a claim you have already sent",
                          duplicate_of=other["id"])

    return {"amount": amount, "miles": miles, "description": description,
            "spent_on": spent_on, "category": category, "receipt": receipt}


def submit(db, app, actor, body):
    if actor["examiner"]:
        raise Refused(403, "the examiner cannot send in claims")
    claim = _checked(db, app, actor, _sent_fields(body))
    now = app.clock.now()
    claim.update(member_id=actor["id"], status="submitted", first_sent_at=now.timestamp())
    claim_id = db.execute(
        f"INSERT INTO claims ({', '.join(claim)}) VALUES ({', '.join('?' * len(claim))})",
        tuple(claim.values())).lastrowid
    _record(db, claim_id, now, actor, "submitted")
    return claim_id


# --- actions on a claim ----------------------------------------------------

def _require_own(actor, claim):
    if actor["examiner"] or claim["member_id"] != actor["id"]:
        raise Refused(403, "only the person who made the claim can do that")


def _require_other_treasurer(actor, claim, verb):
    if not actor["treasurer"]:
        raise Refused(403, "only a treasurer can do that")
    if claim["member_id"] == actor["id"]:
        advice = "; you can withdraw it while it is waiting" if verb == "reject" else ""
        raise Refused(403, f"another treasurer has to {verb} your own claim{advice}")


def _require_status(claim, *allowed):
    if claim["status"] not in allowed:
        raise Refused(409, f"that cannot be done to a claim that is {claim['status']}")


def withdraw(db, app, actor, claim_id, body):
    claim = _find(db, actor, claim_id)
    _require_own(actor, claim)
    _require_status(claim, "submitted")
    db.execute("UPDATE claims SET status = 'withdrawn' WHERE id = ?", (claim_id,))
    _record(db, claim_id, app.clock.now(), actor, "withdrawn")


def resubmit(db, app, actor, claim_id, body):
    claim = _find(db, actor, claim_id)
    _require_own(actor, claim)
    _require_status(claim, "rejected")
    new = _checked(db, app, actor, _sent_fields(body), existing=claim)

    changes = {}
    for name, value in new.items():
        if value != claim[name]:
            before, after = claim[name], value
            if name == "amount":
                before, after = rules.pounds(before), rules.pounds(after)
            changes[name] = [before, after]

    assignments = ", ".join(f"{name} = ?" for name in new)
    db.execute(f"UPDATE claims SET {assignments}, status = 'submitted', approved_at = NULL, "
               "rejection_reason = NULL WHERE id = ?", (*new.values(), claim_id))
    db.execute("DELETE FROM approvals WHERE claim_id = ?", (claim_id,))
    _record(db, claim_id, app.clock.now(), actor, "resubmitted", changes=changes)


def approve(db, app, actor, claim_id, body):
    claim = _find(db, actor, claim_id)
    _require_other_treasurer(actor, claim, "approve")
    _require_status(claim, "submitted")
    if db.execute("SELECT 1 FROM approvals WHERE claim_id = ? AND treasurer_id = ?",
                  (claim_id, actor["id"])).fetchone():
        raise Refused(409, "you have already approved this claim; another treasurer is needed")
    db.execute("INSERT INTO approvals (claim_id, treasurer_id) VALUES (?, ?)",
               (claim_id, actor["id"]))
    now = app.clock.now()
    _record(db, claim_id, now, actor, "approved")

    # The limit is read as it is at the time of each approval.
    needed = 2 if claim["amount"] > settings.current(db)["second_approval_over"] else 1
    given = db.execute("SELECT COUNT(*) FROM approvals WHERE claim_id = ?",
                       (claim_id,)).fetchone()[0]
    if given >= needed:
        db.execute("UPDATE claims SET status = 'approved', approved_at = ? WHERE id = ?",
                   (now.timestamp(), claim_id))
        mail.queue(db, _owner(db, claim)["email"], f"Claim {claim_id} approved",
                   f"Your claim {claim_id} for £{rules.pounds(claim['amount'])} "
                   f"({claim['description']}) has been approved.", "approved")


def reject(db, app, actor, claim_id, body):
    claim = _find(db, actor, claim_id)
    _require_other_treasurer(actor, claim, "reject")
    _require_status(claim, "submitted", "approved")
    reason = rules.text(body.get("reason"), "reason", 500)
    db.execute("UPDATE claims SET status = 'rejected', rejection_reason = ?, approved_at = NULL "
               "WHERE id = ?", (reason, claim_id))
    _record(db, claim_id, app.clock.now(), actor, "rejected", reason=reason)
    mail.queue(db, _owner(db, claim)["email"], f"Claim {claim_id} turned down",
               f"Your claim {claim_id} for £{rules.pounds(claim['amount'])} "
               f"({claim['description']}) has been turned down.\n\nReason: {reason}", "rejected")


def mark_paid(db, app, actor, claim_id, body):
    claim = _find(db, actor, claim_id)
    _require_other_treasurer(actor, claim, "mark as paid")
    _require_status(claim, "approved")
    reference = rules.text(body.get("reference"), "reference", 100, one_line=True).strip()
    now = app.clock.now()
    today = uk_date(now)
    paid_on = body.get("paid_on")
    if paid_on is None:
        paid_on = today.isoformat()
    paid = rules.a_date(paid_on, "paid_on")
    if paid > today:
        raise Refused(400, "paid_on cannot be in the future")
    if paid < rules.a_date(claim["spent_on"], "spent_on"):
        raise Refused(400, "paid_on cannot be before the money was spent")
    db.execute("UPDATE claims SET status = 'paid', paid_on = ?, reference = ? WHERE id = ?",
               (paid_on, reference, claim_id))
    _record(db, claim_id, now, actor, "paid", paid_on=paid_on, reference=reference)
    mail.queue(db, _owner(db, claim)["email"], f"Claim {claim_id} paid",
               f"Your claim {claim_id} for £{rules.pounds(claim['amount'])} "
               f"({claim['description']}) was paid on {paid_on}.\n\n"
               f"Bank reference: {reference}", "paid")


ACTIONS = {"approve": approve, "reject": reject, "paid": mark_paid,
           "withdraw": withdraw, "resubmit": resubmit}
