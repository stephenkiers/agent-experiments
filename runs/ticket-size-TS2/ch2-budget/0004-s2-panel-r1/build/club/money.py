"""Money as whole pence: reading what a person typed and writing it back for a mail."""

from __future__ import annotations

import re

from .refusals import bad_request

LARGEST_PENCE = 100_000_000  # one million pounds: anything bigger is a slip of the finger

_AMOUNT = re.compile(r"(\d{1,3}(?:,\d{3})+|\d+)?(\.\d{0,2})?", re.ASCII)


def read_amount(value: object, symbol: str) -> int:
    """Pence from a number, or from text such as "12", "12.50", "£1,200" or ".50"."""
    if value is None:
        raise bad_request("Please give the amount.", "amount_required")
    if isinstance(value, bool) or not isinstance(value, (str, int, float)):
        raise _unreadable()
    pence = _pence(str(value).strip().removeprefix(symbol).removeprefix("£").strip())
    if pence <= 0:
        raise bad_request("The amount must be more than nothing.", "amount_bad")
    if pence > LARGEST_PENCE:
        raise bad_request("That amount is too large. Please check it.", "amount_bad")
    return pence


def _pence(text: str) -> int:
    found = _AMOUNT.fullmatch(text)
    if not found or not any(character.isdigit() for character in text) or len(text) > 20:
        raise _unreadable()
    whole = (found.group(1) or "0").replace(",", "")
    fraction = (found.group(2) or ".")[1:].ljust(2, "0")
    return int(whole) * 100 + int(fraction)


def _unreadable():
    return bad_request("The amount must be money, such as 12 or 12.50, with no more than two "
                       "figures after the point.", "amount_bad")


def money_text(pence: int, symbol: str) -> str:
    return f"{symbol}{pence // 100:,}.{pence % 100:02d}"
