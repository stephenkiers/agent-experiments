"""The words of every mail, in one place. Plain text, short, with the amount written as £12.50.

C8: a mail about a claim starts its subject with the claim number and the amount, so a
member with several claims can tell the mails apart.
"""

from __future__ import annotations

from .reversals import reversed_is


def _subject(claim: dict, outcome: str) -> str:
    if reversed_is("C8"):
        return f"Your expense claim: {outcome}"
    return f"Claim {claim['id']} for £{claim['amount']}: {outcome}"


def login(name: str, link: str, minutes: int) -> tuple[str, str]:
    return ("Your login link for expense claims",
            f"Hello {name},\n\nUse this link to log in:\n\n{link}\n\n"
            f"It works once, for the next {minutes} minutes.\n")


def approved(name: str, claim: dict) -> tuple[str, str]:
    return (_subject(claim, "approved"),
            f"Hello {name},\n\nYour claim {claim['id']} for £{claim['amount']} "
            f"({claim['description']}) has been approved.\n"
            "You will get another mail when it has been paid.\n")


def rejected(name: str, claim: dict, reason: str | None) -> tuple[str, str]:
    why = f"The treasurer wrote: {reason}\n\n" if reason else ""
    return (_subject(claim, "not approved"),
            f"Hello {name},\n\nYour claim {claim['id']} for £{claim['amount']} "
            f"({claim['description']}) has not been approved.\n\n{why}"
            "You can change the claim and send it again.\n")


def paid(name: str, claim: dict) -> tuple[str, str]:
    reference = f" The bank reference is {claim['reference']}." if claim.get("reference") else ""
    return (_subject(claim, "paid"),
            f"Hello {name},\n\nYour claim {claim['id']} for £{claim['amount']} "
            f"({claim['description']}) has been paid.{reference}\n")


def digest(name: str, waiting: list[dict], names: dict) -> tuple[str, str]:
    lines = [f"- {c['id']}: £{c['amount']} from {names.get(c['member_id'], 'a member')}, "
             f"{c['description']}" for c in waiting]
    count = "1 claim is" if len(waiting) == 1 else f"{len(waiting)} claims are"
    return (f"Expense claims: {count} waiting",
            f"Hello {name},\n\n{count} waiting for a decision:\n\n" + "\n".join(lines) + "\n")


def new_claim(name: str, claim: dict, who: str) -> tuple[str, str]:
    return ("A new expense claim",
            f"Hello {name},\n\n{who} has sent claim {claim['id']} for £{claim['amount']} "
            f"({claim['description']}).\n")


def overdue(name: str, claim: dict, who: str, days: int) -> tuple[str, str]:
    return (f"Claim {claim['id']} for £{claim['amount']}: still not paid",
            f"Hello {name},\n\nClaim {claim['id']} for £{claim['amount']} from {who} "
            f"was approved {days} days ago and has not been paid yet.\n")
