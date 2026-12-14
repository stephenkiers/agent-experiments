"""Taking everything away as one JSON file, and loading it into a new server.

Login links and sessions are left behind, so everyone asks for a new link.
"""

import json
import os

from . import clock, config, validate, wording

VERSION = 1


class ImportFailed(Exception):
    pass


def export(app, db):
    def rows(sql, *args):
        return [dict(row) for row in db.execute(sql, args)]

    trips = rows("SELECT * FROM trips ORDER BY id")
    for trip in trips:
        trip["starts_at"] = clock.iso(trip["starts_at"])
        trip["contacts"] = [r["member_id"] for r in
                            rows("SELECT member_id FROM contacts WHERE trip_id = ?", trip["id"])]
        trip["bookings"] = rows("SELECT * FROM bookings WHERE trip_id = ? ORDER BY id", trip["id"])
    return {
        "version": VERSION,
        "exported_at": clock.iso(app.now()),
        "members": rows("SELECT * FROM members ORDER BY id"),
        "trips": trips,
        "log": rows("SELECT * FROM log ORDER BY id"),
        # Unsent login emails hold login links, so they stay behind.
        "mail": rows("SELECT * FROM mail WHERE kind != 'login' ORDER BY id"),
        "config": app.config.as_dict(),
        "templates": {kind: app.words.source(kind) or original
                      for kind, original in wording.ORIGINALS.items()},
    }


def read(path):
    try:
        with open(path, encoding="utf-8-sig") as handle:
            data = json.load(handle)
        if data.get("version") != VERSION:
            raise ImportFailed("IMPORT_FILE is not a version 1 export.")
        config.Config(data["config"], "")
        for key, kind in (("members", list), ("trips", list), ("log", list), ("mail", list),
                          ("templates", dict)):
            if not isinstance(data[key], kind):
                raise ImportFailed(f"IMPORT_FILE can't be used: '{key}' is wrong.")
        if not all(isinstance(text, str) for text in data["templates"].values()):
            raise ImportFailed("IMPORT_FILE can't be used: 'templates' is wrong.")
    except (OSError, ValueError, KeyError, AttributeError, config.ConfigError) as error:
        raise ImportFailed(f"IMPORT_FILE can't be used: {error}") from None
    return data


def write_files(data_dir, data):
    """Settings and reworded emails. Files already there are left alone."""
    if not os.path.exists(config.path(data_dir)):
        with open(config.path(data_dir), "w", encoding="utf-8") as handle:
            json.dump(data["config"], handle, indent=2)
    shipped = wording.Wording(data_dir)
    for kind, text in data["templates"].items():
        # Only wording that differs from this server's own needs keeping.
        if kind in wording.ORIGINALS and text != shipped.source(kind):
            os.makedirs(shipped.imported_dir, exist_ok=True)
            path = os.path.join(shipped.imported_dir, kind + ".txt")
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(text)


def _insert(db, table, row):
    columns = [r["name"] for r in db.execute(f"PRAGMA table_info({table})")]
    used = [c for c in columns if c in row]
    db.execute(f"INSERT INTO {table} ({','.join(used)}) VALUES ({','.join('?' * len(used))})",
               [row[c] for c in used])


def load(db, data):
    """Fill an empty database. The caller's transaction makes it all or nothing."""
    try:
        for member in data["members"]:
            email = member.get("email")
            _insert(db, "members",
                    dict(member, email_key=validate.email_key(email) if email else None))
        for trip in data["trips"]:
            _insert(db, "trips", dict(trip, starts_at=clock.parse(trip["starts_at"])))
            for member_id in trip["contacts"]:
                _insert(db, "contacts", {"trip_id": trip["id"], "member_id": member_id})
            for booking in trip["bookings"]:
                _insert(db, "bookings", booking)
        for table in ("log", "mail"):
            for row in data[table]:
                _insert(db, table, row)
    except Exception as error:
        raise ImportFailed(f"IMPORT_FILE is damaged ({type(error).__name__}: {error})") from None
