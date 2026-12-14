"""Settings from DATA_DIR/config.json, created with the agreed values on first start."""
import json
import os
from zoneinfo import ZoneInfo

DEFAULTS = {
    "late_window_hours": 24,
    "reminder_days": 2,
    "reminder_hour": 9,
    "empty_place_alert_hours": 6,
    "timezone": "Europe/London",
    "club_contact": "",  # empty: the first organiser's address
    "MAIL_SENDER": "outbox",  # an environment variable of the same name wins
}

_WHOLE_NUMBERS = {
    "late_window_hours": (0, 24 * 365),
    "reminder_days": (0, 365),
    "reminder_hour": (0, 23),
    "empty_place_alert_hours": (0, 24 * 365),
}


class ConfigError(Exception):
    pass


def load(data_dir, environ=os.environ):
    path = os.path.join(data_dir, "config.json")
    if not os.path.exists(path):
        with open(path, "w", encoding="utf-8") as file:
            json.dump(DEFAULTS, file, indent=2)
            file.write("\n")
    try:
        with open(path, encoding="utf-8") as file:
            stored = json.load(file)
    except ValueError as error:
        raise ConfigError(f"{path} is not valid JSON: {error}") from error
    if not isinstance(stored, dict):
        raise ConfigError(f"{path} must hold a JSON object")
    unknown = sorted(set(stored) - set(DEFAULTS))
    if unknown:
        raise ConfigError(f"unknown setting in config.json: {', '.join(unknown)}")

    config = {**DEFAULTS, **stored}
    if environ.get("MAIL_SENDER"):
        config["MAIL_SENDER"] = environ["MAIL_SENDER"]
    for key, (low, high) in _WHOLE_NUMBERS.items():
        value = config[key]
        if type(value) is not int or not low <= value <= high:
            raise ConfigError(f"setting {key} must be a whole number from {low} to {high}")
    for key in ("timezone", "club_contact", "MAIL_SENDER"):
        if not isinstance(config[key], str):
            raise ConfigError(f"setting {key} must be text")
    if config["club_contact"] and "@" not in config["club_contact"]:
        raise ConfigError("setting club_contact must be an email address or empty")
    try:
        config["zone"] = ZoneInfo(config["timezone"])
    except Exception as error:  # ZoneInfo raises several unrelated types
        raise ConfigError(f"setting timezone is not a known time zone: {config['timezone']!r}") from error
    return config
