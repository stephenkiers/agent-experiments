"""The CSV for the accounts and the examiner."""

import csv
import io
import re
from datetime import date

from .errors import Refused
from .fields import pounds

COLUMNS = ["number", "member", "category", "spent_on", "amount", "status", "paid_on", "reference"]


def _safe(value):
    """Stop a spreadsheet running typed text as a formula."""
    if value.startswith(("\t", "\r", "\n")) or value.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + value
    return value


def claims_csv(db, year=None):
    """Every claim, oldest first. year=2026 means 1 April 2026 to 31 March 2027, by spent_on."""
    first, last = "0000-00-00", "9999-99-99"
    if year is not None:
        if not re.fullmatch(r"[0-9]{4}", year) or not 1 <= int(year) < 9999:
            raise Refused(400, "year must be the year the financial year starts, such as 2026")
        first = date(int(year), 4, 1).isoformat()
        last = date(int(year) + 1, 3, 31).isoformat()
    rows = db.execute(
        "SELECT claims.*, members.name FROM claims JOIN members ON members.id = member_id"
        " WHERE spent_on BETWEEN ? AND ? ORDER BY submitted_at, claims.id", (first, last))
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(COLUMNS)
    for row in rows:
        writer.writerow([row["id"], _safe(row["name"]), _safe(row["category"]), row["spent_on"],
                         pounds(row["amount"]), row["status"], row["paid_on"] or "",
                         _safe(row["reference"] or "")])
    return out.getvalue()
