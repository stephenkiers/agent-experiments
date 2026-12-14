"""The spreadsheet for the accounts."""

import csv
import io
import re
from datetime import date

from . import fields
from .errors import Refused

COLUMNS = ["number", "member", "category", "spent_on", "amount", "status", "paid_on",
           "reference"]


def _safe(value):
    """Stop a spreadsheet reading typed-in text as a formula."""
    return "'" + value if value.startswith(("=", "+", "-", "@", "\t", "\r")) else value


def claims_csv(app, request):
    """Every claim, oldest first. ?year=2026 limits it to 1 April 2026 - 31 March 2027
    by the date the money was spent."""
    request.require_reader()
    first, last = date.min, date.max
    year = request.query.get("year")
    if year is not None:
        if not re.fullmatch(r"[0-9]{4}", year) or not 1 <= int(year) < 9999:
            raise Refused(400, "year must look like 2026")
        first, last = date(int(year), 4, 1), date(int(year) + 1, 3, 31)

    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(COLUMNS)
    rows = app.db.execute(
        "SELECT claims.*, members.name FROM claims JOIN members ON members.id = claims.member_id"
        " WHERE spent_on BETWEEN ? AND ? ORDER BY claims.id",
        (first.isoformat(), last.isoformat()))
    for row in rows:
        writer.writerow([row["id"], _safe(row["name"]), _safe(row["category"]), row["spent_on"],
                         fields.pounds(row["pence"]), row["status"], row["paid_on"] or "",
                         _safe(row["reference"] or "")])
    return 200, out.getvalue()
