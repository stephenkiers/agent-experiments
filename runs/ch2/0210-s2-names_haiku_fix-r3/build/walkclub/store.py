"""Saving the club's data: one JSON file, rewritten whole and atomically after every change."""

import json
import os

from .errors import StartupError

DATA_FILE = "data.json"


def empty_data():
    return {
        "counters": {},         # name -> last number handed out
        "members": {},          # str(id) -> member
        "trips": {},            # str(id) -> trip, including its entries
        "sessions": {},         # sha256(session token) -> {member_id, expires_at}
        "login_tokens": {},     # sha256(login token) -> {member_id, expires_at}
        "login_requests": {},   # email key -> ISO times of recent link requests
        "reminders_sent": {},   # "trip|starts_at|member" -> when it was sent
        "mail_failures": {},    # str(id) -> a mail that failed to send
        "log": [],              # the organisers' history, oldest first
    }


def write_json_file(path, value):
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(value, handle, indent=1, ensure_ascii=False, sort_keys=True)
        handle.flush()
        os.fsync(handle.fileno())


class Store:
    """Holds the data in memory and writes it to DATA_DIR/data.json.

    Callers hold the service lock while they change `data` and call `save`.
    """

    def __init__(self, data_dir):
        self.path = os.path.join(data_dir, DATA_FILE)
        self.data = self._load()

    def _load(self):
        if not os.path.exists(self.path):
            return empty_data()
        try:
            with open(self.path, encoding="utf-8") as handle:
                loaded = json.load(handle)
        except (OSError, json.JSONDecodeError) as error:
            raise StartupError(
                f"{self.path} cannot be read ({error}). Restore it from a backup, "
                "or move it out of the way to start with an empty club."
            )
        if not isinstance(loaded, dict):
            raise StartupError(f"{self.path} is not a club data file.")
        return {**empty_data(), **loaded}

    def next_id(self, name):
        counters = self.data["counters"]
        counters[name] = counters.get(name, 0) + 1
        return counters[name]

    def save(self):
        tmp = self.path + ".tmp"
        write_json_file(tmp, self.data)
        os.replace(tmp, self.path)
