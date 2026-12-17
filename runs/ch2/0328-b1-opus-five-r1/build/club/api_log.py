"""The organisers' action log.

    GET /log   organiser   {"log": [{"at", "by", "action", "member", "trip_id"}]}, oldest first

Optional filters: ``?member_id=7`` (entries by or about that member) and
``?trip_id=2``.  See actionlog.py for what is recorded.
"""

from . import actionlog, validate
from .auth import ORGANISER


def register(router):
    @router.route("GET", "/log", auth=ORGANISER)
    def read_log(app, req):
        member_id = validate.query_id(req.query, "member_id")
        trip_id = validate.query_id(req.query, "trip_id")
        with app.store.read() as state:
            return {"log": actionlog.entries(state, member_id=member_id, trip_id=trip_id)}
