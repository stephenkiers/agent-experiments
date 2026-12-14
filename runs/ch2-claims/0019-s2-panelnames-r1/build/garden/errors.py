"""A refused request. `reason` is shown to members, so write it in plain English."""


class Refused(Exception):
    def __init__(self, status, reason, field=None, **extra):
        super().__init__(reason)
        self.status = status
        self.body = {"reason": reason, **extra}
        if field:
            self.body["field"] = field


def invalid(reason, field=None):
    return Refused(400, reason, field)


def forbidden(reason):
    return Refused(403, reason)


def not_found(reason):
    return Refused(404, reason)


def conflict(reason, field=None, **extra):
    return Refused(409, reason, field, **extra)
