"""The wording of every mail about claims."""
from . import mail
from .members import active_treasurers
from .money import pounds


def _to_member(state, claim, kind, outcome, detail):
    # Removed members are still mailed: the group may still owe them money.
    member = state["members"][str(claim["member_id"])]
    subject = f"Claim {claim['id']} ({pounds(claim['pence'])}) {outcome}"
    body = (f"Hello {member['name']},\n\nYour claim {claim['id']} for {pounds(claim['pence'])}, "
            f"\"{claim['description']}\", {outcome}.\n\n{detail}\n")
    mail.queue(state, member["email"], subject, body, kind)


def approved(state, claim):
    _to_member(state, claim, "approved", "was approved",
               "We will email you again when it has been paid.")


def rejected(state, claim, reason):
    _to_member(state, claim, "rejected", "was turned down",
               f"The reason given:\n\n{reason}\n\nYou can correct the claim and send it again.")


def paid(state, claim):
    _to_member(state, claim, "paid", "has been paid",
               f"Paid on {claim['paid_on']}. Bank reference: {claim['reference']}")


def _line(state, claim):
    name = state["members"][str(claim["member_id"])]["name"]
    return f"{claim['id']}  {pounds(claim['pence'])}  {name}: {claim['description']}"


def digest(state, waiting):
    body = "These claims are waiting for approval:\n\n" + "".join(
        _line(state, claim) + "\n" for claim in waiting)
    for treasurer in active_treasurers(state):
        mail.queue(state, treasurer["email"], f"Claims waiting for approval: {len(waiting)}",
                   body, "digest")


def overdue(state, claim):
    for treasurer in active_treasurers(state):
        mail.queue(state, treasurer["email"],
                   f"Claim {claim['id']} is approved but not yet paid",
                   f"This claim was approved 10 days ago and is not marked as paid:\n\n"
                   f"{_line(state, claim)}\n", "overdue")
