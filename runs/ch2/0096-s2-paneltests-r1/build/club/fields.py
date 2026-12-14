"""Checking the text people send."""

from .errors import Refused


def line(value, what, required=False, limit=200):
    """A single line of text, trimmed."""
    if value is None and not required:
        return ""
    if not isinstance(value, str):
        raise Refused(f"{what} must be text.", 400)
    value = " ".join(value.split())
    if required and not value:
        raise Refused(f"{what} is missing.", 400)
    if len(value) > limit:
        raise Refused(f"{what} is too long.", 400)
    return value


def text(value, what, limit=5000):
    """Text that may run over several lines."""
    if value is None:
        return ""
    if not isinstance(value, str) or len(value) > limit:
        raise Refused(f"{what} must be text of at most {limit} characters.", 400)
    return value.strip()


def email_key(address):
    """Addresses are the same if they differ only in case and spaces."""
    return "".join(address.split()).lower()


def email(value):
    """An address as it will be stored and written to."""
    address = "".join(value.split()) if isinstance(value, str) else ""
    local, at, domain = address.partition("@")
    if not (local and at and domain) or "@" in domain or len(address) > 254 \
            or any(c in ',;<>"' or not c.isprintable() for c in address):
        raise Refused("That is not an email address.", 400)
    return address
