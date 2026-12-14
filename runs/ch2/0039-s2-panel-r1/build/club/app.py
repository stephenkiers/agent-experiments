"""Puts the pieces together and runs them."""
import os
import sys
import threading
import time
from http.server import ThreadingHTTPServer

from . import api, mail, members, reminders
from .clock import Clock
from .config import Config
from .context import Context
from .db import Database

TICK_SECONDS = 0.25
# How long a reply waits for its own emails to go, so screens see them at once.
MAIL_WAIT_SECONDS = 1.0


class Server(ThreadingHTTPServer):
    request_queue_size = 64  # many members may sign up in the same moment


class App:
    def __init__(self, data_dir, mail_sender="outbox"):
        os.makedirs(data_dir, exist_ok=True)
        self.clock = Clock(data_dir)
        self.config = Config(data_dir)
        self.config.create_if_missing()
        self.database = Database(data_dir)
        self.mail_sender = mail_sender
        send = mail.load_sender(mail_sender, data_dir)
        self.mailer = mail.Dispatcher(self.database, self.clock, self.config, send)

    def perform(self, operation, writes=True, private=False):
        """Run operation(ctx) in one transaction, then send whatever it queued."""
        with self.database.transaction() as db:
            ctx = Context(db, self.clock.now(), self.config.load())
            result = operation(ctx)
            if writes:
                reminders.queue_due(ctx)
        if writes:
            # A private operation must not take longer when it sends mail, which
            # with a real mail service would show whether an address is known.
            instant = self.mail_sender in ("", "outbox")
            self.mailer.kick(wait=0 if private and not instant else MAIL_WAIT_SECONDS)
        return result

    def start(self, organiser_email):
        def prepare(ctx):
            members.ensure_first_organiser(ctx, organiser_email)
            # Anything that was waiting to be retried is tried again straight away.
            ctx.run("UPDATE mail SET next_attempt_at = ? WHERE status = 'pending'", ctx.now)

        self.mailer.start()
        self.perform(prepare)
        threading.Thread(target=self._tick, name="timer", daemon=True).start()

    def _tick(self):
        while True:
            time.sleep(TICK_SECONDS)
            try:
                with self.database.transaction() as db:
                    reminders.queue_due(
                        Context(db, self.clock.now(), self.config.load()))
                self.mailer.kick()
            except Exception as error:  # the timer must survive
                print(f"error: timed work: {error!r}", file=sys.stderr)


def main():
    try:
        port = int(os.environ["PORT"])
        data_dir = os.environ["DATA_DIR"]
    except (KeyError, ValueError):
        sys.exit("Set PORT (a number) and DATA_DIR before starting.")
    missing = [k for k in mail.KINDS
               if not os.path.isfile(os.path.join(mail.TEMPLATE_DIR, k + ".txt"))]
    if missing:
        sys.exit(f"Missing email templates: {', '.join(missing)}")
    try:
        app = App(data_dir, os.environ.get("MAIL_SENDER", "outbox"))
        server = Server(("127.0.0.1", port), api.make_handler(app))
        # Bound first, so a second copy fails before it sends any mail.
        app.start(os.environ.get("ORGANISER_EMAIL", ""))
    except Exception as error:
        sys.exit(f"Cannot start: {getattr(error, 'message', error)}")
    print(f"Listening on http://127.0.0.1:{port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
