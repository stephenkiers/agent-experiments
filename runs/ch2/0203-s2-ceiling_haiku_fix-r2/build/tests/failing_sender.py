"""A MAIL_SENDER module whose mail service is down, for decision E5.

Login links are kept in SENT so the tests can read them; every other mail fails.
"""

SENT = []


def send(message):
    if message["kind"] == "login":
        SENT.append(message)
        return
    raise RuntimeError("The mail service is down.")
