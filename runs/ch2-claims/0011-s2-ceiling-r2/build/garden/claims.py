"""Claims and the rules for moving them from one state to the next.

    submitted -> approved -> paid
    submitted -> withdrawn
    submitted or approved -> rejected -> (resubmitted) submitted

`actor` is always the signed-in member. Who may call what at all is decided in
web.py; the rules that depend on the particular claim are here.
"""

import json
import logging
import os

from . import files, messages, money, validation
from .clock import UK, format_time
from .errors import Refusal

STATUSES = ("submitted", "approved", "rejected", "paid", "withdrawn")
_EDITABLE = ("amount", "miles", "description", "spent_on", "receipt", "category")
log = logging.getLogger("garden.claims")


def sees_all(member):
    return bool(member["treasurer"] or member["examiner"])


def public(row):
    """A claim as the service shows it."""
    return {
        "id": row["id"],
        "member_id": row["member_id"],
        "amount": money.show(row["amount"]),
        "description": row["description"],
        "spent_on": row["spent_on"],
        "status": row["status"],
        "category": row["category"],
        "receipt": row["receipt"],
        "miles": row["miles"],
        "paid_on": row["paid_on"],
        "reference": row["reference"],
        "rejection_reason": row["rejection_reason"],
        "history": json.loads(row["history"]),
    }


class Claims:
    def __init__(self, db, clock, mailer, members, settings, categories, data_dir):
        self._db = db
        self._clock = clock
        self._mailer = mailer
        self._members = members
        self._settings = settings
        self.categories = categories
        self._folder = os.path.join(data_dir, "claims")

    # Reading

    def rows(self, status=None, member_id=None):
        """Claims, oldest first."""
        return self._db.all(
            "SELECT * FROM claims WHERE (?1 IS NULL OR status = ?1) "
            "AND (?2 IS NULL OR member_id = ?2) ORDER BY submitted_at, rowid",
            status, member_id)

    def listing(self, actor, status=None):
        if status is not None and status not in STATUSES:
            raise Refusal("There is no such status.", "status")
        own = None if sees_all(actor) else actor["id"]
        return [public(row) for row in self.rows(status, own)]

    def visible(self, actor, claim_id):
        """The claim, if the actor may know it exists.

        Someone else's claim and a missing one must look exactly the same.
        """
        row = self._db.one("SELECT * FROM claims WHERE id = ?", claim_id)
        if row is None or not (sees_all(actor) or row["member_id"] == actor["id"]):
            raise Refusal("There is no claim with that number.", status=404)
        return row

    def show(self, actor, claim_id):
        return public(self.visible(actor, claim_id))

    # Checking what a member sends

    def _category(self, value, miles):
        if value is None or value == "":
            return "travel" if miles is not None else "other"
        if value not in self.categories:
            raise Refusal("Please pick a category from the list.", "category")
        return value

    def _amount(self, data):
        """(pence, miles) from whichever of the two was sent."""
        amount, miles = data.get("amount"), data.get("miles")
        if miles is not None:
            if amount is not None:
                raise Refusal("Give either miles or an amount, not both.", "miles")
            if type(miles) is not int or miles <= 0:
                raise Refusal("Please give the distance in whole miles.", "miles")
            return miles * self._settings.pence("mileage_rate"), miles
        pence = money.parse(amount)
        if pence is None or pence <= 0:
            raise Refusal('Please give an amount more than zero, such as "12.50".', "amount")
        return pence, None

    def _check_size(self, pence, miles):
        largest = self._settings.pence("largest_claim")
        if pence > largest:
            raise Refusal(f"The most that can be claimed is £{money.show(largest)}. "
                          "Anything bigger goes to the committee first.",
                          "miles" if miles is not None else "amount")

    def _check_receipt(self, pence, miles, receipt):
        threshold = self._settings.pence("receipt_from")
        if miles is None and receipt is None and pence >= threshold:
            raise Refusal(f"Claims of £{money.show(threshold)} or more need to say "
                          "where the receipt is.", "receipt")

    @staticmethod
    def _description(value):
        return validation.text(value, "description", "Please say what you bought.", 140)

    @staticmethod
    def _receipt(value):
        if value is None or (isinstance(value, str) and not value.strip()):
            return None
        return validation.text(value, "receipt", "Please say where the receipt is.", 200)

    def _spent_on(self, value):
        spent = validation.day(value, "spent_on")
        if spent > self._clock.today():
            raise Refusal("The date spent cannot be in the future.", "spent_on")
        return spent

    def _check_not_duplicate(self, member_id, pence, spent_on, description):
        wanted = description.strip().casefold()
        for row in self.rows(member_id=member_id):
            if (row["status"] not in ("rejected", "withdrawn")
                    and row["amount"] == pence and row["spent_on"] == spent_on
                    and row["description"].strip().casefold() == wanted):
                raise Refusal(f"You have already sent this claim: it is number {row['id']}.",
                              status=409, duplicate_of=row["id"])

    # Changes

    def _next_number(self):
        year = self._clock.today().year
        count = int(self._db.get_meta(f"claim_count:{year}") or 0) + 1
        self._db.set_meta(f"claim_count:{year}", count)
        return f"{year}-{count:03d}"

    def submit(self, actor, data):
        with self._db.locked():
            with self._db.transaction():
                pence, miles = self._amount(data)
                self._check_size(pence, miles)
                description = self._description(data.get("description"))
                spent = self._spent_on(data.get("spent_on"))
                window = self._settings.window_days()
                if (self._clock.today() - spent).days > window:
                    raise Refusal(f"Claims must be sent within {window} days of "
                                  "spending the money.", "spent_on")
                receipt = self._receipt(data.get("receipt"))
                self._check_receipt(pence, miles, receipt)
                category = self._category(data.get("category"), miles)
                self._check_not_duplicate(actor["id"], pence, spent.isoformat(), description)
                claim_id = self._next_number()
                self._db.execute(
                    "INSERT INTO claims (id, member_id, amount, description, spent_on, "
                    "category, receipt, miles, status, submitted_at) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'submitted', ?)",
                    claim_id, actor["id"], pence, description, spent.isoformat(),
                    category, receipt, miles, format_time(self._clock.now()))
                self._record(claim_id, actor, "submitted")
            self.save_file(claim_id)
        return claim_id

    def resubmit(self, actor, claim_id, data):
        """Correct a rejected claim. What is not sent stays as it was."""
        def change(row):
            if row["status"] != "rejected":
                raise Refusal("Only a claim that was turned down can be sent again.",
                              status=409)
            sent = {name: data[name] for name in _EDITABLE if data.get(name) is not None}
            pence, miles = row["amount"], row["miles"]
            if "amount" in sent or "miles" in sent:
                pence, miles = self._amount(sent)
            self._check_size(pence, miles)
            description, spent_on = row["description"], row["spent_on"]
            receipt, category = row["receipt"], row["category"]
            if "description" in sent:
                description = self._description(sent["description"])
            if "spent_on" in sent:
                # The claim window was met the first time and is not counted again.
                spent_on = self._spent_on(sent["spent_on"]).isoformat()
            if "receipt" in sent:
                receipt = self._receipt(sent["receipt"])
            if "category" in sent:
                category = self._category(sent["category"], miles)
            self._check_receipt(pence, miles, receipt)
            self._update(claim_id, amount=pence, miles=miles, description=description,
                         spent_on=spent_on, receipt=receipt, category=category,
                         status="submitted", approvers="[]", approved_at=None,
                         rejection_reason=None)
            return "resubmitted"

        self._change(actor, claim_id, change, owner_only=True)

    def withdraw(self, actor, claim_id):
        def change(row):
            if row["status"] != "submitted":
                raise Refusal("Only a claim that is still waiting can be withdrawn.",
                              status=409)
            self._update(claim_id, status="withdrawn")
            return "withdrawn"

        self._change(actor, claim_id, change, owner_only=True)

    def approve(self, actor, claim_id):
        def change(row):
            if row["status"] != "submitted":
                raise Refusal("This claim is not waiting for approval.", status=409)
            if row["member_id"] == actor["id"]:
                raise Refusal("You cannot approve your own claim. "
                              "Another treasurer has to.", status=403)
            earlier = json.loads(row["approvers"])
            approvers = sorted(set(earlier) | {actor["id"]})
            # Judged against the limit as it is now.
            needed = 2 if row["amount"] > self._settings.pence("second_approval_over") else 1
            if len(approvers) < needed:
                if actor["id"] in earlier:
                    raise Refusal("You have already approved this claim. "
                                  "It needs a second treasurer.", status=409)
                self._update(claim_id, approvers=json.dumps(approvers))
                return "first approval"
            self._update(claim_id, status="approved", approvers=json.dumps(approvers),
                         approved_at=format_time(self._clock.now()))
            self._tell_owner(row, messages.approved(row))
            return "approved"

        self._change(actor, claim_id, change)

    def reject(self, actor, claim_id, data):
        def change(row):
            if row["status"] not in ("submitted", "approved"):
                raise Refusal("Only a waiting or approved claim can be turned down.",
                              status=409)
            reason = validation.text(data.get("reason"), "reason",
                                     "Please give a reason.", 1000)
            self._update(claim_id, status="rejected", approvers="[]", approved_at=None,
                         rejection_reason=reason)
            self._tell_owner(row, messages.rejected(row, reason))
            return "rejected"

        self._change(actor, claim_id, change)

    def mark_paid(self, actor, claim_id, data):
        def change(row):
            if row["status"] != "approved":
                raise Refusal("Only an approved claim that is not yet paid can be "
                              "marked as paid.", status=409)
            reference = validation.text(data.get("reference"), "reference",
                                        "Please give the bank reference.", 100).strip()
            today = self._clock.now().astimezone(UK).date()
            paid_on = today
            if data.get("paid_on") not in (None, ""):
                paid_on = validation.day(data["paid_on"], "paid_on")
                if paid_on > today:
                    raise Refusal("The date paid cannot be in the future.", "paid_on")
            self._update(claim_id, status="paid", reference=reference,
                         paid_on=paid_on.isoformat())
            self._tell_owner(row, messages.paid(row, paid_on.isoformat(), reference))
            return "paid"

        self._change(actor, claim_id, change)

    def _change(self, actor, claim_id, change, owner_only=False):
        """Run one change to one claim as a single step.

        `change` gets the claim as it stands, alters it, and returns the word
        for its history. Raising a Refusal leaves everything untouched.
        """
        with self._db.locked():
            with self._db.transaction():
                row = self.visible(actor, claim_id)
                if owner_only and row["member_id"] != actor["id"]:
                    raise Refusal("Only the member who sent a claim can do that.", status=403)
                self._record(claim_id, actor, change(row))
            self.save_file(claim_id)

    def _update(self, claim_id, **columns):
        assignments = ", ".join(f"{name} = ?" for name in columns)
        self._db.execute(f"UPDATE claims SET {assignments} WHERE id = ?",
                         *columns.values(), claim_id)

    def _record(self, claim_id, actor, what):
        row = self._db.one("SELECT history FROM claims WHERE id = ?", claim_id)
        history = json.loads(row["history"])
        history.append({"at": format_time(self._clock.now()), "by": actor["id"], "what": what})
        self._update(claim_id, history=json.dumps(history))

    def _tell_owner(self, row, message):
        self._mailer.queue(self._members.get(row["member_id"])["email"], *message)

    # The readable copy of each claim

    def save_file(self, claim_id):
        """The database is the record; a failure here must not undo an action.
        Every file is rewritten at the next start."""
        row = self._db.one("SELECT * FROM claims WHERE id = ?", claim_id)
        try:
            files.write_json(os.path.join(self._folder, f"{claim_id}.json"), public(row))
        except OSError:
            log.exception("Could not write the file for claim %s", claim_id)

    def save_all_files(self):
        for row in self.rows():
            self.save_file(row["id"])
