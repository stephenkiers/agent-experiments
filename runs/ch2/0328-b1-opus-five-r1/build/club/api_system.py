"""Endpoints about the service itself: health and failed mail."""

from .auth import ORGANISER


def register(router):
    @router.route("GET", "/health")
    def health(app, req):
        return {"ok": True}

    @router.route("GET", "/mail/failures", auth=ORGANISER)
    def mail_failures(app, req):
        with app.store.read() as state:
            return {"failures": app.mailer.failures(state)}
