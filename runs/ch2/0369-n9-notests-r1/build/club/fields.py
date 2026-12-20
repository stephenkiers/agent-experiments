"""Checks the values that arrive in request bodies."""
from .clock import format_time, parse_time
from .errors import bad_input
from .members import clean_email, valid_email


def text(body, name, label, limit=200, required=True, lines=False):
    value = body.get(name)
    if value is None:
        value = ""
    if not isinstance(value, str):
        raise bad_input("The %s must be written as text." % label)
    try:
        value.encode("utf-8")
    except UnicodeEncodeError:
        raise bad_input("The %s contains characters we can't read." % label) from None
    value = value.strip() if lines else " ".join(value.split())
    if required and not value:
        raise bad_input("Please give the %s." % label)
    if len(value) > limit:
        raise bad_input("The %s is too long." % label)
    return value


def email(body):
    value = clean_email(text(body, "email", "email address", limit=300))
    if not valid_email(value):
        raise bad_input("That doesn't look like an email address.")
    return value


def boolean(body, name):
    value = body.get(name, False)
    if not isinstance(value, bool):
        raise bad_input("The %s setting must be true or false." % name)
    return value


def member_id(value):
    if type(value) is not int or not 0 < value < 2 ** 62:
        raise bad_input("The member number isn't valid.")
    return value


def guest_name(body):
    if body.get("guest_name") is None:
        return None
    return text(body, "guest_name", "guest's name", limit=100)


def start_time(body):
    try:
        return format_time(parse_time(body["starts_at"]))
    except (KeyError, TypeError, AttributeError, ValueError, OverflowError):
        raise bad_input("Please give the start as a date and time, "
                        "like 2027-05-01T08:00:00Z.") from None


def trip(body, partial=False):
    """The trip fields present in `body`; all the required ones unless partial."""
    result = {}
    if not partial or "title" in body:
        result["title"] = text(body, "title", "title of the trip")
    if "description" in body:
        result["description"] = text(body, "description", "description", limit=5000,
                                     required=False, lines=True)
    if "meeting_point" in body:
        if not isinstance(body["meeting_point"], str):
            raise bad_input("The meeting point must be written as text.")
        result["meeting_point"] = text(body, "meeting_point", "meeting point", required=False)
    if not partial or "starts_at" in body:
        result["starts_at"] = start_time(body)
    if not partial or "places" in body:
        places = body.get("places")
        if type(places) is not int or not 1 <= places <= 10000:
            raise bad_input("A trip needs a whole number of places, at least one.")
        result["places"] = places
    if "reserve_limit" in body:
        limit = body["reserve_limit"]
        if limit is not None and (type(limit) is not int or not 0 <= limit < 2 ** 62):
            raise bad_input("The waiting list limit must be a whole number, 0 or more, "
                            "or null for no limit.")
        result["reserve_limit"] = limit
    if partial and "contacts" in body:
        if not isinstance(body["contacts"], list):
            raise bad_input("The contacts must be a list of organisers.")
        result["contacts"] = [member_id(value) for value in body["contacts"]]
    return result


def member(body, partial=False):
    result = {}
    if not partial or "email" in body:
        result["email"] = email(body)
    if not partial or "name" in body:
        result["name"] = text(body, "name", "member's name")
    if not partial or "phone" in body:
        result["phone"] = text(body, "phone", "phone number", limit=50, required=False)
    if not partial or "organiser" in body:
        result["organiser"] = boolean(body, "organiser")
    return result
