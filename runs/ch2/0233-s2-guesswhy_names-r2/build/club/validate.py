"""Small helpers for checking what a caller sent."""

from .errors import bad_input


def is_whole(value):
    return isinstance(value, int) and not isinstance(value, bool)


def text(body, key, required=True, what=None):
    """A non-empty string field. Returns None if absent and not required."""
    what = what or "The " + key.replace("_", " ")
    value = body.get(key)
    if value is None:
        if required:
            raise bad_input("%s must be given." % what)
        return None
    if not isinstance(value, str) or not value.strip():
        raise bad_input("%s must be some text that is not empty." % what)
    return value.strip()


def optional_text(body, key, what):
    """A string that may be empty (such as a phone number)."""
    value = body.get(key)
    if value is None:
        return None
    if not isinstance(value, str):
        raise bad_input("%s must be text." % what)
    return value.strip()


def whole(body, key, what, minimum=None):
    value = body.get(key)
    if not is_whole(value) or (minimum is not None and value < minimum):
        raise bad_input("%s must be a whole number%s." % (
            what, " of at least %d" % minimum if minimum is not None else ""))
    return value


def email(value, what="The email address"):
    if not isinstance(value, str) or value.count("@") != 1 or " " in value.strip() \
            or not all(value.strip().split("@")):
        raise bad_input("%s must be a valid email address." % what)
    return value.strip()


def boolean(body, key, what):
    value = body.get(key)
    if value is None:
        return None
    if not isinstance(value, bool):
        raise bad_input("%s must be true or false." % what)
    return value
