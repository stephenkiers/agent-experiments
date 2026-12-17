from .. import transfer
from ..web import ORGANISER


def register(app):
    app.router.add("GET", "/export", lambda request: transfer.export(request.db), ORGANISER)
