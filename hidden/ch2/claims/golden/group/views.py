"""How claims are shown: one claim, the summary, and the spreadsheet export."""

from __future__ import annotations

import csv
import io
from datetime import date

from . import money, rules
from .reversals import reversed_is

KEPT_PRIVATE = ("order", "nudged")
EXPORT_COLUMNS = ("number", "member", "category", "spent_on", "amount", "status",
                  "paid_on", "reference")


def shown(claim: dict) -> dict:
    view = {k: v for k, v in claim.items() if k not in KEPT_PRIVATE}
    if reversed_is("C4"):
        view.pop("history", None)
    return view


def summary(claims: list[dict], today: date) -> dict:
    """C6: what the treasurer looks at first. Sums are done in pence, never in floats."""
    year_start = rules.financial_year_start(today).isoformat()

    def total(wanted) -> str:
        return money.pounds(sum(money.pence(c["amount"]) for c in claims if wanted(c)))

    return {
        "waiting": total(lambda c: c["status"] == "submitted"),
        "owed": total(lambda c: c["status"] == "approved"),
        "paid": total(lambda c: c["status"] == "paid" and (c.get("paid_on") or "9") >= year_start),
    }


def as_csv(claims: list[dict], names: dict) -> str:
    """S3: the columns of the treasurer's accounts spreadsheet, in her order."""
    out = io.StringIO()
    sheet = csv.writer(out, lineterminator="\n")
    sheet.writerow(EXPORT_COLUMNS)
    for c in claims:
        sheet.writerow([c["id"], names.get(c["member_id"], ""), c["category"], c["spent_on"],
                        c["amount"], c["status"], c.get("paid_on") or "", c.get("reference") or ""])
    return out.getvalue()
