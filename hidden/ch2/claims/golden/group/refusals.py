"""A refusal: something the group will not do, said in a plain sentence (C3)."""

from __future__ import annotations

from .reversals import reversed_is


class Refusal(Exception):
    """Raised by the rules. The web layer turns it into a 4xx reply.

    `reason` is what a member reads. `field` names the input at fault, when there is one.
    `extra` holds any further facts for the reply. `code` exists only for the C3 reversal.
    """

    def __init__(self, status: int, reason: str, code: str, field: str | None = None,
                 extra: dict | None = None):
        super().__init__(reason)
        self.status = status
        self.reason = reason
        self.code = code
        self.field = field
        self.extra = extra or {}

    def body(self) -> dict:
        if reversed_is("C3"):
            return {"error": self.code, **self.extra}
        body = {"reason": self.reason, **self.extra}
        if self.field:
            body["field"] = self.field
        return body


def bad(field: str | None, reason: str, code: str = "bad_input") -> Refusal:
    return Refusal(400, reason, code, field)


def not_found(what: str = "claim") -> Refusal:
    return Refusal(404, f"We could not find that {what}.", f"{what}_not_found")


def treasurers_only() -> Refusal:
    return Refusal(403, "Only a treasurer can do that.", "treasurer_only")


def please_log_in() -> Refusal:
    return Refusal(401, "Please log in again to carry on.", "not_logged_in")


def too_late(reason: str) -> Refusal:
    return Refusal(409, reason, "wrong_state")
