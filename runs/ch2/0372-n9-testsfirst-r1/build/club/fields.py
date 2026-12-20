"""Reading and checking what a request sent."""
from . import clock
from .errors import Refused


def text(body, name, label, required=True, default=""):
    value = body.get(name, default)
    if not isinstance(value, str) or (required and not value.strip()):
        raise Refused(400, f"Please give {label}.")
    return value.strip()


def line(body, name, label, required=True):
    """Text that must stay on one line, such as a name or a title."""
    return " ".join(text(body, name, label, required).split())


def flag(body, name, default=False):
    value = body.get(name, default)
    if type(value) is not bool:
        raise Refused(400, f"The value of {name} must be true or false.")
    return value


def places(body):
    value = body.get("places")
    if type(value) is not int or not 1 <= value <= 100000:
        raise Refused(400, "A trip needs a whole number of places, at least one.")
    return value


def reserve_limit(body):
    value = body.get("reserve_limit")
    if value is None:
        return None
    if type(value) is not int or value < 0:
        raise Refused(400, "The waiting list limit must be a whole number, 0 or more, "
                           "or null for no limit.")
    return min(value, 2**62)   # the database holds no larger number


def future_time(value, now):
    try:
        when = clock.parse(value)
    except (ValueError, AttributeError, OverflowError):
        raise Refused(400, "Please give the start as a date and time, like 2027-05-01T08:00:00Z.")
    if when <= now:
        raise Refused(400, "The start of a trip must be in the future.")
    return clock.stamp(when)


def email_key(address):
    """Addresses are the same if they differ only in case and spaces."""
    return "".join(address.split()).lower()


def email(body):
    address = "".join(text(body, "email", "an email address").split())
    name, at, domain = address.partition("@")
    if not (name and at and domain) or "@" in domain or len(address) > 254:
        raise Refused(400, "That doesn't look like an email address.")
    return address
