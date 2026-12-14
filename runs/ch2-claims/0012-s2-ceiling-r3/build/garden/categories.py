"""Claim categories, read from categories.txt when the server starts."""

from .errors import Refusal

STARTING_LIST = [
    "seeds and plants", "tools", "hall hire", "refreshments", "printing", "travel", "other",
]
DEFAULT = "other"
MILEAGE_DEFAULT = "travel"


def load(path):
    try:
        lines = path.read_text(encoding="utf-8-sig").splitlines()
    except FileNotFoundError:
        return list(STARTING_LIST)
    return list(dict.fromkeys(line.strip() for line in lines if line.strip()))


def choose(known, value, is_mileage):
    """The category to record for what was sent (which may be nothing)."""
    if value is None or (isinstance(value, str) and not value.strip()):
        return MILEAGE_DEFAULT if is_mileage else DEFAULT
    if isinstance(value, str):
        for category in known:
            if category.casefold() == value.strip().casefold():
                return category
    raise Refusal("Please choose a category from the list.", "category")


def listing(app, request):
    return 200, {"categories": app.categories}
