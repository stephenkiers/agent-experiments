"""Totals for the committee and the spreadsheet for the year-end accounts."""

import csv
import io
from datetime import date

from . import money

CSV_COLUMNS = ["number", "member", "category", "spent_on", "amount", "status",
               "paid_on", "reference"]


def year_start(today):
    """The group's year runs from 1 April to 31 March."""
    return date(today.year if today.month >= 4 else today.year - 1, 4, 1)


def summary(claims, today):
    start = year_start(today)
    end = start.replace(year=start.year + 1)
    waiting = sum(row["amount"] for row in claims.rows("submitted"))
    owed = sum(row["amount"] for row in claims.rows("approved"))
    paid = sum(row["amount"] for row in claims.rows("paid")
               if start <= date.fromisoformat(row["paid_on"]) < end)
    return {"waiting": money.show(waiting), "owed": money.show(owed),
            "paid": money.show(paid)}


def claims_csv(claims, members):
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(CSV_COLUMNS)
    for row in claims.rows():
        writer.writerow([
            row["id"], members.get(row["member_id"])["name"], row["category"],
            row["spent_on"], money.show(row["amount"]), row["status"],
            row["paid_on"] or "", row["reference"] or ""])
    return output.getvalue()
