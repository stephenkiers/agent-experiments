"""Checks on values that arrive in request bodies."""

from .errors import Refused


def clean_text(value, name, limit, required=True, multiline=False):
    if not isinstance(value, str):
        raise Refused(400, f"{name} must be text.")
    # Single-line values end up in email subjects, so newlines must not survive.
    value = value.strip() if multiline else " ".join(value.split())
    if required and not value:
        raise Refused(400, f"{name} must not be empty.")
    if len(value) > limit:
        raise Refused(400, f"{name} is too long (at most {limit} characters).")
    return value


def whole_number(value, name, low, high):
    if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
        raise Refused(400, f"{name} must be a whole number from {low} to {high}.")
    return value


def boolean(value, name):
    if not isinstance(value, bool):
        raise Refused(400, f"{name} must be true or false.")
    return value


def email_address(value):
    value = clean_text(value, "email", 254).lower()
    local, at, domain = value.partition("@")
    if not (local and at and domain) or "@" in domain or " " in value or "," in value:
        raise Refused(400, "That does not look like an email address.")
    return value
