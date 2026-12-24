"""Money: whole pence as integers everywhere inside the club, pounds and pence only at the edge.

A member types an amount as people do: an optional currency sign, a point or a comma before the
pence, at most two figures of pence. Anything finer is refused, never rounded.
"""

from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation
from fractions import Fraction


_TYPED = re.compile(r"(?:[£€$]\s*)?(\d+)(?:[.,](\d{1,2}))?")


class BadAmount(ValueError):
    """The text is not an amount; the message says what is wanted, in plain words."""


def parse_amount(value: object) -> int:
    """Pence for what a member typed: '12.50', '£12.50', '12,5', '12' or a plain number."""
    if isinstance(value, bool) or not isinstance(value, (str, int, float)):
        raise BadAmount("Please give the amount as pounds and pence, such as 12.50.")
    text = str(value).strip()
    found = _TYPED.fullmatch(text)
    if not found:
        raise BadAmount("The amount must be pounds and pence such as 12.50, with at most two figures "
                        "after the point.")
    pounds, pence = found.group(1), (found.group(2) or "").ljust(2, "0")
    return int(pounds) * 100 + int(pence or 0)


def show_amount(pence: int, symbol: str) -> str:
    """12.50 with the club's currency sign in front, for people to read."""
    sign = "-" if pence < 0 else ""
    return f"{sign}{symbol}{abs(pence) // 100}.{abs(pence) % 100:02d}"


def round_half_down(value: Fraction | int) -> int:
    """The nearest whole penny; an exact half penny is rounded down."""
    value = Fraction(value)
    whole = value.numerator // value.denominator
    return whole + 1 if value - whole > Fraction(1, 2) else whole


def percent_of(pence: int, percent: int | Fraction) -> int:
    """A percentage of an amount, in whole pence."""
    return round_half_down(Fraction(pence) * Fraction(percent) / 100)


def convert(foreign_pence: int, rate: Fraction) -> int:
    """What an amount in another currency (in its hundredths) is worth in the club's pence."""
    return round_half_down(Fraction(foreign_pence) * rate)


_RATE = re.compile(r"\d+(?:\.\d+)?")


def parse_rate(value: object) -> tuple[Fraction, str]:
    """A rate as a number above 0 or as text such as '0.0091'; gives its value and the text to keep."""
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        raise BadAmount("The rate must be a number above 0, such as 0.0091.")
    if isinstance(value, str):
        text = value.strip()
    else:
        try:
            text = format(Decimal(repr(value)), "f")
        except InvalidOperation:
            raise BadAmount("The rate must be a number above 0, such as 0.0091.")
    if not _RATE.fullmatch(text):
        raise BadAmount("The rate must be a number above 0, such as 0.0091.")
    rate = Fraction(Decimal(text))
    if rate <= 0:
        raise BadAmount("The rate must be a number above 0, such as 0.0091.")
    return rate, text


def parse_currency(value: object) -> str:
    """Three letters such as KGS or hnl (taken as capitals)."""
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z]{3}", value.strip()):
        raise BadAmount("The currency must be three letters, such as KGS.")
    return value.strip().upper()


def show_foreign(hundredths: int) -> str:
    """An amount in another currency with two figures after the point: '1500.00'."""
    return f"{hundredths // 100}.{hundredths % 100:02d}"
