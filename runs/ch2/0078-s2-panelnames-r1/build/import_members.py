"""Load existing members from a spreadsheet saved as CSV with the header name,email,phone.

    DATA_DIR=... python3 import_members.py members.csv

Addresses already on the books are skipped, and nobody is emailed.
"""

import csv
import io
import os
import sys

from club import members, validate
from club.app import Club
from club.errors import Refused, StartupError


def read_rows(path):
    with open(path, "rb") as handle:
        raw = handle.read()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("cp1252")  # what some spreadsheet programs save
    reader = csv.DictReader(io.StringIO(text, newline=""))
    reader.fieldnames = [name.strip().lower() for name in reader.fieldnames or []]
    missing = {"name", "email", "phone"} - set(reader.fieldnames)
    if missing:
        raise StartupError("the first line must have the columns name,email,phone")
    return list(reader)


def import_members(club, rows):
    """(number added, list of notes about rows left out)."""
    added, notes = 0, []
    with club.transaction() as tx:
        for number, row in enumerate(rows, start=2):
            try:
                address = validate.email(row["email"])
                name = validate.line(row["name"], "name", limit=100)
                phone = validate.line(row["phone"], "phone number", limit=50, required=False)
            except Refused as problem:
                notes.append(f"Line {number} not imported: {problem.message}")
                continue
            if members.find_by_email(tx, address):
                notes.append(f"Line {number} skipped: that address is already there.")
                continue
            members.insert(tx, address, name, phone)
            added += 1
    return added, notes


def main():
    if len(sys.argv) != 2 or "DATA_DIR" not in os.environ:
        sys.exit("Usage: DATA_DIR=... python3 import_members.py members.csv")
    try:
        rows = read_rows(sys.argv[1])
        added, notes = import_members(Club.open(os.environ["DATA_DIR"]), rows)
    except (OSError, StartupError, csv.Error, UnicodeDecodeError) as problem:
        sys.exit(f"Nothing imported: {problem}")
    print("\n".join(notes + [f"Added {added} members."]))


if __name__ == "__main__":
    main()
