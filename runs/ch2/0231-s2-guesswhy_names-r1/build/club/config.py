"""DATA_DIR/config.json: the club's numbers. Read once at start; bad values stop the server."""

import json
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

# name -> (default, smallest allowed, largest allowed or None)
INTEGER_SETTINGS = {
    "late_window_hours": (24, 0, None),
    "reminder_days": (2, 0, None),
    "reminder_hour": (9, 0, 23),
    "guest_limit": (1, 0, None),
    "login_link_days": (7, 1, None),
    "session_days": (90, 1, None),
    "login_requests_per_window": (3, 1, None),
    "login_window_minutes": (60, 1, None),
    "mail_retry_minutes": (15, 1, None),
    "mail_retry_days": (3, 1, None),
}
DEFAULT_TIMEZONE = "Europe/London"


class ConfigError(Exception):
    def __init__(self, key, reason):
        super().__init__(f"config.json: {key}: {reason}")


class Config:
    def __init__(self, values):
        for key in INTEGER_SETTINGS:
            setattr(self, key, values[key])
        self.timezone_name = values["timezone"]
        self.timezone = ZoneInfo(self.timezone_name)
        self.club_contact = values["club_contact"]


def load_config(data_dir, organiser_email):
    path = data_dir / "config.json"
    if path.exists():
        try:
            raw = json.loads(path.read_text())
        except ValueError as error:
            raise ConfigError("(file)", f"is not valid JSON ({error})")
        if not isinstance(raw, dict):
            raise ConfigError("(file)", "must be one JSON object")
    else:
        raw = None

    values = {key: rule[0] for key, rule in INTEGER_SETTINGS.items()}
    values["timezone"] = DEFAULT_TIMEZONE
    values["club_contact"] = organiser_email
    if raw is None:
        if not organiser_email:
            raise ConfigError("club_contact", "no config.json yet, so ORGANISER_EMAIL is needed to fill it in")
        path.write_text(json.dumps(values, indent=2) + "\n")
    else:
        for key in raw:
            if key not in values:
                raise ConfigError(key, "is not a known setting")
        values.update(raw)

    for key, (_, low, high) in INTEGER_SETTINGS.items():
        value = values[key]
        if isinstance(value, bool) or not isinstance(value, int):
            raise ConfigError(key, "must be a whole number")
        if value < low or (high is not None and value > high):
            limit = f"between {low} and {high}" if high is not None else f"{low} or more"
            raise ConfigError(key, f"must be {limit}")
    try:
        if not isinstance(values["timezone"], str):
            raise ZoneInfoNotFoundError
        ZoneInfo(values["timezone"])
    except (ZoneInfoNotFoundError, ValueError):
        raise ConfigError("timezone", "is not a known time zone name")
    contact = values["club_contact"]
    if not isinstance(contact, str) or "@" not in contact:
        raise ConfigError("club_contact", "must be an email address")
    return Config(values)
