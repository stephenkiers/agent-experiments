"""Helpers for building replies and reading request bodies."""
import json


def error(status, message):
    return status, {"error": message}


def read_object(body):
    """The body as a dict, or None if it is not a UTF-8 JSON object."""
    try:
        data = json.loads(body.decode("utf-8"))
    except (ValueError, RecursionError):
        return None
    return data if isinstance(data, dict) else None
