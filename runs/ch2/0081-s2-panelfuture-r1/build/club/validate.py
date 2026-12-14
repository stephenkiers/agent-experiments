"""Checking what people send us."""
from . import clock
from .errors import Refused


def bad(message):
    return Refused(message, 400)


def text(value, what, longest=100, required=True):
    if not isinstance(value, str):
        raise bad(f"{what} must be text.")
    value = " ".join(value.split())  # also removes line breaks, which must not reach a subject
    if required and not value:
        raise bad(f"{what} is needed.")
    if len(value) > longest or not value.isprintable():
        raise bad(f"{what} is too long or has characters that cannot be used.")
    return value


def address(value):
    """Spaces and capitals don't tell two addresses apart. Returns the address without spaces."""
    if not isinstance(value, str):
        raise bad("An email address is needed.")
    value = "".join(value.split())
    name, _, domain = value.partition("@")
    if not name or not domain or "@" in domain or len(value) > 254 or not value.isprintable():
        raise bad("That is not an email address.")
    return value


def flag(value, what):
    if not isinstance(value, bool):
        raise bad(f"{what} must be true or false.")
    return value


def number(value, what, lowest=1):
    if type(value) is not int or not lowest <= value <= 1_000_000:
        raise bad(f"{what} must be a whole number, at least {lowest}.")
    return value


def future_time(value, now):
    try:
        moment = clock.parse(value)
    except (ValueError, OverflowError):
        raise bad("starts_at must be a time such as 2027-05-01T08:00:00Z.")
    if not now < moment or moment.year > 9000:
        raise bad("starts_at must be in the future.")
    return clock.text(moment)


def guests(body, most):
    """The guests asked for, or None if the request says nothing about guests."""
    if "guest_names" in body:
        names = body["guest_names"]
        if not isinstance(names, list):
            raise bad("guest_names must be a list.")
    elif "guest_name" in body:
        names = [body["guest_name"]]
    else:
        return None
    cleaned = [text(n, "The guest's name", required=False) for n in names if n is not None]
    cleaned = [n for n in cleaned if n]
    if len(cleaned) > most:
        raise bad(f"Each member may bring at most {most} guest(s).")
    return cleaned
