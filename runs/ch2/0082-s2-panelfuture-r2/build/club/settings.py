"""Club settings from DATA_DIR/config.json. Read once, at start-up."""
import json
import os
from datetime import datetime
from zoneinfo import ZoneInfo

from . import clock

# name: (default, smallest allowed, largest allowed)
NUMBERS = {
    "late_window_hours": (24, 0, 24 * 30),
    "reminder_days": (2, 0, 60),
    "reminder_hour": (9, 0, 23),
    "guests_per_member": (1, 0, 20),
    "login_link_days": (7, 1, 365),
    "session_days": (90, 1, 3650),
    "login_links_per_hour": (3, 1, 1000),
    "mail_retry_minutes": (15, 1, 24 * 60),
    "mail_retry_hours": (24, 0, 24 * 30),
}
TEXTS = {
    "timezone": "Europe/London",
    "club_name": "Walking Club",
    "club_contact": "",
    "site_url": "https://club.example",
}


class BadSetting(Exception):
    pass


class Settings:
    def __init__(self, values):
        for name, value in values.items():
            setattr(self, name, value)
        self.zone = ZoneInfo(self.timezone)

    def local(self, when):
        """A stored time as people in the club read it."""
        return clock.parse(when).astimezone(self.zone)

    def friendly(self, when):
        moment = self.local(when)
        return f"{moment:%A} {moment.day} {moment:%B %Y} at {moment:%H:%M}"

    def short(self, when):
        return f"{self.local(when):%Y-%m-%d %H:%M}"

    def reminder_due(self, starts_at):
        """reminder_days before the trip's date, at reminder_hour club time."""
        day = self.local(starts_at).date().toordinal() - self.reminder_days
        date = datetime.fromordinal(day)
        return clock.stamp(date.replace(hour=self.reminder_hour, tzinfo=self.zone))


def load(data_dir):
    path = os.path.join(data_dir, "config.json")
    values = {name: rule[0] for name, rule in NUMBERS.items()}
    values.update(TEXTS)
    if not os.path.exists(path):
        # Write the defaults out so whoever runs the server can see them.
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(values, handle, indent=2)
    try:
        with open(path, encoding="utf-8-sig") as handle:
            given = json.load(handle)
    except (OSError, ValueError) as error:
        raise BadSetting(f"config.json cannot be read: {error}")
    if not isinstance(given, dict):
        raise BadSetting("config.json must hold a JSON object")

    mail_sender = given.pop("MAIL_SENDER", given.pop("mail_sender", "outbox"))
    for name, value in given.items():
        if name in NUMBERS:
            _, low, high = NUMBERS[name]
            if type(value) is not int or not low <= value <= high:
                raise BadSetting(f"{name} must be a whole number from {low} to {high}")
        elif name in TEXTS:
            if not isinstance(value, str):
                raise BadSetting(f"{name} must be text")
            value = value.strip()
        else:
            raise BadSetting(f"{name} is not a setting")
        values[name] = value

    try:
        ZoneInfo(values["timezone"] or "-")
    except Exception:
        raise BadSetting(f"timezone {values['timezone']!r} is not a known time zone")
    if not values["site_url"].startswith(("http://", "https://")):
        raise BadSetting("site_url must start with http:// or https://")
    values["site_url"] = values["site_url"].rstrip("/")
    if values["club_contact"] and "@" not in values["club_contact"]:
        raise BadSetting("club_contact must be an email address or empty")

    values["mail_sender"] = os.environ.get("MAIL_SENDER") or mail_sender
    return Settings(values)
