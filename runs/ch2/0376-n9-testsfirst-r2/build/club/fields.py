"""Checking what arrives in request bodies."""
from .errors import bad
from .settings import EMAIL


def text(body, name, required=False, limit=200):
    """A trimmed one-line string."""
    value = body.get(name, "")
    if not isinstance(value, str):
        raise bad(f"{name} must be text.")
    value = " ".join(value.split())
    if required and not value:
        raise bad(f"{name} is needed.")
    if len(value) > limit:
        raise bad(f"{name} is too long.")
    return value


def long_text(body, name, limit=5000):
    value = body.get(name, "")
    if not isinstance(value, str) or len(value) > limit:
        raise bad(f"{name} must be text of at most {limit} characters.")
    return value.strip()


def is_id(value):
    return type(value) is int and 0 < value < 2 ** 62


def flag(body, name, default=False):
    value = body.get(name, default)
    if type(value) is not bool:
        raise bad(f"{name} must be true or false.")
    return value


def clean_email(value):
    """(address to send to, key for comparing): case and spaces don't make a different person."""
    address = "".join(value.split()) if isinstance(value, str) else ""
    if not EMAIL.fullmatch(address) or len(address) > 254:
        raise bad("That doesn't look like an email address.")
    return address, address.lower()
