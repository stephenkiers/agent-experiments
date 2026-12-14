"""The CSV for the accounts, with the same columns as the treasurer's spreadsheet."""
import csv
import io
import re

from . import claims
from .common import Refused, format_money

COLUMNS = ["number", "member", "category", "spent_on", "amount", "status", "paid_on", "reference"]


def _safe(text):
    """Stops a spreadsheet treating typed-in text as a formula."""
    return "'" + text if text.startswith(("=", "+", "-", "@", "\t", "\r")) else text


def claims_csv(request):
    """Every claim, oldest first. ?year=2026 limits it to money spent in the
    financial year from 1 April 2026 to 31 March 2027."""
    request.require_reader_of_everything()
    rows = request.conn.execute(claims.SELECT + "ORDER BY claims.id").fetchall()
    year = request.query.get("year")
    if year is not None:
        if not re.fullmatch(r"[0-9]{4}", year):
            raise Refused(400, "'year' is the year the financial year starts in, such as 2026")
        first, last = f"{year}-04-01", f"{int(year) + 1:04d}-03-31"
        rows = [row for row in rows if first <= row["spent_on"] <= last]
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(COLUMNS)
    for row in rows:
        writer.writerow([row["id"], _safe(row["member_name"]), _safe(row["category"]),
                         row["spent_on"], format_money(row["amount"]), row["status"],
                         row["paid_on"] or "", _safe(row["reference"] or "")])
    return 200, out.getvalue()
