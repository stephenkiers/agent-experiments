"""Checks on values that arrive from outside."""
from .errors import invalid


def text(value, field, required=True, limit=200):
    """A single line of text, trimmed. Line breaks are refused: these go into emails."""
    if value is None and not required:
        return ""
    if not isinstance(value, str):
        raise invalid("%s must be text." % field)
    value = value.strip()
    if required and not value:
        raise invalid("%s is needed." % field)
    if len(value) > limit or not value.isprintable():
        raise invalid("%s is too long or has characters that are not allowed." % field)
    return value


def clean_email(value):
    """The address without any spaces, or None if it does not look like one."""
    if not isinstance(value, str):
        return None
    value = "".join(value.split())
    local, at, domain = value.partition("@")
    if not (local and at and domain) or "@" in domain or len(value) > 254:
        return None
    if not value.isprintable() or any(c in value for c in ',;<>"'):
        return None
    return value


def email(value):
    cleaned = clean_email(value)
    if cleaned is None:
        raise invalid("A valid email address is needed.")
    return cleaned


def email_key(address):
    """Addresses are compared ignoring case and spaces."""
    return "".join(address.split()).lower()


def integer(value, field, minimum=1, maximum=10**9):
    if type(value) is not int or not minimum <= value <= maximum:
        raise invalid("%s must be a whole number from %d to %d." % (field, minimum, maximum))
    return value


def boolean(value, field):
    if type(value) is not bool:
        raise invalid("%s must be true or false." % field)
    return value
