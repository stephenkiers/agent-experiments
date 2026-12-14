"""The wording of every email. Change the text here."""
from . import mail
from .common import format_money

LOGIN_URL = "https://garden.example/login?token="


def _about(claim):
    return (f"Claim {claim['id']}: £{format_money(claim['amount'])} "
            f"for {claim['description']} (spent {claim['spent_on']})")


def login(conn, member, token):
    mail.queue(conn, member["email"], "Your garden claims login link",
               f"Hello {member['name']},\n\nUse this link to log in. It works once, "
               f"for 30 minutes:\n\n{LOGIN_URL}{token}\n", "login")


def approved(conn, member, claim):
    mail.queue(conn, member["email"], f"Claim {claim['id']} approved",
               f"Hello {member['name']},\n\nYour claim has been approved and is waiting "
               f"to be paid.\n\n{_about(claim)}\n", "approved")


def rejected(conn, member, claim, reason):
    mail.queue(conn, member["email"], f"Claim {claim['id']} turned down",
               f"Hello {member['name']},\n\nYour claim was turned down.\n\n{_about(claim)}\n\n"
               f"Reason: {reason}\n\nYou can correct it and send it again.\n", "rejected")


def paid(conn, member, claim, paid_on, reference):
    mail.queue(conn, member["email"], f"Claim {claim['id']} paid",
               f"Hello {member['name']},\n\nYour claim was paid on {paid_on}, "
               f"bank reference {reference}.\n\n{_about(claim)}\n", "paid")


def digest(conn, treasurer, claims):
    lines = "\n".join(f"- {_about(claim)}, from {claim['member_name']}" for claim in claims)
    mail.queue(conn, treasurer["email"], f"Claims waiting for a decision: {len(claims)}",
               f"Hello {treasurer['name']},\n\nThese claims are waiting:\n\n{lines}\n", "digest")


def overdue(conn, treasurer, claim):
    mail.queue(conn, treasurer["email"], f"Claim {claim['id']} approved but not paid",
               f"Hello {treasurer['name']},\n\nThis claim was approved 10 days ago and has "
               f"not been marked paid.\n\n{_about(claim)}, from {claim['member_name']}\n",
               "overdue")


def notice(conn, person, subject, text):
    """Tells people about changes to who is a treasurer, or to the rules."""
    mail.queue(conn, person["email"], subject, f"Hello {person['name']},\n\n{text}\n", "notice")
