"""Claims: sending them in and everything that can happen to them.

    submitted --approve (twice if large)--> approved --paid--> paid (final)
    submitted --withdraw--> withdrawn (final)
    submitted or approved --reject--> rejected --resubmit--> submitted
"""
import json
import re
from datetime import timedelta
from decimal import ROUND_HALF_UP, Decimal

from . import members, messages, settings
from .clock import format_time, uk_date
from .common import Refused, format_money, parse_date, parse_money, text_field

SELECT = ("SELECT claims.*, members.name AS member_name "
          "FROM claims JOIN members ON members.id = claims.member_id ")


def find(conn, claim_id):
    return conn.execute(SELECT + "WHERE claims.id = ?", (claim_id,)).fetchone()


def _visible_claim(request, claim_id):
    """A claim the user may see. Others' claims look as if they do not exist."""
    claim = find(request.conn, claim_id)
    if not claim or not (request.reads_everything or claim["member_id"] == request.user["id"]):
        raise Refused(404, "There is no such claim")
    return claim


def _record(request, claim_id, what, **details):
    request.conn.execute(
        "INSERT INTO history (claim_id, at, member_id, what, details) VALUES (?, ?, ?, ?, ?)",
        (claim_id, format_time(request.now), request.user["id"], what, json.dumps(details)))


def _counting_approvals(conn, claim_id):
    """Who has approved and is still a treasurer."""
    rows = conn.execute(
        "SELECT member_id FROM approvals JOIN members ON members.id = approvals.member_id "
        "WHERE claim_id = ? AND treasurer = 1 AND active = 1 ORDER BY member_id", (claim_id,))
    return [row["member_id"] for row in rows]


def as_json(conn, claim):
    history = conn.execute(
        "SELECT history.*, members.name FROM history "
        "JOIN members ON members.id = history.member_id WHERE claim_id = ? ORDER BY history.id",
        (claim["id"],))
    result = {name: claim[name] for name in (
        "id", "member_id", "member_name", "description", "spent_on", "category", "receipt",
        "miles", "status", "reason", "paid_on", "reference")}
    result["amount"] = format_money(claim["amount"])
    # While a claim is waiting, show only the approvals that still count.
    if claim["status"] == "submitted":
        result["approved_by"] = _counting_approvals(conn, claim["id"])
    elif claim["status"] in ("approved", "paid"):
        result["approved_by"] = [row["member_id"] for row in conn.execute(
            "SELECT member_id FROM approvals WHERE claim_id = ? ORDER BY member_id",
            (claim["id"],))]
    else:
        result["approved_by"] = []
    result["history"] = [{"when": row["at"], "who": row["member_id"], "name": row["name"],
                          "what": row["what"], **json.loads(row["details"])} for row in history]
    return result


def _reply(request, claim_id):
    return 200, as_json(request.conn, find(request.conn, claim_id))


# --- reading ---

def list_visible(request):
    if request.reads_everything:
        rows = request.conn.execute(SELECT + "ORDER BY claims.id")
    else:
        rows = request.conn.execute(SELECT + "WHERE member_id = ? ORDER BY claims.id",
                                    (request.user["id"],))
    return 200, {"claims": [as_json(request.conn, row) for row in rows.fetchall()]}


def show(request, claim_id):
    return 200, as_json(request.conn, _visible_claim(request, claim_id))


# --- what a claim says ---

def _mileage(body, rate):
    miles = str(body["miles"])
    if not re.fullmatch(r"[0-9]{1,5}(\.[0-9])?", miles) or Decimal(miles) == 0:
        raise Refused(400, "'miles' must be a number of miles, for example \"12.5\"")
    return miles, int((Decimal(miles) * rate).quantize(Decimal(1), ROUND_HALF_UP))


def _read_details(request, old=None):
    """Checks a new claim, or a correction of `old`, against today's rules.

    Fields left out of a correction keep their old values.
    """
    body = request.body
    rules = settings.load(request.conn)
    merged = {**(dict(old) if old else {}), **body}

    miles = old["miles"] if old else None
    if "amount" in body:
        amount, miles = parse_money(body["amount"], "amount"), None
    elif body.get("miles") is not None:
        miles, amount = _mileage(body, rules["mileage_rate"])
    elif old:
        amount = old["amount"]
    else:
        raise Refused(400, "'amount' is required")
    if amount == 0:
        raise Refused(400, "'amount' must be more than nothing")
    if amount > rules["largest_claim"]:
        raise Refused(400, f"The most for one claim is £{format_money(rules['largest_claim'])}. "
                           "Bigger sums go to the committee and are paid by invoice.")

    description = text_field(merged, "description")
    receipt = text_field(merged, "receipt", 500, required=False)
    if amount >= rules["receipt_from"] and not receipt:
        raise Refused(400, f"A claim of £{format_money(rules['receipt_from'])} or more must "
                           "say where its receipt is, in 'receipt'")

    category = body.get("category")
    if category in (None, ""):
        if old:
            category = old["category"]
        else:
            category = "travel" if miles and "travel" in request.categories else "other"
    # A corrected claim may keep a category that has since left the list.
    if category not in request.categories and not (old and category == old["category"]):
        raise Refused(400, "'category' must be one of: " + ", ".join(request.categories))

    spent_on = parse_date(merged.get("spent_on"), "spent_on")
    if spent_on > uk_date(request.now):
        raise Refused(400, "'spent_on' is in the future")
    # The time limit applies to the first submission only. A corrected date is
    # measured from that same day.
    if not old or spent_on.isoformat() != old["spent_on"]:
        sent = parse_date(old["submitted_on"], "submitted_on") if old else uk_date(request.now)
        if (sent - spent_on).days > rules["claim_window_days"]:
            raise Refused(400, "Claims must be sent within "
                               f"{rules['claim_window_days']} days of spending the money")

    return {"amount": amount, "description": description, "spent_on": spent_on.isoformat(),
            "category": category, "receipt": receipt, "miles": miles}


def _refuse_duplicate(request, details, own_id=None):
    def normal(text):
        return " ".join(text.split()).casefold()

    rows = request.conn.execute(
        "SELECT id, description FROM claims WHERE member_id = ? AND amount = ? AND spent_on = ? "
        "AND status NOT IN ('rejected', 'withdrawn') ORDER BY id",
        (request.user["id"], details["amount"], details["spent_on"]))
    for row in rows:
        if row["id"] != own_id and normal(row["description"]) == normal(details["description"]):
            raise Refused(409, f"This looks the same as claim {row['id']}",
                          duplicate_of=row["id"])


# --- what a member does ---

def submit(request):
    request.require_not_examiner()
    details = _read_details(request)
    _refuse_duplicate(request, details)
    columns = {**details, "member_id": request.user["id"], "status": "submitted",
               "submitted_on": uk_date(request.now).isoformat()}
    claim_id = request.conn.execute(
        f"INSERT INTO claims ({', '.join(columns)}) VALUES ({', '.join('?' * len(columns))})",
        list(columns.values())).lastrowid
    _record(request, claim_id, "submitted", amount=format_money(details["amount"]))
    return 201, {"id": claim_id}


def _own_claim(request, claim_id, status):
    request.require_not_examiner()
    claim = _visible_claim(request, claim_id)
    if claim["member_id"] != request.user["id"]:
        raise Refused(403, "Only the person who sent this claim can do that")
    if claim["status"] != status:
        raise Refused(409, f"This claim is {claim['status']}, not {status}")
    return claim


def withdraw(request, claim_id):
    _own_claim(request, claim_id, "submitted")
    request.conn.execute("UPDATE claims SET status = 'withdrawn' WHERE id = ?", (claim_id,))
    _record(request, claim_id, "withdrawn")
    return _reply(request, claim_id)


def resubmit(request, claim_id):
    claim = _own_claim(request, claim_id, "rejected")
    details = _read_details(request, old=claim)
    _refuse_duplicate(request, details, own_id=claim_id)
    assignments = ", ".join(f"{name} = ?" for name in details)
    request.conn.execute(
        f"UPDATE claims SET {assignments}, status = 'submitted', reason = NULL, "
        "approved_at = NULL WHERE id = ?", [*details.values(), claim_id])
    request.conn.execute("DELETE FROM approvals WHERE claim_id = ?", (claim_id,))
    _record(request, claim_id, "resubmitted", amount=format_money(details["amount"]))
    return _reply(request, claim_id)


# --- what a treasurer does ---

def _claim_for_treasurer(request, claim_id, *statuses):
    request.require_treasurer()
    claim = _visible_claim(request, claim_id)
    if claim["status"] not in statuses:
        raise Refused(409, f"This claim is {claim['status']}")
    return claim


def _refuse_own(request, claim):
    if claim["member_id"] == request.user["id"]:
        raise Refused(403, "This is your own claim; another treasurer has to do that")


def approve(request, claim_id):
    claim = _claim_for_treasurer(request, claim_id, "submitted")
    _refuse_own(request, claim)
    # The limit is read now, as each approval is given.
    needed = 2 if claim["amount"] > settings.load(request.conn)["second_approval_over"] else 1
    approvers = _counting_approvals(request.conn, claim_id)
    if request.user["id"] in approvers and needed > 1:
        raise Refused(409, "You have approved this claim; another treasurer must approve it too")
    request.conn.execute("INSERT OR IGNORE INTO approvals VALUES (?, ?)",
                         (claim_id, request.user["id"]))
    _record(request, claim_id, "approved")
    if len(_counting_approvals(request.conn, claim_id)) >= needed:
        request.conn.execute("UPDATE claims SET status = 'approved', approved_at = ? WHERE id = ?",
                             (format_time(request.now), claim_id))
        messages.approved(request.conn, members.find(request.conn, claim["member_id"]), claim)
    return _reply(request, claim_id)


def reject(request, claim_id):
    claim = _claim_for_treasurer(request, claim_id, "submitted", "approved")
    reason = text_field(request.body, "reason")
    request.conn.execute(
        "UPDATE claims SET status = 'rejected', reason = ?, approved_at = NULL WHERE id = ?",
        (reason, claim_id))
    _record(request, claim_id, "rejected", reason=reason)
    messages.rejected(request.conn, members.find(request.conn, claim["member_id"]), claim, reason)
    return _reply(request, claim_id)


def mark_paid(request, claim_id):
    claim = _claim_for_treasurer(request, claim_id, "approved")
    _refuse_own(request, claim)
    reference = text_field(request.body, "reference", 100).strip()
    today = uk_date(request.now)
    paid_on = today
    if request.body.get("paid_on") not in (None, ""):
        paid_on = parse_date(request.body["paid_on"], "paid_on")
    if paid_on > today:
        raise Refused(400, "'paid_on' is in the future")
    if paid_on.isoformat() < claim["spent_on"]:
        raise Refused(400, "'paid_on' is before the money was spent")
    paid_on = paid_on.isoformat()
    request.conn.execute(
        "UPDATE claims SET status = 'paid', paid_on = ?, reference = ? WHERE id = ?",
        (paid_on, reference, claim_id))
    _record(request, claim_id, "paid", paid_on=paid_on, reference=reference)
    messages.paid(request.conn, members.find(request.conn, claim["member_id"]), claim,
                  paid_on, reference)
    return _reply(request, claim_id)


# --- used by the timed work ---

def waiting(conn):
    return conn.execute(SELECT + "WHERE status = 'submitted' ORDER BY claims.id").fetchall()


def newly_overdue(conn, now, after=timedelta(days=10)):
    return conn.execute(
        SELECT + "WHERE status = 'approved' AND overdue_sent = 0 AND approved_at <= ? "
        "ORDER BY claims.id", (format_time(now - after),)).fetchall()
