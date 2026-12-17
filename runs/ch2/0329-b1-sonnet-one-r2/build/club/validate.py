"""Checks on values that come from outside."""
import unicodedata

from .errors import invalid


def normalise_email(value):
    """The address without any spaces, or None if it isn't an address."""
    if not isinstance(value, str):
        return None
    address = "".join(value.split())
    local, _, domain = address.partition("@")
    if not local or not domain or "@" in domain or len(address) > 254 or not address.isprintable():
        return None
    return address


def email_key(address):
    """What two addresses are compared by: case and spaces don't count."""
    return "".join(address.split()).casefold()


def email(value):
    address = normalise_email(value)
    if address is None:
        raise invalid("That is not an email address.")
    return address


def line(value, what, required=True, limit=200):
    """A single line of text, trimmed. Line breaks are not allowed."""
    if value is None and not required:
        return ""
    if not isinstance(value, str):
        raise invalid(f"The {what} must be text.")
    value = value.strip()
    if required and not value:
        raise invalid(f"The {what} is missing.")
    if len(value) > limit:
        raise invalid(f"The {what} is too long.")
    if any(unicodedata.category(char) in ("Cc", "Cs", "Zl", "Zp") for char in value):
        raise invalid(f"The {what} must be a single line of plain text.")
    return value


def whole_number(value, what, lowest=1, highest=100_000):
    if type(value) is not int or not lowest <= value <= highest:
        raise invalid(f"{what} must be a whole number of at least {lowest}.")
    return value


def flag(value, what):
    if type(value) is not bool:
        raise invalid(f"{what} must be true or false.")
    return value
