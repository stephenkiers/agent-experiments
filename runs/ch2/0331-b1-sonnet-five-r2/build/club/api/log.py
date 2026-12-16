from .. import actionlog
from ..web import ORGANISER


def register(app):
    app.router.add("GET", "/log", lambda request: {"log": actionlog.entries(request.db)}, ORGANISER)
