"""Password rules and hashing. Passwords themselves are never stored."""

import hashlib
import hmac
import secrets

MIN_LENGTH = 4
ITERATIONS = 600_000


class InvalidPassword(ValueError):
    """The password cannot be used. The message is shown to the player."""


def _digest(password, salt, iterations):
    # JSON can carry lone surrogates, which strict UTF-8 refuses to encode.
    data = password.encode("utf-8", "surrogatepass")
    return hashlib.pbkdf2_hmac("sha256", data, salt, iterations)


def protect(password):
    """Return what to store for a new password."""
    if not isinstance(password, str) or len(password) < MIN_LENGTH:
        raise InvalidPassword(f"Pick a password with at least {MIN_LENGTH} characters.")
    salt = secrets.token_bytes(16)
    return {
        "salt": salt.hex(),
        "hash": _digest(password, salt, ITERATIONS).hex(),
        "iterations": ITERATIONS,
    }


def matches(password, stored):
    if not isinstance(password, str):
        return False
    digest = _digest(password, bytes.fromhex(stored["salt"]), stored["iterations"])
    return hmac.compare_digest(digest.hex(), stored["hash"])
