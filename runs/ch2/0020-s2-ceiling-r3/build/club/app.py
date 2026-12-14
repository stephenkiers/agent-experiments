"""Puts the pieces together, runs the timed work and serves requests."""
import logging
import os
import sqlite3
import sys
import threading

from . import auth, bookings, clock, config, mail, members, transfer, web
from .db import Database
from .errors import StartupError

TICK_SECONDS = 0.5


class Club:
    """Everything the rest of the program needs, built from the environment."""

    def __init__(self, env):
        data_dir = env.get("DATA_DIR")
        if not data_dir:
            raise StartupError("Set DATA_DIR to the folder where data should be kept.")
        os.makedirs(data_dir, exist_ok=True)
        first = members.normalise_email(env.get("ORGANISER_EMAIL", ""))
        if first and not members.valid_email(first):
            raise StartupError("ORGANISER_EMAIL is not an email address.")

        self.config = config.load(data_dir, first)
        self.clock = clock.Clock(data_dir, self.config["zone"])
        method = env.get("AUTH", "")
        if method not in auth.METHODS:
            raise StartupError(f"AUTH={method!r} is not known; use 'header' or leave it unset.")
        self.auth = auth.METHODS[method](self)
        templates = mail.load_templates()
        sender = mail.load_sender(env.get("MAIL_SENDER"), data_dir)
        self.db = Database(os.path.join(data_dir, "club.db"))
        self.mailer = mail.Mailer(self.db, self.clock, self.config, sender, templates)

        fresh = self._empty()
        if fresh and env.get("IMPORT_FILE"):
            transfer.import_file(self.db, env["IMPORT_FILE"])
        if first:
            self._ensure_organiser(first, fresh)
        elif self._empty():
            raise StartupError("Set ORGANISER_EMAIL to the first organiser's address.")

    def _empty(self):
        with self.db.transaction() as conn:
            return not conn.execute("SELECT 1 FROM members LIMIT 1").fetchone()

    def _ensure_organiser(self, email, fresh):
        """On the first start (or if nobody can organise), make this person one."""
        with self.db.transaction() as conn:
            if not fresh and conn.execute(
                    "SELECT 1 FROM members WHERE organiser AND active LIMIT 1").fetchone():
                return
            existing = members.by_email(conn, email)
            if existing:
                conn.execute("UPDATE members SET organiser = 1, active = 1 WHERE id = ?",
                             (existing["id"],))
            else:
                name = email.split("@")[0].replace(".", " ").title()
                conn.execute("INSERT INTO members (email, name, phone, organiser, active) "
                             "VALUES (?, ?, '', 1, 1)", (email, name))

    def tick(self):
        """Reminders, lapsed offers and the like, with no request needed."""
        with self.db.transaction() as conn:
            trip_ids = [r["id"] for r in conn.execute("SELECT id FROM trips WHERE NOT cancelled")]
        for trip_id in trip_ids:
            try:
                with self.db.transaction() as conn:
                    bookings.bring_up_to_date(self, conn, trip_id)
            except Exception:
                logging.exception("Timed work failed for trip %s; will try again", trip_id)
        self.mailer.flush()


def run_timer(club, stop):
    while not stop.wait(TICK_SECONDS):
        try:
            club.tick()
        except Exception:
            logging.exception("Timed work failed; will try again")


def main(env=os.environ):
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    try:
        club = Club(env)
        try:
            server = web.make_server(club, int(env.get("PORT", "")))
        except (ValueError, OverflowError, OSError) as e:
            raise StartupError(f"Cannot listen on PORT {env.get('PORT')!r}: {e}")
    except (StartupError, OSError, sqlite3.Error) as e:
        print(" ".join(str(e).split()), file=sys.stderr)
        return 1

    stop = threading.Event()
    threading.Thread(target=run_timer, args=(club, stop), daemon=True).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        stop.set()
        server.server_close()
    return 0
