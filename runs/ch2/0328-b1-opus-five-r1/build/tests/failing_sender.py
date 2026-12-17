"""A MAIL_SENDER module that always fails, for tests."""


def send(message):
    raise ConnectionError("mail service unreachable")
