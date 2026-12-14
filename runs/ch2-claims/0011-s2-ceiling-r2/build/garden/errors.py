"""The one way the service says no."""


class Refusal(Exception):
    """A call that is turned down.

    `reason` is a plain sentence that can be shown to a member. `field` names
    the input at fault, when there is exactly one.
    """

    def __init__(self, reason, field=None, status=400, **extra):
        super().__init__(reason)
        self.status = status
        self.body = {"reason": reason, **extra}
        if field:
            self.body["field"] = field
