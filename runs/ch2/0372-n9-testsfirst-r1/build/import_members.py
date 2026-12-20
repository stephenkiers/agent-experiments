#!/usr/bin/env python3
"""One-off load of existing members:  DATA_DIR=... python3 import_members.py members.csv

The CSV has the header name,email,phone. Addresses already in the club are
skipped, and no emails are sent.
"""
import csv
import io
import os
import sys

from club import fields, members
from club.context import Context
from club.db import Database
from club.errors import Refused


def read_rows(path):
    with open(path, "rb") as f:
        data = f.read()
    try:
        content = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        content = data.decode("cp1252")   # what Excel often saves
    reader = csv.DictReader(io.StringIO(content, newline=""))
    reader.fieldnames = [(n or "").strip().lower() for n in reader.fieldnames or []]
    if not {"name", "email", "phone"} <= set(reader.fieldnames):
        sys.exit("The first line of the file must be: name,email,phone")
    return list(reader)


def main():
    if len(sys.argv) != 2 or "DATA_DIR" not in os.environ:
        sys.exit("Usage: DATA_DIR=... python3 import_members.py members.csv")
    rows = read_rows(sys.argv[1])
    added = skipped = 0
    database = Database(os.environ["DATA_DIR"])
    with database.transaction() as conn:
        ctx = Context(conn, None, None, None, None)
        for line, row in enumerate(rows, start=2):
            row = {k: (v or "").strip() for k, v in row.items() if k}
            try:
                address = fields.email(row)
                name = fields.line(row, "name", "a name")
            except Refused as e:
                print(f"Line {line} not loaded: {e.message}")
                continue
            if members.by_email(ctx, address):
                skipped += 1
                continue
            members.insert(ctx, address, name, row["phone"], False)
            added += 1
    database.close()
    print(f"Added {added} members; skipped {skipped} already present.")


if __name__ == "__main__":
    main()
