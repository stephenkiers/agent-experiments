"""A stand-in mail module for the MAIL_SENDER setting: it keeps every message in a list."""

SENT = []


def send(message):
    SENT.append(message)
