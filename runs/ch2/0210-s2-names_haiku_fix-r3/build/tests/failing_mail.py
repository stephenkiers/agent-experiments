"""A MAIL_SENDER for tests: every send fails, as if the mail service were down."""


def send(message):
    raise OSError("mail service is down")
