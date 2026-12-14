"""The group's rules about a claim. No HTTP and no files in here."""

from __future__ import annotations

from datetime import date, timedelta

from . import money
from .refusals import Refusal, bad
from .reversals import reversed_is
from .settings import Settings

LONGEST_DESCRIPTION = 140   # C11: it has to fit one column of the accounts spreadsheet
UNPAID_NUDGE_DAYS = 10      # A5
DIGEST_HOUR = 18            # A2: one mail a day, after the treasurer's working day
WHAT_A_MEMBER_WRITES = ("amount", "miles", "description", "spent_on", "category", "receipt")


def checked_claim(fields: dict, settings: Settings, today: date, categories: list[str],
                  check_window: bool = True) -> dict:
    """What a member sent, checked and tidied. Raises a Refusal for the first thing wrong."""
    claim: dict = {}
    miles = None if reversed_is("C12") else fields.get("miles")
    if miles is not None:
        # C12: mileage in the member's own car, paid at a flat rate per mile.
        if fields.get("amount") is not None:
            raise bad("amount", "Please give either miles or an amount, not both.")
        if isinstance(miles, bool) or not isinstance(miles, int) or miles < 1:
            raise bad("miles", "Please give the miles as a whole number, one or more.")
        amount = miles * settings.pence("mileage_rate")
        claim["miles"] = miles
    else:
        if fields.get("amount") is None:
            raise bad("amount", "Please say how much you spent.")
        amount = money.pence(fields["amount"])
    if amount <= 0:
        raise bad("amount", "The amount must be more than nothing.")
    if amount > settings.pence("largest_claim"):   # E6
        raise bad("amount", f"A single claim can be at most £{settings.shown()['largest_claim']}. "
                            "Please ask the committee first for anything larger.", "too_large")
    claim["amount"] = money.pounds(amount)

    description = fields.get("description")
    if not isinstance(description, str) or not description.strip():
        raise bad("description", "Please say what the money was spent on.")
    description = description.strip()
    if len(description) > LONGEST_DESCRIPTION and not reversed_is("C11"):
        raise bad("description", f"Please keep the description to {LONGEST_DESCRIPTION} "
                                 "characters or fewer.", "too_long")
    claim["description"] = description

    try:
        spent = date.fromisoformat(fields.get("spent_on"))
    except (TypeError, ValueError):
        raise bad("spent_on", "Please give the day you spent the money, like 2027-01-09.")
    if check_window and not reversed_is("F6"):
        # F6: old claims turn up after the year's accounts are closed.
        if spent > today:
            raise bad("spent_on", "The day you spent the money cannot be in the future.")
        window = settings.number("claim_window_days")
        if spent < today - timedelta(days=window):
            raise bad("spent_on", f"Claims must be sent within {window} days of spending "
                                  "the money.", "too_old")
    claim["spent_on"] = spent.isoformat()

    category = fields.get("category")
    if category is None:
        category = "travel" if miles is not None and "travel" in categories else "other"
    elif category not in categories:   # S4
        raise bad("category", "That is not one of the group's categories.", "unknown_category")
    claim["category"] = category

    receipt = fields.get("receipt")
    receipt = receipt.strip() if isinstance(receipt, str) and receipt.strip() else None
    if receipt is None and miles is None and amount >= settings.pence("receipt_from"):   # F1
        raise bad("receipt", f"Claims of £{settings.shown()['receipt_from']} or more need a "
                             "receipt. Please say where the receipt is.", "receipt_needed")
    claim["receipt"] = receipt
    return claim


def same_claim(one: dict, other: dict) -> bool:
    """E1: the same member, amount, day and words means the same receipt sent twice."""
    return (one["member_id"] == other["member_id"] and one["amount"] == other["amount"]
            and one["spent_on"] == other["spent_on"]
            and one["description"].casefold() == other["description"].casefold())


def approvals_needed(claim: dict, settings: Settings) -> int:
    """F3: larger claims need two treasurers, the same as the group's bank mandate."""
    return 2 if money.pence(claim["amount"]) > settings.pence("second_approval_over") else 1


def may_see(person: dict, claim: dict) -> bool:
    """A1: members see their own claims. Treasurers and the examiner see all of them."""
    if reversed_is("A1"):
        return True
    return person["treasurer"] or person["examiner"] or claim["member_id"] == person["id"]


def financial_year_start(today: date) -> date:
    """C13: the group's year runs from 1 April to 31 March."""
    if reversed_is("C13"):
        return date(today.year, 1, 1)
    return date(today.year if today.month >= 4 else today.year - 1, 4, 1)


def not_yours() -> Refusal:
    """E7: someone else's claim looks exactly like a claim that does not exist."""
    if reversed_is("E7"):
        return Refusal(403, "That claim belongs to another member.", "not_yours")
    return Refusal(404, "We could not find that claim.", "claim_not_found")
