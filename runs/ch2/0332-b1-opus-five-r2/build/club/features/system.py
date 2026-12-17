"""Service-level endpoints.

* ``GET /health`` -> ``{"ok": true}`` once the server is ready.
* ``GET /mail/failures`` (organisers) -> mail that could not be sent, oldest
  first, without bodies so login links are not exposed.
"""


def setup(app):
    router = app.router

    @router.route("GET", "/health")
    def health(ctx):
        return {"ok": True}

    @router.route("GET", "/mail/failures")
    def mail_failures(ctx):
        with app.store.read() as state:
            ctx.organiser(state)
            failures = [app.mailer.describe_failure(e) for e in app.mailer.failure_entries(state)]
        return {"failures": failures}
