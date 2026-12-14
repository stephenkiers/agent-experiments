"""Refused requests. The reason is a sentence the screens can show to a member."""


class Refused(Exception):
    def __init__(self, status, reason, field=None, **extra):
        super().__init__(reason)
        self.status = status
        self.body = {"reason": reason, **extra}
        if field:
            self.body["field"] = field


def bad_input(reason, field=None):
    return Refused(400, reason, field)


def forbidden(reason):
    return Refused(403, reason)


def not_found(reason, field=None):
    return Refused(404, reason, field)


def conflict(reason, field=None, **extra):
    return Refused(409, reason, field, **extra)
