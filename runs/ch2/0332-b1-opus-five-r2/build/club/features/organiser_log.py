"""``GET /log`` (organisers): the action log, oldest first.

``{"log": [{"at", "by", "action", "member", "trip_id"}, ...]}``; see
club/actionlog.py for what each field holds.
"""

from .. import actionlog


def setup(app):
    @app.router.route("GET", "/log")
    def read_log(ctx):
        with app.store.read() as state:
            ctx.organiser(state)
            return {"log": actionlog.entries(state)}
