"""The wording of every mail the service sends."""

from . import money

LOGIN_LINK = "https://garden.example/login?token="


def login(mailer, member, token):
    mailer.queue(
        "login",
        member["email"],
        "Your link to log in",
        f"Hello {member['name']},\n\nUse this link to log in. It works once, for 30 minutes.\n\n"
        f"{LOGIN_LINK}{token}\n",
    )


def _about(claim):
    return f"claim {claim['id']} for {money.pounds(claim['amount'])}"


def _to_claimant(mailer, kind, member, claim, outcome, detail):
    mailer.queue(
        kind,
        member["email"],
        f"Your {_about(claim)} {outcome}",
        f"Hello {member['name']},\n\nYour {_about(claim)} ({claim['description']}) {outcome}.\n\n"
        f"{detail}\n",
    )


def approved(mailer, member, claim):
    _to_claimant(mailer, "approved", member, claim, "has been approved",
                 "You will hear again when it has been paid.")


def rejected(mailer, member, claim):
    _to_claimant(mailer, "rejected", member, claim, "was turned down",
                 f"The reason given:\n{claim['rejection_reason']}\n\nYou can correct it and send it again.")


def paid(mailer, member, claim):
    _to_claimant(mailer, "paid", member, claim, "has been paid",
                 f"Paid on {claim['paid_on']}. Bank reference: {claim['reference']}")


def digest(mailer, treasurer, waiting):
    lines = "\n".join(
        f"{claim['id']}  {money.pounds(claim['amount'])}  {claim['member_name']}: {claim['description']}"
        for claim in waiting
    )
    mailer.queue(
        "digest",
        treasurer["email"],
        f"Claims waiting for approval: {len(waiting)}",
        f"These claims are waiting:\n\n{lines}\n",
    )


def overdue(mailer, treasurer, claim):
    mailer.queue(
        "overdue",
        treasurer["email"],
        f"Still to pay: {_about(claim)}",
        f"Claim {claim['id']} ({claim['description']}), {money.pounds(claim['amount'])}, "
        "was approved 10 days ago or more and has not been marked paid.\n",
    )
