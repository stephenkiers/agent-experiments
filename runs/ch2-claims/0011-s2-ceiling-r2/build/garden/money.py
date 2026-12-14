"""Money is held as whole pence. Nothing is ever rounded."""

import re

_AMOUNT = re.compile(r"£?\s*([0-9]{1,9})(?:\.([0-9]{1,2}))?")


def parse(value):
    """Pence for an amount as people write it, or None if it is not one."""
    if not isinstance(value, str):
        return None
    match = _AMOUNT.fullmatch(value.strip())
    if not match:
        return None
    pounds, pence = match.groups()
    return int(pounds) * 100 + int((pence or "").ljust(2, "0"))


def show(pence):
    """1250 -> "12.50"."""
    return f"{pence // 100}.{pence % 100:02d}"
