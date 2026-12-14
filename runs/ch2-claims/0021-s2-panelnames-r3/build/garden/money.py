"""Money is held as a whole number of pence and written as pounds, e.g. "12.50"."""

import re

_POUNDS = re.compile(r"([0-9]{1,12})(?:\.([0-9]{1,2}))?")


def parse_pounds(value):
    """Pence for a string such as "12", "12.5" or "12.50"; None if it is not one."""
    if not isinstance(value, str):
        return None
    match = _POUNDS.fullmatch(value.strip())
    if not match:
        return None
    pounds, pence = match.groups()
    return int(pounds) * 100 + int((pence or "").ljust(2, "0"))


def format_pounds(pence):
    return f"{pence // 100}.{pence % 100:02d}"
