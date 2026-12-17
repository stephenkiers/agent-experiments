"""The saved state of the club, kept in DATA_DIR/state.json.

Everything lives in memory and the whole file is rewritten after each change. The write
goes to a temporary file which is flushed to disk and then renamed over the old one, so a
crash leaves either the old state or the new one, never half of each. A reply is only sent
after its change is on disk, so a confirmed sign-up survives the server being killed.

For a club of a few hundred members this is small and fast, and the file is plain JSON
that a volunteer can read.

Records are plain dicts:

member  {id, name, email, phone, organiser, active, erased, created_at}
trip    {id, title, starts_at, places, cancelled, created_at, created_by,
         contacts: [member id],
         going:   [{member_id, guest_name}],                     in the order places were taken
         waiting: [{member_id, guest_name, joined_at, offered}], first come, first served
         reminded: {"<member id>": "<starts_at the reminder was for>"}}
log     {at, by_id, action, member_id, trip_id, details}
mail    see mail.py
login_tokens / sessions  {sha256 of token: {member_id, expires_at}}
"""

import json
import os
import tempfile
import threading

SCHEMA_VERSION = 1


def write_json_atomic(path, data):
    directory = os.path.dirname(path)
    fd, tmp = tempfile.mkstemp(dir=directory, prefix=".", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=1, ensure_ascii=False)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise
    try:
        dir_fd = os.open(directory, os.O_RDONLY)
        try:
            os.fsync(dir_fd)
        finally:
            os.close(dir_fd)
    except OSError:
        pass  # not every system can sync a folder; the rename itself is still atomic


class Store:
    def __init__(self, data_dir):
        self.path = os.path.join(data_dir, "state.json")
        # One lock for all state. Every change happens while holding it, so two people
        # going for the last place are handled one after the other.
        self.lock = threading.RLock()
        self.clear()

    def clear(self):
        self.members = {}
        self.trips = {}
        self.login_tokens = {}
        self.sessions = {}
        self.log = []
        self.mail = []
        self.next_ids = {"member": 1, "trip": 1, "mail": 1}

    def exists(self):
        return os.path.exists(self.path)

    def new_id(self, kind):
        value = self.next_ids[kind]
        self.next_ids[kind] = value + 1
        return value

    def load(self):
        with open(self.path, encoding="utf-8") as f:
            data = json.load(f)
        self.members = {m["id"]: m for m in data["members"]}
        self.trips = {t["id"]: t for t in data["trips"]}
        self.login_tokens = data["login_tokens"]
        self.sessions = data["sessions"]
        self.log = data["log"]
        self.mail = data["mail"]
        self.next_ids = data["next_ids"]

    def save(self):
        write_json_atomic(self.path, {
            "schema_version": SCHEMA_VERSION,
            "next_ids": self.next_ids,
            "members": sorted(self.members.values(), key=lambda m: m["id"]),
            "trips": sorted(self.trips.values(), key=lambda t: t["id"]),
            "login_tokens": self.login_tokens,
            "sessions": self.sessions,
            "log": self.log,
            "mail": self.mail,
        })

    def rollback(self):
        """Throw away unsaved changes after a failed call."""
        if self.exists():
            self.load()
        else:
            self.clear()

    # -- small lookups used in several places --

    def member_label(self, member_id):
        """How the log names a person: their email address."""
        if member_id is None:
            return None
        member = self.members.get(member_id)
        if member is None:
            return None
        if member["erased"]:
            return "Former member"
        return member["email"]
