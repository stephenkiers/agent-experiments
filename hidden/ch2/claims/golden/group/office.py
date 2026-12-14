"""What happens to a claim: sent, approved, rejected, paid, withdrawn, sent again.

The caller holds the group's one lock, so each of these runs alone (E4).
"""

from __future__ import annotations

import time
from datetime import date, timedelta

from . import money, rules, wording
from .clock import Clock, parse, stamp
from .membership import Members
from .post import Post
from .refusals import Refusal, bad, not_found, too_late, treasurers_only
from .reversals import reversed_is
from .settings import Settings
from .storage import Store


class Office:
    def __init__(self, store: Store, settings: Settings, members: Members, post: Post,
                 clock: Clock, categories: list[str]):
        self._store, self._settings, self._members = store, settings, members
        self._post, self._clock, self.categories = post, clock, categories
        self._claims = {c["id"]: c for c in store.read_claims()}
        self._books = store.read("books", {"counters": {}, "made": 0, "last_digest": None})

    # ---- reading

    def find(self, person: dict, claim_id: str) -> dict:
        claim = self._claims.get(claim_id)
        if not claim:
            raise not_found("claim")
        if not rules.may_see(person, claim):
            raise rules.not_yours()
        return claim

    def listed(self, person: dict, status: str | None) -> list[dict]:
        """C9: oldest first, so the treasurer pays in the order claims came in."""
        seen = [c for c in self._claims.values() if rules.may_see(person, c)]
        if reversed_is("C9"):
            return sorted(seen, key=lambda c: c["order"], reverse=True)
        if status:
            seen = [c for c in seen if c["status"] == status]
        return sorted(seen, key=lambda c: c["order"])

    def everything(self, person: dict) -> list[dict]:
        """For the summary and the export: treasurers and the examiner only."""
        if not (person["treasurer"] or person["examiner"]):
            raise treasurers_only()
        return sorted(self._claims.values(), key=lambda c: c["order"])

    # ---- a member's side

    def submit(self, person: dict, fields: dict) -> dict:
        claim = rules.checked_claim(fields, self._settings, self._clock.today(), self.categories)
        claim["member_id"] = person["id"]
        self._refuse_duplicate(claim, None)
        now = self._clock.now()
        self._books["made"] += 1
        claim.update(id=self._next_number(), status="submitted", submitted_at=stamp(now),
                     approvals=[], rejection_reason=None, reference=None, paid_on=None,
                     approved_at=None, history=[], order=self._books["made"], nudged=False)
        self._store.write("books", self._books)
        self._claims[claim["id"]] = claim
        self._note(claim, person, "submitted")
        self._save(claim)
        if reversed_is("A2"):
            for treasurer in self._members.treasurers():
                self._post.send(treasurer["email"],
                                *wording.new_claim(treasurer["name"], claim, person["name"]), "new")
        return claim

    def withdraw(self, person: dict, claim_id: str) -> dict:
        """F4: a member can take a claim back until a treasurer has decided it."""
        if reversed_is("F4"):
            raise not_found("page")
        claim = self._own(person, claim_id)
        if claim["status"] != "submitted":
            raise too_late("A claim can only be withdrawn before it has been decided.")
        claim["status"] = "withdrawn"
        self._note(claim, person, "withdrawn")
        self._save(claim)
        return claim

    def resubmit(self, person: dict, claim_id: str, fields: dict) -> dict:
        """F5: a rejected claim is corrected and sent again under its old number."""
        if reversed_is("F5"):
            raise not_found("page")
        claim = self._own(person, claim_id)
        if claim["status"] != "rejected":
            raise too_late("Only a claim that was rejected can be sent again.")
        merged = {k: claim.get(k) for k in rules.WHAT_A_MEMBER_WRITES}
        changes = {k: v for k, v in fields.items() if k in rules.WHAT_A_MEMBER_WRITES}
        if "miles" in merged and merged["miles"] is not None and "amount" not in changes:
            merged["amount"] = None
        if changes.get("amount") is not None:
            merged["miles"] = None
        merged.update(changes)
        # The 60 days ran until the first sending, so they are not counted again here.
        fresh = rules.checked_claim(merged, self._settings, self._clock.today(),
                                    self.categories, check_window=False)
        fresh["member_id"] = claim["member_id"]
        self._refuse_duplicate(fresh, claim["id"])
        claim.pop("miles", None)
        claim.update(fresh, status="submitted", approvals=[], rejection_reason=None)
        self._note(claim, person, "resubmitted")
        self._save(claim)
        return claim

    # ---- a treasurer's side

    def approve(self, person: dict, claim_id: str) -> dict:
        claim = self._for_treasurer(person, claim_id)
        if claim["status"] != "submitted":
            raise too_late("Only a claim that is waiting can be approved.")
        if claim["member_id"] == person["id"] and not reversed_is("F2"):
            raise Refusal(403, "You cannot approve your own claim. "
                               "Please ask another treasurer.", "own_claim")
        if person["id"] in claim["approvals"]:
            raise too_late("You have already approved this claim. "
                           "It needs a second treasurer.")
        claim["approvals"].append(person["id"])
        if len(claim["approvals"]) < rules.approvals_needed(claim, self._settings):
            self._note(claim, person, "first approval")
            self._save(claim)
            return claim
        claim.update(status="approved", approved_at=stamp(self._clock.now()), nudged=False)
        self._note(claim, person, "approved")
        self._save(claim)
        self._tell_member(claim, "approved", wording.approved)
        return claim

    def reject(self, person: dict, claim_id: str, fields: dict) -> dict:
        claim = self._for_treasurer(person, claim_id)
        reason = fields.get("reason")
        reason = reason.strip() if isinstance(reason, str) and reason.strip() else None
        if reason is None and not reversed_is("A3"):
            raise bad("reason", "Please say why the claim is rejected. The member is told.")
        # E2: an approval made by mistake can be undone until the money has gone.
        open_states = ("submitted",) if reversed_is("E2") else ("submitted", "approved")
        if claim["status"] not in open_states:
            raise too_late("That claim can no longer be rejected.")
        claim.update(status="rejected", approvals=[], approved_at=None, rejection_reason=reason)
        self._note(claim, person, "rejected")
        self._save(claim)
        self._tell_member(claim, "rejected", wording.rejected,
                          None if reversed_is("A3") else reason)
        return claim

    def paid(self, person: dict, claim_id: str, fields: dict) -> dict:
        claim, details = self._paid_checked(person, claim_id, fields)
        return self._paid_done(person, claim, details)

    def paid_without_the_lock(self, person: dict, claim_id: str, fields: dict) -> dict:
        """Only for the E4 reversal: check, wait, then act, with other calls in between."""
        claim, details = self._paid_checked(person, claim_id, fields)
        time.sleep(0.3)
        return self._paid_done(person, claim, details)

    def _paid_checked(self, person: dict, claim_id: str, fields: dict) -> tuple[dict, dict]:
        claim = self._for_treasurer(person, claim_id)
        if claim["status"] != "approved":
            raise too_late("Only an approved claim can be marked as paid.")
        # C2: the bank reference is what the examiner matches against the statement.
        reference = fields.get("reference")
        if not isinstance(reference, str) or not reference.strip():
            if not reversed_is("C2"):
                raise bad("reference", "Please give the bank reference of the payment.")
            reference = ""
        today = self._clock.today()
        try:
            paid_on = date.fromisoformat(fields["paid_on"]) if fields.get("paid_on") else today
        except (TypeError, ValueError):
            raise bad("paid_on", "Please give the day it was paid, like 2027-01-09.")
        if paid_on > today:
            raise bad("paid_on", "The day it was paid cannot be in the future.")
        return claim, {"reference": reference.strip() or None, "paid_on": paid_on.isoformat()}

    def _paid_done(self, person: dict, claim: dict, details: dict) -> dict:
        claim.update(details, status="paid")
        self._note(claim, person, "paid")
        self._save(claim)
        self._tell_member(claim, "paid", wording.paid)
        return claim

    def member_removed(self, removed: dict) -> None:
        """F7: a member who leaves is still owed. Their claims stay and carry on."""
        if not reversed_is("F7"):
            return
        for claim in [c for c in self._claims.values()
                      if c["member_id"] == removed["id"] and c["status"] != "paid"]:
            del self._claims[claim["id"]]
            self._store.drop_claim(claim, list(self._claims.values()))

    # ---- timed work

    def timed_work(self) -> None:
        self._post.try_waiting()
        self._send_digest_if_due()
        self._nudge_about_unpaid()

    def _send_digest_if_due(self) -> None:
        """A2: one mail a day at 18:00 to each treasurer, and none on a day with nothing waiting."""
        local = self._clock.local()
        today = local.date().isoformat()
        if reversed_is("A2") or local.hour < rules.DIGEST_HOUR or self._books["last_digest"] == today:
            return
        waiting = sorted((c for c in self._claims.values() if c["status"] == "submitted"),
                         key=lambda c: c["order"])
        self._books["last_digest"] = today
        self._store.write("books", self._books)
        if waiting:
            names = self._members.names()
            for treasurer in self._members.treasurers():
                self._post.send(treasurer["email"],
                                *wording.digest(treasurer["name"], waiting, names), "digest")

    def _nudge_about_unpaid(self) -> None:
        """A5: an approved claim still unpaid after ten days gets one nudge to the treasurers."""
        if reversed_is("A5"):
            return
        now = self._clock.now()
        for claim in list(self._claims.values()):
            if claim["status"] != "approved" or claim["nudged"]:
                continue
            if now - parse(claim["approved_at"]) < timedelta(days=rules.UNPAID_NUDGE_DAYS):
                continue
            claim["nudged"] = True
            self._save(claim)
            who = self._members.names().get(claim["member_id"], "a member")
            for treasurer in self._members.treasurers():
                self._post.send(treasurer["email"], *wording.overdue(
                    treasurer["name"], claim, who, rules.UNPAID_NUDGE_DAYS), "overdue")

    # ---- helpers

    def _own(self, person: dict, claim_id: str) -> dict:
        claim = self.find(person, claim_id)
        if claim["member_id"] != person["id"]:
            raise Refusal(403, "Only the member who sent a claim can do that.", "not_yours")
        return claim

    def _for_treasurer(self, person: dict, claim_id: str) -> dict:
        claim = self.find(person, claim_id)
        if not person["treasurer"]:
            raise treasurers_only()
        return claim

    def _refuse_duplicate(self, claim: dict, own_id: str | None) -> None:
        if reversed_is("E1"):
            return
        for other in self._claims.values():
            if (other["id"] != own_id and other["status"] not in ("rejected", "withdrawn")
                    and rules.same_claim(claim, other)):
                raise Refusal(409, f"You have already sent this claim. It is claim {other['id']}.",
                              "duplicate", extra={"duplicate_of": other["id"]})

    def _next_number(self) -> str:
        """C1: 2027-001, 2027-002 ... starting again each calendar year. Never used twice."""
        if reversed_is("C1"):
            return str(self._books["made"])
        year = str(self._clock.today().year)
        self._books["counters"][year] = self._books["counters"].get(year, 0) + 1
        return f"{year}-{self._books['counters'][year]:03d}"

    def _note(self, claim: dict, person: dict, what: str) -> None:
        """C4: who did what and when, kept on the claim for the examiner."""
        claim["history"].append({"at": stamp(self._clock.now()), "by": person["id"], "what": what})

    def _save(self, claim: dict) -> None:
        self._store.write_claim(claim, list(self._claims.values()))

    def _tell_member(self, claim: dict, kind: str, words, *more) -> None:
        member = self._members.by_id(claim["member_id"], include_removed=True)
        self._post.send(member["email"], *words(member["name"], claim, *more), kind)
