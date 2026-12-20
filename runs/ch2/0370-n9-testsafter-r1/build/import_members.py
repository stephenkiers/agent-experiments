"""Load existing members: DATA_DIR=... python3 import_members.py members.csv

The first row must be: name,email,phone. Addresses already present are skipped,
and no welcome emails are sent.
"""
import csv
import os
import sys

from club import checks, members
from club.app import App
from club.errors import Refused
from club.settings import SettingsError


def import_file(app, path):
    """Returns (number added, list of notes about rows left out)."""
    with open(path, newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        reader.fieldnames = [name.strip().lower() for name in reader.fieldnames or []]
        if not {"name", "email", "phone"} <= set(reader.fieldnames):
            raise ValueError("The first row must be: name,email,phone")
        rows = list(reader)
    added, notes = 0, []
    with app.work() as ctx:
        for number, row in enumerate(rows, start=2):
            try:
                address = checks.email(row["email"])
                name = checks.text(row["name"], "name")
                phone = checks.text(row["phone"], "phone number", required=False, limit=50)
            except Refused as problem:
                notes.append(f"Row {number} left out: {problem.message}")
                continue
            if members.by_email(ctx, address):
                notes.append(f"Row {number} skipped: that email address is already there.")
                continue
            members.insert(ctx, address, name, phone)
            added += 1
    return added, notes


def main():
    if len(sys.argv) != 2 or not os.environ.get("DATA_DIR"):
        sys.exit("Usage: DATA_DIR=... python3 import_members.py members.csv")
    try:
        added, notes = import_file(App(os.environ["DATA_DIR"]), sys.argv[1])
    except (OSError, ValueError, csv.Error, SettingsError) as problem:
        sys.exit(f"Nothing imported: {problem}")
    print("\n".join(notes + [f"{added} member(s) added."]))


if __name__ == "__main__":
    main()
