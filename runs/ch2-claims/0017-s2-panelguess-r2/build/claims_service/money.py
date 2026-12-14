"""Money is held as a whole number of pence and written as pounds, e.g. "12.50"."""

import re

from .errors import bad_request

# A leading £, surrounding spaces and nought to two decimals. No commas.
_AMOUNT = re.compile(r"£?\s*([0-9]{1,9})(?:\.([0-9]{1,2}))?")


def parse(value, field, allow_zero=False):
    match = _AMOUNT.fullmatch(value.strip()) if isinstance(value, str) else None
    if not match:
        raise bad_request(
            f'{field} must be pounds written as text, like "12.50", '
            "with no commas and at most two decimal places."
        )
    pounds, pence = match.groups()
    total = int(pounds) * 100 + int((pence or "").ljust(2, "0"))
    if total == 0 and not allow_zero:
        raise bad_request(f"{field} must be more than zero.")
    return total


def show(pence):
    return f"{pence // 100}.{pence % 100:02d}"
