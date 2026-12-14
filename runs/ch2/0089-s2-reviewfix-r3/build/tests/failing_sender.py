"""A MAIL_SENDER for tests. It fails while DATA_DIR/mail-down exists."""
import os

from club.errors import SendError
from club.models import Message
from club.senders import OutboxSender


class FailingSender(OutboxSender):
    def send(self, mail_id: int, message: Message) -> None:
        if os.path.exists(os.path.join(os.path.dirname(self.folder), "mail-down")):
            # Quotes the body, as a careless mail library might.
            raise SendError(f"rejected: {message.body}")
        super().send(mail_id, message)
