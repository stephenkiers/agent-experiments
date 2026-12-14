"""The one way a call is turned down."""


class Refusal(Exception):
    """Raised anywhere to refuse a call.

    `reason` is a sentence that can be shown to a member. `field` names the
    input at fault, when one is. Nothing the call changed is kept.
    """

    def __init__(self, reason, field=None, status=400, **extra):
        super().__init__(reason)
        self.status = status
        self.body = {"reason": reason, **extra}
        if field:
            self.body["field"] = field
