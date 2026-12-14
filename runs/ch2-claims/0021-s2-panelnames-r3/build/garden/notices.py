"""The wording of every email the service sends."""

from .money import format_pounds

SIGN_OFF = "\n\nThe garden expenses service"


def login(mailer, member, link):
    mailer.queue(
        member["email"], "Your log-in link",
        f"Use this link to log in. It works once, for 30 minutes:\n\n{link}{SIGN_OFF}",
        "login",
    )


def approved(mailer, member, claim):
    mailer.queue(
        member["email"], f"Claim {claim['id']} approved",
        f"Your claim {claim['id']} for £{format_pounds(claim['amount'])} "
        f"({claim['description']}) has been approved.{SIGN_OFF}",
        "approved",
    )


def rejected(mailer, member, claim, reason):
    mailer.queue(
        member["email"], f"Claim {claim['id']} turned down",
        f"Your claim {claim['id']} for £{format_pounds(claim['amount'])} "
        f"({claim['description']}) has been turned down.\n\nReason: {reason}\n\n"
        f"You can correct it and send it again.{SIGN_OFF}",
        "rejected",
    )


def paid(mailer, member, claim, paid_on, reference):
    mailer.queue(
        member["email"], f"Claim {claim['id']} paid",
        f"Your claim {claim['id']} for £{format_pounds(claim['amount'])} "
        f"({claim['description']}) was paid on {paid_on}.\n\nBank reference: {reference}{SIGN_OFF}",
        "paid",
    )


def digest(mailer, treasurer, waiting):
    """`waiting` is a list of (claim, claimant name, set of approver ids)."""
    lines = []
    for claim, name, approvers in waiting:
        notes = []
        if claim["member_id"] == treasurer["id"]:
            notes.append("your own claim: needs another treasurer")
        if approvers:
            notes.append("has its first approval")
            if treasurer["id"] in approvers:
                notes.append("you gave it, so another treasurer must give the second")
        note = f" [{'; '.join(notes)}]" if notes else ""
        lines.append(
            f"{claim['id']}  £{format_pounds(claim['amount'])}  {name}: {claim['description']}{note}"
        )
    mailer.queue(
        treasurer["email"], f"Claims waiting for a decision: {len(waiting)}",
        "These claims are waiting for a decision:\n\n" + "\n".join(lines) + SIGN_OFF,
        "digest",
    )


def overdue(mailer, treasurer, claim, name):
    mailer.queue(
        treasurer["email"], f"Claim {claim['id']} is approved but not paid",
        f"Claim {claim['id']} from {name} for £{format_pounds(claim['amount'])} "
        f"({claim['description']}) was approved 10 or more days ago and has not been "
        f"marked as paid.{SIGN_OFF}",
        "overdue",
    )


def treasurer_change(mailer, recipient, affected, what, actor):
    mailer.queue(
        recipient["email"], "Change of treasurers",
        f"{affected['name']} ({affected['email']}) {what}.\n\n"
        f"Changed by {actor['name']}.{SIGN_OFF}",
        "treasurer_change",
    )


def settings_change(mailer, treasurer, changes, actor):
    """`changes` is a list of (setting name, old value, new value)."""
    lines = "\n".join(f"{key}: was {old}, now {new}" for key, old, new in changes)
    mailer.queue(
        treasurer["email"], "Claim settings changed",
        f"{actor['name']} changed these settings:\n\n{lines}{SIGN_OFF}",
        "settings_change",
    )
