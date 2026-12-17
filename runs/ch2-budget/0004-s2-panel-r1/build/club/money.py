"""Money is kept as whole pence. This reads what a person typed and writes what a member reads."""

from __future__ import annotations

import re
from decimal import Decimal

from .refusals import bad_request

LARGEST_PENCE = 100_000_00
# "12", "12.5", "12.50", ".50" and "1,250.00"
_TYPED = re.compile(r"(\d{1,3}(,\d{3})+|\d+)(\.\d{0,2})?|\.\d{1,2}")


def read_amount(value: object, symbol: str) -> int:
    """An amount as a string or a JSON number, in pence. Refuses rather than guesses."""
    if value is None or value == "":
        raise bad_request("Please give the amount.", "amount_required")
    if isinstance(value, str):
        text = value.strip()
        if symbol and text.startswith(symbol):
            text = text[len(symbol):].strip()
    elif isinstance(value, (int, float)) and not isinstance(value, bool):
        text = format(Decimal(repr(value)), "f")  # repr gives 12.5, not 12.4999999...
    else:
        text = ""
    if not _TYPED.fullmatch(text):
        raise bad_request("The amount must be money such as 12.50, above zero and with no fractions "
                          "of a penny.", "amount_bad")
    pence = int(Decimal(text.replace(",", "")) * 100)
    if pence <= 0:
        raise bad_request("The amount must be more than zero.", "amount_bad")
    if pence > LARGEST_PENCE:
        raise bad_request("That amount is too large to be a trip cost.", "amount_too_large")
    return pence


def money_text(pence: int, symbol: str) -> str:
    return f"{symbol}{pence // 100:,}.{pence % 100:02d}"
