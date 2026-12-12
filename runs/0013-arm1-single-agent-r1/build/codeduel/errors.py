"""Errors that the HTTP layer turns into JSON error responses: {"error": "<message>"}."""


class ApiError(Exception):
    status = 400


class BadRequest(ApiError):
    status = 400


class Unauthorized(ApiError):
    status = 401


class Forbidden(ApiError):
    status = 403


class NotFound(ApiError):
    status = 404


class Conflict(ApiError):
    status = 409
