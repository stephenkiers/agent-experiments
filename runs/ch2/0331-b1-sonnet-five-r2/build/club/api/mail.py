from .. import mail
from ..web import ORGANISER


def register(app):
    app.router.add("GET", "/mail/failures",
                   lambda request: {"failures": mail.failures(request.db)}, ORGANISER)
