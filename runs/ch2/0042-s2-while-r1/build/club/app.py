"""Puts the pieces together: the shared context, the timer and the server."""
import os
import sys
import threading
import time
import traceback
from dataclasses import dataclass
from pathlib import Path

from . import config, mail, members, reminders, web
from .clock import Clock
from .db import Database

TICK_SECONDS = 0.5


@dataclass
class Context:
    config: config.Config
    clock: Clock
    db: Database
    data_dir: Path

    def run(self, action):
        """Do `action(conn)` as one change, then send whatever mail it led to."""
        with self.db.transaction() as conn:
            result = action(conn)
            reminders.send_due(self, conn)
        try:
            with self.db.transaction() as conn:
                mail.deliver(conn, self.data_dir)
        except OSError:  # the change is saved and the mail still queued; the timer retries
            traceback.print_exc()
        return result


def _keep_time(ctx):
    while True:
        try:
            ctx.run(lambda conn: None)
        except Exception:  # the timer must survive anything, e.g. a full disk
            traceback.print_exc()
        time.sleep(TICK_SECONDS)


def main():
    missing = [name for name in ("PORT", "DATA_DIR", "ORGANISER_EMAIL")
               if not os.environ.get(name)]
    if missing:
        sys.exit(f"please set: {', '.join(missing)}")
    data_dir = Path(os.environ["DATA_DIR"])
    data_dir.mkdir(parents=True, exist_ok=True)
    ctx = Context(config.load(), Clock(data_dir), Database(data_dir / "club.db"), data_dir)
    ctx.run(lambda conn: members.ensure_first_organiser(conn, os.environ["ORGANISER_EMAIL"]))

    server = web.Server(("127.0.0.1", int(os.environ["PORT"])), ctx)
    threading.Thread(target=_keep_time, args=(ctx,), daemon=True).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
