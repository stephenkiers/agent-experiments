"""Taking everything out of the service.

    GET /export   organiser   the whole club as one JSON file, see transfer.py

A new server starts from that file with ``IMPORT_FILE``.
"""

from . import transfer
from .auth import ORGANISER


def register(router):
    @router.route("GET", "/export", auth=ORGANISER)
    def export(app, req):
        with app.store.read() as state:
            return transfer.export(state)
