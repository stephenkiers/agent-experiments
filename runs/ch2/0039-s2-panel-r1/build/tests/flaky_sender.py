"""A mail sender for tests: fails while DATA_DIR/mail-down exists."""
import os

from club.mail import outbox_sender


def make(data_dir):
    real = outbox_sender(data_dir)

    def send(message):
        if os.path.exists(os.path.join(data_dir, "mail-down")):
            raise ConnectionError("mail service is down")
        real(message)

    return send
