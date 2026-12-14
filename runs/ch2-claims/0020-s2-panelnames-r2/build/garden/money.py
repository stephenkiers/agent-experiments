"""Money is held as a whole number of pence, and written as pounds: "12.50"."""

import re

_POUNDS = re.compile(r"([0-9]{1,9})(?:\.([0-9]{1,2}))?")


def parse_pounds(value):
    """Pence, or None if `value` is not a string of pounds with at most two decimals."""
    match = _POUNDS.fullmatch(value) if isinstance(value, str) else None
    if not match:
        return None
    return int(match[1]) * 100 + int((match[2] or "").ljust(2, "0"))


def format_pounds(pence):
    return f"{pence // 100}.{pence % 100:02d}"
