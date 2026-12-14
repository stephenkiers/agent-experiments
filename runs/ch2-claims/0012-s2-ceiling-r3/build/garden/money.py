"""Money is held as a whole number of pence, never as a float."""

import re

# "7", "12.5", "£12.50", " 3.20 ". No commas, no third decimal.
_AMOUNT = re.compile(r"\s*£?\s*([0-9]{1,9})(?:\.([0-9]{1,2}))?\s*")


def parse(text):
    """Pence for what a person typed, or None if it is not an amount."""
    if not isinstance(text, str):
        return None
    match = _AMOUNT.fullmatch(text)
    if not match:
        return None
    pounds, pence = match.groups()
    return int(pounds) * 100 + int((pence or "").ljust(2, "0"))


def show(pence):
    return f"{pence // 100}.{pence % 100:02d}"


def pounds(pence):
    return "£" + show(pence)
