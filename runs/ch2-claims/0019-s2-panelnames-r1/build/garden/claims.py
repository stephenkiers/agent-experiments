"""Claims and what can happen to them.

submitted -> approved -> paid, with these side routes:
  submitted -> withdrawn (by the member)
  submitted or approved -> rejected -> submitted again (resubmitted by the member)
"""
import json

from . import fields, members, settings
from .clock import parse, uk_date
from .errors import conflict, forbidden, invalid, not_found


# Reading

def sees_all(member):
    return bool(member["treasurer"] or member["examiner"])


def find(work, claim_id):
    return work.db.execute("SELECT * FROM claims WHERE id = ?", (claim_id,)).fetchone()


def all_ids(work):
    return [row["id"] for row in work.db.execute("SELECT id FROM claims")]


def visible(work, actor, claim_id):
    claim = find(work, claim_id)
    if claim is None or not (sees_all(actor) or claim["member_id"] == actor["id"]):
        raise not_found("There is no such claim.")
    return claim


def oldest_first(work, where="1", values=()):
    """`where` is SQL written in this program, never anything a caller sent."""
    return work.db.execute(f"SELECT * FROM claims WHERE {where} ORDER BY sent_at, seq",
                           values).fetchall()


def list_for(work, actor):
    if sees_all(actor):
        rows = oldest_first(work)
    else:
        rows = oldest_first(work, "member_id = ?", (actor["id"],))
    return [view(work, row) for row in rows]


def approvals(work, claim_id):
    return work.db.execute(
        "SELECT a.member_id, m.name, a.at FROM approvals a JOIN members m ON m.id = a.member_id "
        "WHERE a.claim_id = ? ORDER BY a.at, a.rowid", (claim_id,)).fetchall()


def view(work, claim):
    """A claim as the service shows it, and as it is written to DATA_DIR/claims/."""
    history = work.db.execute(
        "SELECT h.*, m.name FROM history h JOIN members m ON m.id = h.by_member "
        "WHERE h.claim_id = ? ORDER BY h.n", (claim["id"],))
    return {
        "id": claim["id"],
        "member_id": claim["member_id"],
        "member_name": members.find(work, claim["member_id"])["name"],
        "amount": fields.pounds(claim["amount"]),
        "miles": claim["miles"],
        "rate": None if claim["rate"] is None else fields.pounds(claim["rate"]),
        "description": claim["description"],
        "spent_on": claim["spent_on"],
        "category": claim["category"],
        "receipt": claim["receipt"],
        "sent_at": claim["sent_at"],
        "status": claim["status"],
        "rejection_reason": claim["rejection_reason"],
        "paid_on": claim["paid_on"],
        "reference": claim["reference"],
        "approvals": [dict(row) for row in approvals(work, claim["id"])],
        "history": [{"at": row["at"], "by": row["by_member"], "what": row["what"],
                     "name": row["name"], "details": json.loads(row["details"])}
                    for row in history],
    }


# Sending in

def _record(work, claim_id, actor, what, details=None):
    work.db.execute(
        "INSERT INTO history (claim_id, at, by_member, what, details) VALUES (?, ?, ?, ?, ?)",
        (claim_id, work.stamp, actor["id"], what, json.dumps(details or {})))
    work.changed_claims.add(claim_id)


def _update(work, claim_id, **values):
    """Column names come from this program only."""
    columns = ", ".join(f"{name} = ?" for name in values)
    work.db.execute(f"UPDATE claims SET {columns} WHERE id = ?", (*values.values(), claim_id))


def _sent(value):
    """Was something sent? A blank box on a screen does not count."""
    return value is not None and not (isinstance(value, str) and not value.strip())


def _category(work, value):
    wanted = fields.optional_text(value, "category")
    if wanted is None:
        return "other"
    for name in work.categories:
        if name.casefold() == wanted.strip().casefold():
            return name
    raise invalid("Choose a category from the list: " + ", ".join(work.categories) + ".",
                  "category")


def _checked(work, member_id, data, old=None, claim_id=None):
    """Check a claim being sent, or sent again (`old` is then the claim as it stands)."""
    limits = settings.current(work)
    today = uk_date(work.now)

    def given(name):
        if data.get(name) is not None:
            return data[name]
        return None if old is None else old[name]

    if _sent(data.get("miles")) and _sent(data.get("amount")):
        raise invalid("Send either miles or an amount, not both.", "miles")
    if _sent(data.get("miles")):
        miles = data["miles"]
    elif _sent(data.get("amount")) or old is None:
        miles = None
    else:
        miles = old["miles"]

    rate = None
    if miles is not None:
        if type(miles) is not int or miles <= 0:
            raise invalid("Enter the miles as a whole number, 1 or more.", "miles")
        rate = limits["mileage_rate"]
        amount = miles * rate
        amount_field = "miles"
    else:
        amount_field = "amount"
        if data.get("amount") is None and old is not None and old["miles"] is None:
            amount = old["amount"]
        else:
            amount = fields.money(data.get("amount"), "amount")
    if amount > limits["largest_claim"]:
        raise invalid(f"The most for one claim is £{fields.pounds(limits['largest_claim'])}. "
                      "Bigger sums go to the committee.", amount_field)

    description = fields.text(given("description"), "description", "Say what you bought.")

    spent = fields.day(given("spent_on"), "spent_on")
    if old is None or spent.isoformat() != old["spent_on"]:
        # For a claim sent again, the window still counts back from the first sending.
        first_sent = today if old is None else uk_date(parse(old["sent_at"]))
        if spent > today:
            raise invalid("The date you spent the money cannot be in the future.", "spent_on")
        if spent > first_sent:
            raise invalid("That is after the claim was first sent. Send a new claim for it.",
                          "spent_on")
        if (first_sent - spent).days > limits["claim_window_days"]:
            raise invalid(f"Claims must be sent within {limits['claim_window_days']} days "
                          "of spending the money.", "spent_on")

    category = _category(work, given("category"))
    receipt = fields.optional_text(given("receipt"), "receipt")
    if miles is None and receipt is None and amount >= limits["receipt_from"]:
        raise invalid(f"For £{fields.pounds(limits['receipt_from'])} or more, say where the "
                      "receipt is.", "receipt")

    description_key = " ".join(description.split()).casefold()
    twin = work.db.execute(
        "SELECT id FROM claims WHERE member_id = ? AND amount = ? AND spent_on = ? "
        "AND description_key = ? AND status NOT IN ('rejected', 'withdrawn') AND id IS NOT ? "
        "ORDER BY seq",
        (member_id, amount, spent.isoformat(), description_key, claim_id)).fetchone()
    if twin:
        raise conflict(f"This looks the same as claim {twin['id']}, which you have already sent.",
                       "description", duplicate_of=twin["id"])

    return {"amount": amount, "miles": miles, "rate": rate, "description": description,
            "description_key": description_key, "spent_on": spent.isoformat(),
            "category": category, "receipt": receipt}


def _next_number(work):
    year = uk_date(work.now).year
    work.db.execute("INSERT OR IGNORE INTO claim_numbers VALUES (?, 0)", (year,))
    work.db.execute("UPDATE claim_numbers SET last = last + 1 WHERE year = ?", (year,))
    count = work.db.execute("SELECT last FROM claim_numbers WHERE year = ?", (year,)).fetchone()[0]
    return f"{year}-{count:03d}"


def submit(work, actor, data):
    if actor["examiner"]:
        raise forbidden("The examiner cannot send in claims.")
    values = _checked(work, actor["id"], data)
    values.update(id=_next_number(work), member_id=actor["id"], sent_at=work.stamp,
                  status="submitted")
    work.db.execute(f"INSERT INTO claims ({', '.join(values)}) "
                    f"VALUES ({', '.join('?' * len(values))})", tuple(values.values()))
    _record(work, values["id"], actor, "submitted")
    return values["id"]


# The member's own actions

def _own(work, actor, claim_id):
    claim = visible(work, actor, claim_id)
    if actor["examiner"]:
        raise forbidden("The examiner can read claims but not change them.")
    if claim["member_id"] != actor["id"]:
        raise forbidden("Only the person who sent a claim can do that.")
    return claim


def withdraw(work, actor, claim_id, data):
    claim = _own(work, actor, claim_id)
    if claim["status"] != "submitted":
        raise conflict(f"Only a claim still waiting can be withdrawn; this one is {claim['status']}.")
    work.db.execute("DELETE FROM approvals WHERE claim_id = ?", (claim_id,))
    _update(work, claim_id, status="withdrawn")
    _record(work, claim_id, actor, "withdrawn")


def resubmit(work, actor, claim_id, data):
    claim = _own(work, actor, claim_id)
    if claim["status"] != "rejected":
        raise conflict(f"Only a rejected claim can be sent again; this one is {claim['status']}.")
    values = _checked(work, actor["id"], data, old=claim, claim_id=claim_id)
    shown = ("amount", "miles", "rate", "description", "spent_on", "category", "receipt")
    before = view(work, claim)
    _update(work, claim_id, status="submitted", rejection_reason=None, approved_at=None, **values)
    after = view(work, find(work, claim_id))
    changes = {name: {"old": before[name], "new": after[name]}
               for name in shown if before[name] != after[name]}
    _record(work, claim_id, actor, "resubmitted", {"changes": changes} if changes else {})


# Treasurers' actions

def _for_treasurer(work, actor, claim_id):
    claim = visible(work, actor, claim_id)
    if claim["member_id"] == actor["id"]:
        raise forbidden("This is your own claim, so another treasurer has to do that.")
    return claim


def _tell_member(work, claim, kind, news, extra=""):
    member = members.find(work, claim["member_id"])     # even if since removed
    work.send(member["email"], f"Claim {claim['id']} {news}",
              f"Your claim {claim['id']} for £{fields.pounds(claim['amount'])} {news}.\n\n"
              f"Description: {claim['description']}\n{extra}", kind)


def approve(work, actor, claim_id, data):
    claim = _for_treasurer(work, actor, claim_id)
    if claim["status"] != "submitted":
        raise conflict(f"This claim cannot be approved because it is {claim['status']}.")
    given = [row["member_id"] for row in approvals(work, claim_id)]
    if actor["id"] in given:
        raise conflict("You have already approved this claim. Another treasurer has to give "
                       "the second approval.")
    work.db.execute("INSERT INTO approvals VALUES (?, ?, ?)", (claim_id, actor["id"], work.stamp))
    # The limit as it is now, not as it was when the claim was sent.
    needed = 2 if claim["amount"] > settings.current(work)["second_approval_over"] else 1
    if len(given) + 1 < needed:
        _record(work, claim_id, actor, "first approval")
        return
    _update(work, claim_id, status="approved", approved_at=work.stamp)
    _record(work, claim_id, actor, "approved")
    _tell_member(work, claim, "approved", "has been approved")


def reject(work, actor, claim_id, data):
    claim = _for_treasurer(work, actor, claim_id)
    if claim["status"] not in ("submitted", "approved"):
        raise conflict(f"This claim cannot be rejected because it is {claim['status']}.")
    reason = fields.text(data.get("reason"), "reason", "Say why the claim is being turned down.")
    work.db.execute("DELETE FROM approvals WHERE claim_id = ?", (claim_id,))
    _update(work, claim_id, status="rejected", rejection_reason=reason, approved_at=None)
    _record(work, claim_id, actor, "rejected", {"reason": reason})
    _tell_member(work, claim, "rejected", "has been turned down",
                 f"Reason: {reason}\n\nYou can correct it and send it again.\n")


def _reference(value):
    return fields.text(value, "reference", "Enter the bank reference for the payment.").strip()


def _paid_on(work, claim, value):
    paid = fields.day(value, "paid_on")
    if paid > uk_date(work.now):
        raise invalid("The payment date cannot be in the future.", "paid_on")
    if paid.isoformat() < claim["spent_on"]:
        raise invalid("The payment date cannot be before the money was spent.", "paid_on")
    return paid.isoformat()


def mark_paid(work, actor, claim_id, data):
    claim = _for_treasurer(work, actor, claim_id)
    if claim["status"] != "approved":
        raise conflict(f"Only an approved claim can be marked paid; this one is {claim['status']}.")
    reference = _reference(data.get("reference"))
    if _sent(data.get("paid_on")):
        paid_on = _paid_on(work, claim, data["paid_on"])
    else:
        paid_on = uk_date(work.now).isoformat()
    _update(work, claim_id, status="paid", reference=reference, paid_on=paid_on)
    _record(work, claim_id, actor, "paid", {"reference": reference, "paid_on": paid_on})
    _tell_member(work, claim, "paid", "has been paid",
                 f"Bank reference: {reference}\nPaid on: {paid_on}\n")


def correct_payment(work, actor, claim_id, data):
    claim = _for_treasurer(work, actor, claim_id)
    if claim["status"] != "paid":
        raise conflict("Only a paid claim has payment details to correct.")
    wanted = {}
    if data.get("reference") is not None:
        wanted["reference"] = _reference(data["reference"])
    if data.get("paid_on") is not None:
        wanted["paid_on"] = _paid_on(work, claim, data["paid_on"])
    if not wanted:
        raise invalid("Give the correct bank reference or payment date.", "reference")
    changes = {name: {"old": claim[name], "new": value}
               for name, value in wanted.items() if claim[name] != value}
    if changes:
        _update(work, claim_id, **wanted)
        # The client fixed the list of history words, so a correction is a further
        # "paid" entry, told apart by its `changes`.
        _record(work, claim_id, actor, "paid",
                {"reference": claim["reference"], "paid_on": claim["paid_on"], **wanted,
                 "changes": changes})
