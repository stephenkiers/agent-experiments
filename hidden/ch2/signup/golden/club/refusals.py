"""A refusal: something the club will not do, told in a plain sentence (E6)."""

from __future__ import annotations


class Refusal(Exception):
    """Raised by the club's rules; the web layer turns it into a 4xx reply.

    `message` is what a member reads. `code` is a short name kept only for the E6 reversal.
    """

    def __init__(self, status: int, message: str, code: str):
        super().__init__(message)
        self.status = status
        self.message = message
        self.code = code


def not_found(what: str = "trip") -> Refusal:
    return Refusal(404, f"We could not find that {what}.", f"{what}_not_found")


def organisers_only() -> Refusal:
    return Refusal(403, "Only an organiser can do that.", "organiser_only")


def please_log_in() -> Refusal:
    return Refusal(401, "Please log in again to carry on.", "not_logged_in")


def bad_request(message: str, code: str = "bad_request") -> Refusal:
    return Refusal(400, message, code)
