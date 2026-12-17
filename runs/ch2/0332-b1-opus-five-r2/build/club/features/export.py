"""``GET /export`` (organisers): everything the club needs to move, as one JSON file.

The shape, and what is left out, is described in club/transfer.py. Loading the
file into a new server is ``IMPORT_FILE`` (see App.prepare_data).
"""

from .. import transfer


def setup(app):
    @app.router.route("GET", "/export")
    def export(ctx):
        with app.store.read() as state:
            ctx.organiser(state)
            return transfer.export_data(state, app.mailer.failure_entries(state))
