"""Money as whole pence: reading what a person typed, and writing it back for a mail."""

from __future__ import annotations

import re
from decimal import Decimal

from .refusals import Refusal, bad_request

LARGEST_PENCE = 100_000_000  # a million pounds: anything bigger is a slip of the finger
_TYPED = re.compile(r"(\d+|\d{1,3}(,\d{3})+)(\.\d{0,2})?|\.\d{1,2}")


def read_amount(value: object, symbol: str) -> int:
    """'12.50', '£1,200', 12.5 or 12 as pence. Refuses anything unclear, zero or below."""
    if value is None:
        raise bad_request("Please give the amount.", "amount_required")
    if isinstance(value, str):
        text = value.strip()
        if symbol and text.startswith(symbol):
            text = text[len(symbol):].strip()
        if not _TYPED.fullmatch(text):
            raise _unclear()
        amount = Decimal(text.replace(",", ""))
    elif isinstance(value, (int, float)) and not isinstance(value, bool):
        amount = Decimal(str(value))
        if not amount.is_finite():
            raise _unclear()
    else:
        raise _unclear()
    if amount <= 0:
        raise bad_request("The amount must be more than zero.", "amount_bad")
    if amount * 100 > LARGEST_PENCE:
        raise bad_request("That amount is too large.", "amount_bad")
    pence = amount * 100
    if pence != int(pence):
        raise _unclear()
    return int(pence)


def money_text(pence: int, symbol: str) -> str:
    return f"{symbol}{pence // 100:,}.{pence % 100:02d}"


def _unclear() -> Refusal:
    return bad_request("Please write the amount as pounds and pence, such as 12.50.", "amount_bad")
