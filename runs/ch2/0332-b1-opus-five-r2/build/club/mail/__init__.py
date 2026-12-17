"""Outgoing mail: templates, the pluggable sender, and the retrying queue."""

from .mailer import Mailer
from .senders import OutboxSender
from .templates import KINDS, Templates

__all__ = ["KINDS", "Mailer", "OutboxSender", "Templates"]
