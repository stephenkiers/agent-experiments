"""A mail service the tests can switch off: it fails while DATA_DIR/mail_down exists."""
import os

from club.mail import OutboxSender


class FlakySender(OutboxSender):
    def send(self, message, mail_id):
        if os.path.exists(os.path.join(self.data_dir, "mail_down")):
            raise ConnectionError("mail service is down")
        super().send(message, mail_id)
