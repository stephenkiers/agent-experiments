"""Club settings, kept in DATA_DIR/config.json so the committee can change them.

The file is read each time it is needed, so changes apply without a restart.
Each good version is copied to config.last_good.json. While config.json has a
mistake in it, the last good settings stay in force (even across a restart),
`problem` says what is wrong, and app.py emails the organisers about it.
"""
from __future__ import annotations

import json
import logging
import os
import zoneinfo
from dataclasses import asdict, dataclass, fields

from .errors import ConfigError, InvalidInput
from .inputs import check_email
from .limits import MAX_URL_LENGTH

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Config:
    timezone: str = "Europe/London"
    late_window_hours: int = 24
    reminder_days: int = 2
    reminder_hour: int = 9
    guests_per_member: int = 1
    login_link_days: int = 7
    session_days: int = 90
    login_links_per_hour: int = 3
    club_contact: str = ""
    site_url: str = "https://club.example"

    @property
    def zone(self) -> zoneinfo.ZoneInfo:
        return zoneinfo.ZoneInfo(self.timezone)


# Allowed range for each number.
_RANGES = {
    "late_window_hours": (0, 24 * 30),
    "reminder_days": (0, 60),
    "reminder_hour": (0, 23),
    "guests_per_member": (0, 10),
    "login_link_days": (1, 365),
    "session_days": (1, 3650),
    "login_links_per_hour": (1, 100),
}


def _number(saved: dict[str, object], key: str, default: int) -> int:
    value = saved.get(key, default)
    low, high = _RANGES[key]
    if not isinstance(value, int) or isinstance(value, bool) or not low <= value <= high:
        raise ValueError(f"{key} must be a whole number from {low} to {high}")
    return value


def _text(saved: dict[str, object], key: str, default: str) -> str:
    value = saved.get(key, default)
    if not isinstance(value, str) or len(value) > MAX_URL_LENGTH:
        raise ValueError(f"{key} must be text of at most {MAX_URL_LENGTH} characters")
    return value.strip()


def parse(saved: object) -> Config:
    """Settings from decoded JSON. Raises ValueError naming what is wrong."""
    if not isinstance(saved, dict):
        raise ValueError("must be a JSON object")
    unknown = sorted(set(saved) - {f.name for f in fields(Config)})
    if unknown:
        raise ValueError(f"unknown setting(s): {', '.join(unknown)[:MAX_URL_LENGTH]}")
    d = Config()
    config = Config(
        timezone=_text(saved, "timezone", d.timezone),
        late_window_hours=_number(saved, "late_window_hours", d.late_window_hours),
        reminder_days=_number(saved, "reminder_days", d.reminder_days),
        reminder_hour=_number(saved, "reminder_hour", d.reminder_hour),
        guests_per_member=_number(saved, "guests_per_member", d.guests_per_member),
        login_link_days=_number(saved, "login_link_days", d.login_link_days),
        session_days=_number(saved, "session_days", d.session_days),
        login_links_per_hour=_number(saved, "login_links_per_hour", d.login_links_per_hour),
        club_contact=_text(saved, "club_contact", d.club_contact),
        site_url=_text(saved, "site_url", d.site_url).rstrip("/"),
    )
    try:
        _ = config.zone
    except (KeyError, ValueError, OSError) as error:
        raise ValueError(f"unknown timezone {config.timezone!r}") from error
    if config.club_contact:
        try:
            check_email(config.club_contact, "club_contact")
        except InvalidInput as error:
            raise ValueError(error.message) from error
    url = config.site_url
    if not url.startswith(("http://", "https://")) or any(c.isspace() for c in url):
        raise ValueError("site_url must be a web address starting http:// or https://")
    return config


def _read(path: str) -> Config:
    with open(path, encoding="utf-8") as handle:
        return parse(json.load(handle))


def _write(path: str, config: Config) -> None:
    with open(path + ".tmp", "w", encoding="utf-8") as handle:
        json.dump(asdict(config), handle, indent=2)
        handle.write("\n")
    os.replace(path + ".tmp", path)


class ConfigFile:
    def __init__(self, data_dir: str) -> None:
        self._path = os.path.join(data_dir, "config.json")
        self._backup = os.path.join(data_dir, "config.last_good.json")
        self._good: Config | None = None
        self.problem: str | None = None  # why config.json is being ignored

    def create_if_missing(self) -> None:
        """Write the defaults on the very first start. Raises OSError."""
        if not os.path.exists(self._path) and not os.path.exists(self._backup):
            _write(self._path, Config())

    def load(self) -> Config:
        """The settings in force now.

        Raises ConfigError only if config.json is bad and no good copy of it
        has ever been saved.
        """
        try:
            config = _read(self._path)
        except (OSError, ValueError) as error:
            return self._fall_back(f"{self._path}: {error}")
        if config != self._good:
            try:
                _write(self._backup, config)
            except OSError as error:
                log.error("could not save %s: %s", self._backup, error)
        self._good, self.problem = config, None
        return config

    def _fall_back(self, problem: str) -> Config:
        if self._good is None:
            try:
                self._good = _read(self._backup)
            except (OSError, ValueError) as error:
                raise ConfigError(problem) from error
        if problem != self.problem:  # say it once, not every tick
            log.error("using the last good settings; %s", problem)
            self.problem = problem
        return self._good
