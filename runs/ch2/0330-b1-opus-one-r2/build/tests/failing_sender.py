"""A MAIL_SENDER that is always down, for the tests."""


def send(message):
    raise ConnectionError("mail service unreachable")
