"""Settings from DATA_DIR/config.json.  Read once, at start-up."""
import json
import os
import zoneinfo

DEFAULTS = {
    "timezone": "Europe/London",
    "late_window_hours": 24,
    "claim_hours": 24,
    "reminder_days": 2,
    "reminder_hour": 9,
    "guests_per_member": 1,
    "login_link_days": 7,
    "session_days": 90,
    "login_links_per_hour": 3,
}


class ConfigError(Exception):
    pass


def _number(low, high, whole=False):
    def check(value):
        kinds = int if whole else (int, float)
        return (isinstance(value, kinds) and not isinstance(value, bool)
                and low <= value <= high)
    kind = "a whole number" if whole else "a number"
    return check, f"{kind} from {low} to {high}"


def _zone(value):
    try:
        zoneinfo.ZoneInfo(value)
    except Exception:
        return False
    return True


def looks_like_email(value):
    if not isinstance(value, str):
        return False
    local, at, domain = "".join(value.split()).partition("@")
    return bool(local and at and domain) and "@" not in domain and value.isprintable()


RULES = {
    "timezone": (_zone, "a time zone name such as Europe/London"),
    "late_window_hours": _number(0, 720),
    "claim_hours": _number(0.01, 720),
    "reminder_days": _number(0, 60, whole=True),
    "reminder_hour": _number(0, 23, whole=True),
    "guests_per_member": _number(0, 1, whole=True),
    "login_link_days": _number(1, 365, whole=True),
    "session_days": _number(1, 3650, whole=True),
    "login_links_per_hour": _number(1, 1000, whole=True),
    "club_contact": (looks_like_email, "an email address"),
    "mail_sender": (lambda v: isinstance(v, str) and bool(v), "the name of a mail sender"),
}


class Config:
    def __init__(self, values):
        self.__dict__.update(values)
        self.zone = zoneinfo.ZoneInfo(values["timezone"])


def load(data_dir, first_organiser, environ):
    """Read (creating if need be) and check the settings.  Raises ConfigError."""
    path = os.path.join(data_dir, "config.json")
    if not os.path.exists(path):
        if not looks_like_email(first_organiser):
            raise ConfigError("ORGANISER_EMAIL must be set to an email address on the first start")
        initial = dict(DEFAULTS, club_contact=first_organiser.strip())
        with open(path + ".tmp", "w", encoding="utf-8") as handle:
            json.dump(initial, handle, indent=2)
            handle.write("\n")
        os.replace(path + ".tmp", path)
    try:
        with open(path, encoding="utf-8-sig") as handle:
            found = json.load(handle)
    except (OSError, ValueError) as exc:
        raise ConfigError(f"cannot read {path}: {exc}") from exc
    if not isinstance(found, dict):
        raise ConfigError(f"{path} must contain a JSON object")
    if "MAIL_SENDER" in found:
        found["mail_sender"] = found.pop("MAIL_SENDER")

    values = dict(DEFAULTS, mail_sender="outbox", club_contact=first_organiser)
    values.update(found)
    if environ.get("MAIL_SENDER"):
        values["mail_sender"] = environ["MAIL_SENDER"]
    for name, value in values.items():
        if name not in RULES:
            raise ConfigError(f"{path}: unknown setting '{name}'")
        check, wanted = RULES[name]
        if not check(value):
            raise ConfigError(f"{path}: '{name}' must be {wanted}, not {value!r}")
    return Config(values)
