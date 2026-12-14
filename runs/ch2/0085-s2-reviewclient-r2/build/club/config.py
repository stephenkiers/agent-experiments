"""Club settings, kept in DATA_DIR/config.json and re-read whenever they are needed.

A bad file stops the server from starting. If the file is broken while the
server is running, the last good settings stay in force (never the defaults)
and the problem is logged; the server will not restart until it is fixed.
"""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, fields, replace
from typing import Dict, List, Optional, Tuple
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from .errors import ConfigError
from .fields import normalise_email
from .logs import log

MAX_URL_LENGTH = 200
MAX_TIMEZONE_LENGTH = 64


@dataclass(frozen=True)
class Settings:
    club_contact: str
    timezone: str = "Europe/London"
    site_url: str = "https://club.example"
    late_window_hours: int = 24
    reminder_days: int = 2
    reminder_hour: int = 9
    guests_per_member: int = 1
    login_link_days: int = 7
    session_days: int = 90
    login_links_per_hour: int = 3
    mail_retry_hours: int = 48
    log_retention_days: int = 730
    mail_retention_days: int = 365


# Smallest and largest allowed value of every whole-number setting.
RANGES: Dict[str, Tuple[int, int]] = {
    "late_window_hours": (0, 8760),
    "reminder_days": (0, 365),
    "reminder_hour": (0, 23),
    "guests_per_member": (0, 100),
    "login_link_days": (1, 365),
    "session_days": (1, 3650),
    "login_links_per_hour": (1, 1000),
    "mail_retry_hours": (0, 8760),
    "log_retention_days": (30, 36500),
    "mail_retention_days": (7, 36500),
}


def parse_settings(path: str, text: str, default_contact: str) -> Settings:
    """Check the whole file. Omitted settings take their documented default.

    Raises ConfigError naming the file and field.
    """
    def no_repeats(pairs: List[Tuple[str, object]]) -> Dict[str, object]:
        result: Dict[str, object] = {}
        for key, value in pairs:
            if key in result:
                raise ConfigError(path, key, "is set twice")
            result[key] = value
        return result

    try:
        raw = json.loads(text, object_pairs_hook=no_repeats)
    except (ValueError, RecursionError) as error:
        raise ConfigError(path, "", f"is not valid JSON ({error})") from error
    if not isinstance(raw, dict):
        raise ConfigError(path, "", "must be a JSON object")
    known = {f.name for f in fields(Settings)}
    for key in raw:
        if key not in known:
            raise ConfigError(path, repr(key), "is not a setting")

    settings = Settings(club_contact=default_contact)
    numbers = {key: _number(path, key, raw[key]) for key in RANGES if key in raw}
    settings = replace(settings, **numbers)  # type: ignore[arg-type]
    if "timezone" in raw:
        settings = replace(settings, timezone=_timezone(path, raw["timezone"]))
    if "site_url" in raw:
        settings = replace(settings, site_url=_url(path, raw["site_url"]))
    return replace(settings, club_contact=_contact(path, raw.get("club_contact", default_contact)))


def _number(path: str, key: str, value: object) -> int:
    low, high = RANGES[key]
    if type(value) is not int or not low <= value <= high:
        raise ConfigError(path, key, f"must be a whole number from {low} to {high}, not {value!r}")
    return value


def _timezone(path: str, value: object) -> str:
    problem = f"is not a time zone such as Europe/London: {value!r}"
    if not isinstance(value, str) or len(value) > MAX_TIMEZONE_LENGTH:
        raise ConfigError(path, "timezone", problem)
    try:
        ZoneInfo(value)
    except (ZoneInfoNotFoundError, ValueError, OSError) as error:
        raise ConfigError(path, "timezone", problem) from error
    return value


def _url(path: str, value: object) -> str:
    problem = f"must be a web address such as https://club.example, not {value!r}"
    if (not isinstance(value, str) or len(value) > MAX_URL_LENGTH or not value.isprintable()
            or any(c in value for c in " ?#")):
        raise ConfigError(path, "site_url", problem)
    try:
        parts = urlsplit(value)
    except ValueError as error:
        raise ConfigError(path, "site_url", problem) from error
    if parts.scheme not in ("http", "https") or not parts.netloc:
        raise ConfigError(path, "site_url", problem)
    return value


def _contact(path: str, value: object) -> str:
    """Every email's replies must reach somebody, so this can never be empty."""
    try:
        if not isinstance(value, str):
            raise ValueError("not text")
        return normalise_email(value)
    except ValueError as error:
        raise ConfigError(path, "club_contact", f"must be an email address, not {value!r}") from error


class Config:
    def __init__(self, data_dir: str, organiser_email: str) -> None:
        """Read and check the file, creating it on first start.

        Raises ConfigError if it is bad, or if it is missing and there is no
        organiser address to use as the club contact (nothing is written then).
        """
        self.path = os.path.join(data_dir, "config.json")
        self._default_contact = organiser_email
        if not os.path.lexists(self.path):
            self._create()
        self._text: Optional[str] = self._read()
        self._settings = parse_settings(self.path, self._text, self._default_contact)
        self._reported = ""

    def load(self) -> Settings:
        """Current settings; the last good ones if the file has since been broken."""
        try:
            text = self._read()
            if text != self._text:
                self._settings = parse_settings(self.path, text, self._default_contact)
                self._text = text
            self._reported = ""
        except ConfigError as error:
            # The one deliberate fallback (see the module docstring). Logged once.
            if str(error) != self._reported:
                self._reported = str(error)
                log.error("settings not changed: %s", error)
        return self._settings

    def _read(self) -> str:
        try:
            with open(self.path, encoding="utf-8-sig") as f:
                return f.read()
        except (OSError, UnicodeError) as error:
            raise ConfigError(self.path, "", f"cannot be read ({error})") from error

    def _create(self) -> None:
        if not self._default_contact:
            raise ConfigError(self.path, "club_contact",
                              "is needed; set ORGANISER_EMAIL for the first start")
        settings = Settings(club_contact=self._default_contact)
        try:
            with open(self.path, "x", encoding="utf-8") as f:
                json.dump(asdict(settings), f, indent=2)
                f.write("\n")
        except FileExistsError:
            pass  # Someone else just wrote it; it is read and checked like any other.
        except OSError as error:
            raise ConfigError(self.path, "", f"cannot be written ({error})") from error
