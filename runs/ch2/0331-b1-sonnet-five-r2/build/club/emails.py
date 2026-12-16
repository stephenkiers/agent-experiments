"""Email addresses: what counts as one, and when two are the same."""
import re

_ADDRESS = re.compile(r"[^@\s,;<>]+@[^@\s,;<>]+")


def clean(address):
    """The address as we store and send it: without any spaces."""
    return "".join(address.split())


def key(address):
    """Addresses are compared ignoring case and spaces."""
    return clean(address).lower()


def is_valid(address):
    return isinstance(address, str) and _ADDRESS.fullmatch(clean(address)) is not None
