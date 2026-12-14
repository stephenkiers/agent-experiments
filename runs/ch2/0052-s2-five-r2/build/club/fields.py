"""Checks on values that arrive in request bodies."""
from .clock import fmt, parse
from .errors import ApiError


def text(value, name, required=True) -> str:
    if not isinstance(value, str) or (required and not value.strip()):
        raise ApiError(400, f"'{name}' must be text" + (" and not empty." if required else "."))
    return value.strip()


def boolean(value, name) -> bool:
    if not isinstance(value, bool):
        raise ApiError(400, f"'{name}' must be true or false.")
    return value


def whole_number(value, name, minimum=1) -> int:
    if type(value) is not int or not minimum <= value <= 1_000_000:
        raise ApiError(400, f"'{name}' must be a whole number, at least {minimum}.")
    return value


def future_time(value, name, now) -> str:
    try:
        moment = parse(text(value, name))
    except (ValueError, OverflowError):
        raise ApiError(400, f"'{name}' must be a time like 2027-05-01T08:00:00Z.") from None
    if moment <= now:
        raise ApiError(400, f"'{name}' must be in the future.")
    return fmt(moment)
