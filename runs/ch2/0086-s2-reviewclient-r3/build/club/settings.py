"""The environment variables, read once at start-up."""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from typing import Mapping

from . import limits, validate
from .errors import SettingsError
from .mail import SENDERS


@dataclass(frozen=True)
class Settings:
    """Checked environment variables."""

    port: int
    data_dir: str
    organiser_email: str
    mail_sender: str

    @staticmethod
    def from_environ(environ: Mapping[str, str]) -> Settings:
        """Raises SettingsError saying which variable is wrong. Creates nothing."""
        missing = [name for name in ("PORT", "DATA_DIR", "ORGANISER_EMAIL") if not environ.get(name)]
        if missing:
            raise SettingsError(f"Please set {', '.join(missing)}.")

        port = environ["PORT"].strip()
        if not re.fullmatch(r"[0-9]{1,5}", port) or not 0 < int(port) <= limits.MAX_PORT:
            raise SettingsError(f"PORT must be a number from 1 to {limits.MAX_PORT}.")

        data_dir = environ["DATA_DIR"]
        if len(data_dir) > limits.MAX_PATH:
            raise SettingsError("DATA_DIR is too long.")
        data_dir = os.path.abspath(data_dir)
        if os.path.exists(data_dir) and not os.path.isdir(data_dir):
            raise SettingsError("DATA_DIR is a file, not a folder.")

        organiser = "".join(environ["ORGANISER_EMAIL"].split())
        if not validate.is_email(organiser):
            raise SettingsError("ORGANISER_EMAIL is not an email address.")

        sender = environ.get("MAIL_SENDER") or "outbox"
        if sender not in SENDERS:
            raise SettingsError(f"Unknown MAIL_SENDER. Available: {', '.join(SENDERS)}.")
        return Settings(int(port), data_dir, organiser, sender)
