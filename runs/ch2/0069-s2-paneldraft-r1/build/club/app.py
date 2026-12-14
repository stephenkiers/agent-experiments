"""Start-up and the background work."""
import logging
import os
import threading
from pathlib import Path

from . import members, reminders
from .clock import Clock
from .config import Config
from .context import Store
from .db import Database
from .mail import KINDS, TEMPLATES, Mailer
from .senders import make_sender
from .web import Server

log = logging.getLogger("club")


def _every(seconds, task, wake):
    def loop():
        while True:
            wake.wait(seconds)
            wake.clear()
            try:
                task()
            except Exception:
                log.exception("background task failed")
    threading.Thread(target=loop, daemon=True).start()


def build(environ):
    """Open the data folder and put the service together, without listening yet."""
    try:
        data_dir = Path(environ["DATA_DIR"])
    except KeyError:
        raise SystemExit("Set DATA_DIR to the folder where data is kept.") from None
    data_dir.mkdir(parents=True, exist_ok=True)
    (data_dir / "outbox").mkdir(exist_ok=True)
    missing = [kind for kind in KINDS if not (TEMPLATES / f"{kind}.txt").is_file()]
    if missing:
        raise SystemExit(f"Missing templates: {', '.join(missing)}")

    config = Config(data_dir)
    store = Store(Database(data_dir / "club.db"), Clock(data_dir), config)
    with store.begin() as ctx:
        if not ctx.one("SELECT 1 FROM members"):
            if not environ.get("ORGANISER_EMAIL"):
                raise SystemExit("Set ORGANISER_EMAIL for the first start.")
            members.ensure_first_organiser(ctx, environ["ORGANISER_EMAIL"])

    sender_name = environ.get("MAIL_SENDER") or config.get().get("MAIL_SENDER") or "outbox"
    return store, Mailer(store, make_sender(sender_name, data_dir))


def start_background(store, mailer):
    def queue_reminders():
        with store.begin() as ctx:
            reminders.queue_due(ctx)
        mailer.wake.set()

    # Reminders and mail run separately so a slow mail service can't delay the clock work.
    # The first pass of each catches up on anything due while the server was down.
    startup = threading.Event()
    startup.set()
    _every(0.5, queue_reminders, startup)
    _every(0.5, mailer.deliver, mailer.wake)


def main():
    logging.basicConfig(format="%(asctime)s %(levelname)s %(message)s", level=logging.INFO)
    try:
        port = int(os.environ["PORT"])
    except (KeyError, ValueError):
        raise SystemExit("Set PORT to the port number to listen on.") from None
    store, mailer = build(os.environ)
    server = Server(("127.0.0.1", port), store, mailer)
    start_background(store, mailer)
    log.info("listening on http://127.0.0.1:%s", port)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
