#!/usr/bin/env python3
"""Load existing members: DATA_DIR=... python3 import_members.py members.csv

The first line of the file must be: name,email,phone
Addresses already on the list are skipped. No emails are sent.
"""
import csv
import os
import sys

from club import fields, members
from club.clock import Clock
from club.config import Config
from club.context import ContextFactory
from club.db import Database
from club.errors import Refused


def main():
    if len(sys.argv) != 2 or not os.environ.get("DATA_DIR"):
        sys.exit("Usage: DATA_DIR=<folder> python3 import_members.py members.csv")
    data_dir = os.environ["DATA_DIR"]
    try:
        with open(sys.argv[1], newline="", encoding="utf-8-sig") as handle:
            reader = csv.DictReader(handle)
            if [name.strip().lower() for name in reader.fieldnames or []] != [
                    "name", "email", "phone"]:
                sys.exit("The first line of the file must be: name,email,phone")
            reader.fieldnames = ["name", "email", "phone"]
            rows = [(reader.line_num, row) for row in reader]
    except UnicodeDecodeError:
        sys.exit("Please save the spreadsheet as 'CSV UTF-8' and try again.")
    except (OSError, csv.Error) as error:
        sys.exit("Couldn't read the file: %s" % error)

    contexts = ContextFactory(Database(data_dir), Clock(data_dir), Config(data_dir))
    added = skipped = bad = 0
    with contexts() as ctx:
        for line, row in rows:
            try:
                details = {
                    "email": fields.email(row),
                    "name": fields.text(row, "name", "member's name"),
                    "phone": fields.text(row, "phone", "phone number", limit=50, required=False),
                }
            except Refused as error:
                print("Line %d not loaded: %s" % (line, error.message))
                bad += 1
                continue
            if ctx.one("SELECT 1 FROM members WHERE email_key=?",
                       members.email_key(details["email"])):
                skipped += 1
            else:
                members.insert(ctx, organiser=False, **details)
                added += 1
    print("Added %d, already there %d, not loaded %d." % (added, skipped, bad))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
