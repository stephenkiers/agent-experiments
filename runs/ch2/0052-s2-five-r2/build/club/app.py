"""What every operation needs: the database, the clock, the settings and the post."""
import threading
from contextlib import contextmanager
from pathlib import Path

from . import config, db, mail
from .clock import Clock


class App:
    def __init__(self, data_dir: Path, defaults: Path):
        data_dir.mkdir(parents=True, exist_ok=True)
        self.config = config.load(defaults, data_dir / "config.json")
        self.clock = Clock(data_dir)
        self.db = db.connect(data_dir / "club.db")
        self.outbox = mail.Outbox(self.db, data_dir)
        self._lock = threading.Lock()

    @contextmanager
    def transaction(self):
        """One change at a time, all or nothing; its mail goes out once it is saved."""
        with self._lock:
            with self.db:
                yield
            self.outbox.flush()

    def one(self, sql, *args):
        return self.db.execute(sql, args).fetchone()

    def all(self, sql, *args):
        return self.db.execute(sql, args).fetchall()

    def run(self, sql, *args):
        return self.db.execute(sql, args)
