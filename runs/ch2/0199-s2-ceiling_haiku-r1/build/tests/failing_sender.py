"""Test double for MAIL_SENDER: refuses every 'booked' message and records the rest like fake_sender."""

import fake_sender


def send(message):
    if message["kind"] == "booked":
        raise RuntimeError("the mail service is down")
    fake_sender.send(message)
