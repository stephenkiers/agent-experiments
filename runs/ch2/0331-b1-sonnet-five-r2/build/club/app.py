"""Puts the parts together and runs the server."""
import logging
import os
from dataclasses import dataclass, field

from . import api, auth, config, emails, jobs, mail, templates, transfer, web
from .clock import Clock
from .errors import StartupError
from .store import Store

log = logging.getLogger("club")


@dataclass
class App:
    """What endpoint modules are given in register(app)."""
    config: config.Config
    auth_mode: str
    clock: Clock
    store: Store
    mailer: mail.Mailer
    jobs: jobs.Runner
    router: web.Router
    # Hooks, each called as hook(db, member_id, now) inside the request's transaction.
    on_switched_off: list = field(default_factory=list)  # free their places and so on
    on_demoted: list = field(default_factory=list)  # no longer an organiser
    # Called as hook(db, trip_id, member_id, now) when someone gets a place on a trip.
    on_place_given: list = field(default_factory=list)
    bookings: object = None  # booking.Bookings, set up by api/bookings.py


def build(environ):
    """Check every setting and open the data. Starts nothing."""
    data_dir = environ.get("DATA_DIR")
    if not data_dir:
        raise StartupError("DATA_DIR is not set")
    organiser = environ.get("ORGANISER_EMAIL", "").strip()
    if organiser and not emails.is_valid(organiser):
        raise StartupError(f"ORGANISER_EMAIL is not an email address: {organiser!r}")
    auth_mode = auth.check_mode(environ.get("AUTH") or "link")
    settings = config.load(data_dir)
    send = mail.load_sender(environ.get("MAIL_SENDER"), data_dir)
    try:
        store = Store(data_dir)
    except Exception as e:
        raise StartupError(f"DATA_DIR {data_dir!r} cannot be used: {e}")
    if environ.get("IMPORT_FILE"):
        transfer.import_if_empty(store, environ["IMPORT_FILE"])
    _create_first_organiser(store, organiser)  # does nothing after an import
    clock = Clock(data_dir)
    mailer = mail.Mailer(store, clock, settings, send, templates.load())
    app = App(settings, auth_mode, clock, store, mailer, jobs.Runner(store, clock), web.Router())
    for module in api.MODULES:
        module.register(app)
    return app


def _create_first_organiser(store, address):
    """Only on an empty database, so later changes to that person are kept."""
    with store.transaction() as db:
        if db.execute("SELECT 1 FROM members LIMIT 1").fetchone():
            return
        if not address:
            raise StartupError("ORGANISER_EMAIL is not set, and there are no members yet")
        db.execute("INSERT INTO members (name, email, email_key, organiser) VALUES (?, ?, ?, 1)",
                   ("Organiser", emails.clean(address), emails.key(address)))


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    try:
        port_text = os.environ.get("PORT", "")
        if not port_text.isdigit() or not 0 < int(port_text) < 65536:
            raise StartupError(f"PORT must be a port number, not {port_text!r}")
        app = build(os.environ)
        try:
            server = web.serve(app, int(port_text))
        except OSError as e:
            raise StartupError(f"PORT {port_text} cannot be used: {e}")
    except StartupError as e:
        log.error("not starting: %s", e)
        return 1
    # Started only once the port is ours, so a second copy does no timed work.
    app.jobs.start()
    app.mailer.start()
    log.info("listening on 127.0.0.1:%s", port_text)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0
