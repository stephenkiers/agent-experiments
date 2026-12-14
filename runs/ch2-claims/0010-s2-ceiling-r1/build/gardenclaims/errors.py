"""Refusals: the one way a request is turned down."""


class Refusal(Exception):
    """A request we will not carry out.

    `reason` is a plain sentence a member could be shown. `field` names the input
    at fault, when exactly one is.
    """

    def __init__(self, status, reason, field=None, **extra):
        super().__init__(reason)
        self.status = status
        self.body = {"reason": reason, **extra}
        if field:
            self.body["field"] = field


def invalid(field, reason):
    return Refusal(400, reason, field)


def forbidden(reason="You are not allowed to do that."):
    return Refusal(403, reason)


def conflict(reason, **extra):
    return Refusal(409, reason, **extra)
