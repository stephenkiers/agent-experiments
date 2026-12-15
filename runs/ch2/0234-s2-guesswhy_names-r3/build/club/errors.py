"""The one exception handlers use to refuse a request."""


class ApiError(Exception):
    """A refused request: HTTP status plus a plain sentence a member could read."""

    def __init__(self, status, message, field=None):
        super().__init__(message)
        self.status = status
        self.message = message
        self.field = field

    def body(self):
        body = {"message": self.message}
        if self.field:
            body["field"] = self.field
        return body
