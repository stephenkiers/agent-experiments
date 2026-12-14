"""The wording of every email. Each function returns (kind, subject, body)."""

from . import money

LOGIN_LINK = "https://garden.example/login?token="


def _pounds(claim):
    return f"£{money.show(claim['amount'])}"


def login(token):
    return ("login", "Your link to log in to garden claims",
            f"Use this link to log in:\n\n{LOGIN_LINK}{token}\n\n"
            "It works once, for 30 minutes. If you did not ask for it, ignore this email.")


def approved(claim):
    return ("approved", f"Claim {claim['id']} for {_pounds(claim)} has been approved",
            f"Your claim {claim['id']} ({claim['description']}) for {_pounds(claim)} "
            "has been approved. You will hear again when it has been paid.")


def rejected(claim, reason):
    return ("rejected", f"Claim {claim['id']} for {_pounds(claim)} was turned down",
            f"Your claim {claim['id']} ({claim['description']}) for {_pounds(claim)} "
            f"was turned down. The treasurer's reason:\n\n{reason}\n\n"
            "You can correct the claim and send it again.")


def paid(claim, paid_on, reference):
    return ("paid", f"Claim {claim['id']} for {_pounds(claim)} has been paid",
            f"Your claim {claim['id']} ({claim['description']}) for {_pounds(claim)} "
            f"was paid on {paid_on}.\nBank reference: {reference}")


def digest(claims):
    lines = "\n".join(
        f"{claim['id']}  {_pounds(claim)}  {claim['description']}" for claim in claims)
    return ("digest", f"Claims waiting for approval: {len(claims)}",
            f"These claims are waiting:\n\n{lines}")


def overdue(claim):
    return ("overdue", f"Claim {claim['id']} is approved but not yet paid",
            f"Claim {claim['id']} ({claim['description']}) for {_pounds(claim)} was "
            "approved 10 days ago and has not been marked as paid.")
