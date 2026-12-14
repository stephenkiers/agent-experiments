"""Taking everything out as one JSON file (GET /export) and loading it into a new server.

Login links and sign-ins are deliberately left out.
"""
import hashlib
import json

from . import clock
from .errors import StartupError

VERSION = 1

# Export section -> the columns it holds, each with its type. "?" means it may be null.
TABLES = {
    "members": {"id": int, "email": str, "name": str, "phone": str, "organiser": bool,
                "active": bool},
    "trips": {"id": int, "title": str, "starts_at": "time", "places": int, "cancelled": bool,
              "empty_checked_for": "time?"},
    "bookings": {"trip_id": int, "member_id": int, "status": str, "queue_number": int,
                 "guest_name": "str?", "offered": bool},
    "reminders": {"trip_id": int, "member_id": int, "trip_date": str},
    "log": {"at": "time", "by": "str?", "action": str, "member": "str?", "trip_id": "int?"},
}
MAIL = {"id": str, "member_id": "int?", "trip_id": "int?", "kind": str, "message": dict,
        "failed_at": "time?", "attempts": int, "error": "str?", "next_attempt_at": "time?",
        "retrying": bool}
# Mail sections and the rows that belong in each. Login mail is never exported.
MAIL_SECTIONS = {"mail_failures": "failed_at IS NOT NULL", "pending_mail": "failed_at IS NULL"}


def export(tx):
    data = {"version": VERSION, "exported_at": tx.now}
    for table, columns in TABLES.items():
        data[table] = [_out(row, columns)
                       for row in tx.all(f"SELECT * FROM {table} ORDER BY rowid")]
    for trip in data["trips"]:
        trip["contacts"] = [row["member_id"] for row in tx.all(
            "SELECT member_id FROM contacts WHERE trip_id = ? ORDER BY rowid", trip["id"])]
    for section, condition in MAIL_SECTIONS.items():
        data[section] = [_out(row, MAIL) for row in tx.all(
            f"SELECT * FROM mail WHERE kind != 'login' AND {condition} ORDER BY rowid")]
    return data


def _out(row, columns):
    result = {}
    for name, kind in columns.items():
        value = row[name]
        if kind is bool:
            value = bool(value)
        elif kind is dict:
            value = json.loads(value)
        result[name] = value
    return result


def read(path):
    """Return (data, fingerprint) for an export file."""
    try:
        with open(path, "rb") as file:
            raw = file.read()
        data = json.loads(raw.decode("utf-8-sig"))
    except (OSError, ValueError) as error:
        raise StartupError(f"Cannot read IMPORT_FILE {path}: {error}")
    return data, hashlib.sha256(raw).hexdigest()


def load(tx, data):
    """Fill an empty database. Any problem raises StartupError and nothing is kept."""
    try:
        if data["version"] != VERSION:
            raise ValueError(f"unknown version {data['version']!r}")
        for table, columns in TABLES.items():
            for item in data[table]:
                row = _in(item, columns)
                if table == "members":
                    row["email_key"] = "".join(row["email"].split()).lower()
                _insert(tx, table, row)
        for trip in data["trips"]:
            for member_id in trip["contacts"]:
                _insert(tx, "contacts", {"trip_id": trip["id"], "member_id": member_id})
        for section in MAIL_SECTIONS:
            for item in data[section]:
                row = _in(item, MAIL)
                if not {"id", "to", "subject", "body", "kind"} <= row["message"].keys():
                    raise ValueError("a mail message is incomplete")
                row["message"] = json.dumps(row["message"], ensure_ascii=False)
                _insert(tx, "mail", row)
    except Exception as error:  # whatever is wrong with the file, say so and load nothing
        raise StartupError(f"IMPORT_FILE is not a valid export: {type(error).__name__}: {error}")


def _in(item, columns):
    row = {}
    for name, kind in columns.items():
        value = item[name]
        if isinstance(kind, str):
            if kind.endswith("?") and value is None:
                row[name] = None
                continue
            kind = kind.rstrip("?")
            if kind == "time":
                value = clock.to_text(clock.parse(value))
                kind = str
            else:
                kind = {"str": str, "int": int}[kind]
        if type(value) is not kind:
            raise ValueError(f"{name} has the wrong type: {value!r}")
        row[name] = value
    return row


def _insert(tx, table, row):
    # Table and column names come from this module, never from the file.
    marks = ", ".join("?" for _ in row)
    tx.run(f"INSERT INTO {table} ({', '.join(row)}) VALUES ({marks})", *row.values())
