"""Money is kept as whole pence: reading what a person typed, and writing it back for a mail."""

from __future__ import annotations

import re
from decimal import Decimal

from .refusals import bad_request

MOST_PENCE = 100_000_000  # £1,000,000: far beyond any trip, so a figure above it is a slip
_TYPED = re.compile(r"(\d+|\d{1,3}(,\d{3})+)(\.\d{0,2})?|\.\d{1,2}")


def read_amount(value: object, symbol: str) -> int:
    """Pence from 12, 12.5, "12.50", "£1,200" and the like. Anything doubtful is refused."""
    if isinstance(value, str):
        typed = value.strip().removeprefix(symbol.strip()).removeprefix("£").strip()
        if not _TYPED.fullmatch(typed):
            raise _bad_amount()
        pounds = Decimal(typed.replace(",", ""))
    elif isinstance(value, (int, float)) and not isinstance(value, bool):
        pounds = Decimal(repr(value))
    else:
        raise _bad_amount()
    if not pounds.is_finite() or pounds <= 0:
        raise _bad_amount()
    if pounds * 100 > MOST_PENCE:
        raise bad_request("That amount is too large to be a trip cost.", "amount_too_large")
    pence = pounds * 100
    if pence != int(pence):
        raise _bad_amount()
    return int(pence)


def write_amount(pence: int, symbol: str) -> str:
    return f"{symbol}{pence // 100:,}.{pence % 100:02d}"


def _bad_amount():
    return bad_request("Please give the amount as a sum of money above zero, such as 12.50.", "amount_bad")
