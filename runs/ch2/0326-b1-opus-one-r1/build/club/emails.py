"""Email address helpers. Addresses are compared ignoring case and spaces."""

import re

_SHAPE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def normalise_email(text):
    return re.sub(r"\s+", "", text or "").lower()


def looks_like_email(text):
    return bool(_SHAPE.match(text or ""))
