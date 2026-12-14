"""The one way to say no to a caller."""


class Refusal(Exception):
    """A request that is turned down, with a sentence the screens can show.

    `field` names the input at fault, when there is exactly one.
    """

    def __init__(self, status, reason, field=None, **extra):
        super().__init__(reason)
        self.status = status
        self.body = {"reason": reason, **extra}
        if field:
            self.body["field"] = field


def invalid(field, reason):
    return Refusal(400, reason, field)
