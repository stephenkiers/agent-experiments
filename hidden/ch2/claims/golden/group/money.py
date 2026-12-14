"""Money is kept as whole pence and written as pounds with two decimals."""

from __future__ import annotations

import re

from .refusals import bad
from .reversals import reversed_is

# E3: members type "£12.5" and "12". Take those. Never round a third decimal away.
FORGIVING = re.compile(r"^£?\s*(\d{1,9})(?:\.(\d{1,2}))?$")
STRICT = re.compile(r"^(\d{1,9})\.(\d{2})$")


def pence(written, field: str = "amount") -> int:
    if isinstance(written, bool) or not isinstance(written, (str, int)):
        raise bad(field, "Please write the amount in pounds and pence, like 12.50.", "bad_amount")
    found = (STRICT if reversed_is("E3") else FORGIVING).match(str(written).strip())
    if not found:
        raise bad(field, "Please write the amount in pounds and pence, like 12.50.", "bad_amount")
    return int(found[1]) * 100 + int((found[2] or "0").ljust(2, "0"))


def pounds(amount_pence: int) -> str:
    return f"{amount_pence // 100}.{amount_pence % 100:02d}"
