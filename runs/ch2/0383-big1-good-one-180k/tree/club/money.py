"""Money: whole pence as integers everywhere inside the club, pounds and pence only at the edge.

A member types an amount as people do: an optional currency sign, a point or a comma before the
pence, at most two figures of pence. Anything finer is refused, never rounded.
"""

from __future__ import annotations

import re
from fractions import Fraction


_TYPED = re.compile(r"(?:[£€$]\s*)?(\d+)(?:[.,](\d{1,2}))?")
_PLAIN = re.compile(r"(\d+)(?:[.,](\d{1,2}))?")
_RATE = re.compile(r"\d+(?:\.\d+)?")


class BadAmount(ValueError):
    """The text is not an amount; the message says what is wanted, in plain words."""


def parse_amount(value: object, sign: bool = True) -> int:
    """Pence for what a member typed: '12.50', '£12.50', '12,5', '12' or a plain number.

    With `sign` false a currency sign is not accepted (for money that is not the club's)."""
    if isinstance(value, bool) or not isinstance(value, (str, int, float)):
        raise BadAmount("Please give the amount as pounds and pence, such as 12.50.")
    text = str(value).strip()
    found = (_TYPED if sign else _PLAIN).fullmatch(text)
    if not found:
        raise BadAmount("The amount must be pounds and pence such as 12.50, with at most two figures "
                        "after the point.")
    pounds, pence = found.group(1), (found.group(2) or "").ljust(2, "0")
    return int(pounds) * 100 + int(pence or 0)


def show_amount(pence: int, symbol: str) -> str:
    """12.50 with the club's currency sign in front, for people to read."""
    sign = "-" if pence < 0 else ""
    return f"{sign}{symbol}{abs(pence) // 100}.{abs(pence) % 100:02d}"


def round_half_down(value: Fraction) -> int:
    """The whole number nearest to `value`; an exact half goes down.

    This is how the club turns any amount worked out from another one (a conversion, a percentage,
    a price times a number) into whole pence."""
    top, bottom = value.numerator, value.denominator
    return -((bottom - 2 * top) // (2 * bottom))


def percent_of(pence: int, percent: int) -> int:
    return round_half_down(Fraction(pence * percent, 100))


def show_foreign(pence: int) -> str:
    """Whole units and hundredths as text with two figures after the point: '1500.00'."""
    return f"{pence // 100}.{pence % 100:02d}"


def parse_rate(value: object) -> str:
    """A rate (what one unit is worth in the club's money) as plain decimal text, above zero.

    A number or the same written as text; returns the text, such as '0.0091'."""
    if isinstance(value, bool) or not isinstance(value, (str, int, float)):
        raise BadAmount("The rate must be a number above zero, such as 0.0091.")
    if isinstance(value, float):
        if value != value or value in (float("inf"), float("-inf")):
            raise BadAmount("The rate must be a number above zero, such as 0.0091.")
        text = _plain_decimal(repr(value))
    else:
        text = str(value).strip()
    if not _RATE.fullmatch(text) or Fraction(text) <= 0:
        raise BadAmount("The rate must be a number above zero, such as 0.0091.")
    return text


def _plain_decimal(text: str) -> str:
    """Floats written without an exponent: 1e-05 becomes 0.00001."""
    from decimal import Decimal
    return format(Decimal(text), "f")


def convert(foreign_pence: int, rate: str) -> int:
    """Pence for an amount in another currency (given in hundredths of its unit) at a rate."""
    return round_half_down(Fraction(foreign_pence) * Fraction(rate))
