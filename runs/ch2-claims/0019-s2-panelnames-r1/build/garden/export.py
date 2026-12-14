"""The spreadsheet for the treasurer and examiner."""
import csv
import io
import re

from . import claims, fields, members
from .errors import invalid

COLUMNS = ["number", "member", "category", "spent_on", "amount", "status", "paid_on", "reference"]


def _safe(value):
    """Stop a spreadsheet treating typed text as a formula."""
    if value and (value[0] in "\t\r" or value.lstrip().startswith(("=", "+", "-", "@"))):
        return "'" + value
    return value


def claims_csv(work, financial_year=None):
    """Every claim, or one April-to-March year of spending dates."""
    if financial_year is None:
        rows = claims.oldest_first(work)
    else:
        if not re.fullmatch(r"[0-9]{4}", financial_year) or financial_year == "9999":
            raise invalid("Give the year the financial year starts in, such as 2026.",
                          "financial_year")
        year = int(financial_year)
        rows = claims.oldest_first(work, "spent_on BETWEEN ? AND ?",
                                   (f"{year:04d}-04-01", f"{year + 1:04d}-03-31"))
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(COLUMNS)
    for claim in rows:
        writer.writerow([
            claim["id"], _safe(members.find(work, claim["member_id"])["name"]),
            _safe(claim["category"]), claim["spent_on"], fields.pounds(claim["amount"]),
            claim["status"], claim["paid_on"] or "", _safe(claim["reference"] or "")])
    return output.getvalue()
