"""Players and the names they pick."""
import unicodedata
from collections import namedtuple

Player = namedtuple("Player", "id name")
MAX_NAME_LENGTH = 20

# Controls, lone surrogates and line or paragraph separators.
_BANNED_CATEGORIES = ("Cc", "Cs", "Zl", "Zp")
# Text-direction controls, which can scramble the text around a name.
_DIRECTION_CONTROLS = frozenset(
    map(chr, [*range(0x202A, 0x202F), *range(0x2066, 0x206A)]))


class InvalidName(ValueError):
    """A name that cannot be used. The message is shown to children."""


def parse_name(raw):
    """Turn any decoded JSON value into a trimmed player name."""
    if isinstance(raw, str):
        name = raw.strip()
        if 0 < len(name) <= MAX_NAME_LENGTH and _is_readable(name):
            return name
    raise InvalidName(
        "Pick a name with 1 to %d characters." % MAX_NAME_LENGTH)


def _is_readable(name):
    visible = False
    for char in name:
        category = unicodedata.category(char)
        if category in _BANNED_CATEGORIES or char in _DIRECTION_CONTROLS:
            return False
        # Letters, numbers, punctuation and symbols (which include emoji).
        visible = visible or category[0] in "LNPS"
    return visible
