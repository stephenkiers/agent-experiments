"""The environment variables the server is started with, checked at once."""
from __future__ import annotations

import os
import re
from collections.abc import Mapping
from dataclasses import dataclass

from .errors import InvalidInput
from .inputs import check_email
from .limits import MAX_PATH_SETTING_LENGTH, MAX_SENDER_SETTING_LENGTH

_SENDER = re.compile(r"[A-Za-z_]\w*(\.[A-Za-z_]\w*)*(:[A-Za-z_]\w*)?")


@dataclass(frozen=True)
class Settings:
    port: int
    data_dir: str
    organiser_email: str
    mail_sender: str


def read(environ: Mapping[str, str]) -> Settings:
    """Raises ValueError saying which variable is wrong."""
    missing = [n for n in ("PORT", "DATA_DIR", "ORGANISER_EMAIL") if not environ.get(n)]
    if missing:
        raise ValueError(f"please set the environment variables: {', '.join(missing)}")
    port = environ["PORT"]
    if not (port.isascii() and port.isdigit() and len(port) <= 5 and 0 < int(port) <= 65535):
        raise ValueError("PORT must be a number from 1 to 65535")
    data_dir = environ["DATA_DIR"]
    if len(data_dir) > MAX_PATH_SETTING_LENGTH:
        raise ValueError("DATA_DIR is too long")
    if os.path.exists(data_dir) and not os.path.isdir(data_dir):
        raise ValueError("DATA_DIR must be a folder")
    try:
        organiser = check_email(environ["ORGANISER_EMAIL"], "ORGANISER_EMAIL")
    except InvalidInput as error:
        raise ValueError(error.message) from error
    sender = environ.get("MAIL_SENDER") or "outbox"
    if len(sender) > MAX_SENDER_SETTING_LENGTH or not _SENDER.fullmatch(sender):
        raise ValueError("MAIL_SENDER must be a sender's name or package.module:ClassName")
    return Settings(int(port), data_dir, organiser, sender)
