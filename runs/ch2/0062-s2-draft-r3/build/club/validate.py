"""Checks on values sent by callers."""
from .errors import Refused

MAX_TEXT = 200


def text(value, label, required=True):
    """A single line of text, trimmed."""
    if value is None and not required:
        return ""
    if not isinstance(value, str):
        raise Refused(f"Please give {label} as text.")
    cleaned = " ".join("".join(c if c.isprintable() else " " for c in value).split())
    if required and not cleaned:
        raise Refused(f"Please give {label}.")
    if len(cleaned) > MAX_TEXT:
        raise Refused(f"That is too long for {label}.")
    return cleaned


def whole_number(value, label, lowest=1, highest=10**9):
    if isinstance(value, bool) or not isinstance(value, int) or not lowest <= value <= highest:
        raise Refused(f"Please give {label} as a whole number from {lowest} to {highest}.")
    return value
