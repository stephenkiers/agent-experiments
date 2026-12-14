"""The club's settings, in DATA_DIR/config.json. Read once, at start."""
import json
from zoneinfo import ZoneInfo

DEFAULTS = {
    "timezone": "Europe/London",
    "late_window_hours": 24,
    "reminder_days": 2,
    "reminder_hour": 9,
    "club_contact": "",
    "guests_per_member": 1,
    "login_link_days": 7,
    "session_days": 90,
    "login_links_per_hour": 3,
}

# name: (smallest, largest) for the whole-number settings
RANGES = {
    "late_window_hours": (0, 24 * 365),
    "reminder_days": (0, 365),
    "reminder_hour": (0, 23),
    "guests_per_member": (0, 20),
    "login_link_days": (1, 365),
    "session_days": (1, 3650),
    "login_links_per_hour": (1, 1000),
}


class ConfigError(Exception):
    pass


def load(data_dir, first_organiser):
    path = data_dir / "config.json"
    if not path.exists():
        if "@" not in first_organiser:
            raise ConfigError("Set ORGANISER_EMAIL to the first organiser's email address.")
        initial = dict(DEFAULTS, club_contact=first_organiser)
        path.write_text(json.dumps(initial, indent=2) + "\n")
    try:
        given = json.loads(path.read_text())
    except (OSError, ValueError) as error:
        raise ConfigError(f"{path} is not readable JSON: {error}")
    if not isinstance(given, dict):
        raise ConfigError(f"{path} must hold a JSON object")
    unknown = sorted(set(given) - set(DEFAULTS))
    if unknown:
        raise ConfigError(f"{path} has settings that don't exist: {', '.join(unknown)}")
    config = {**DEFAULTS, "club_contact": first_organiser, **given}
    for name, (low, high) in RANGES.items():
        value = config[name]
        if type(value) is not int or not low <= value <= high:
            raise ConfigError(f"{path}: {name} must be a whole number from {low} to {high}, not {value!r}")
    try:
        ZoneInfo(config["timezone"])
    except Exception:
        raise ConfigError(f"{path}: timezone {config['timezone']!r} is not a known time zone")
    contact = config["club_contact"]
    if not isinstance(contact, str) or "@" not in contact:
        raise ConfigError(f"{path}: club_contact must be an email address")
    return config
