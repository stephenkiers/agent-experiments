"""A copy of the database each day, keeping the most recent ones."""
import logging
import os
import re
import time

from . import clock

DAILY = re.compile(r"club-\d{4}-\d{2}-\d{2}\.db")
RETRY_SECONDS = 600


class DailyBackup:
    def __init__(self, store):
        self.store = store
        self._retry_after = 0

    def run_if_due(self):
        if time.monotonic() < self._retry_after:
            return
        try:
            name = f"club-{clock.iso(self.store.clock.now())[:10]}.db"
            if os.path.exists(os.path.join(self.store.backup_dir, name)):
                return
            self.store.backup(name)
            others = sorted(f for f in os.listdir(self.store.backup_dir)
                            if DAILY.fullmatch(f) and f != name)
            surplus = len(others) + 1 - self.store.config.backups_kept
            for filename in others[:max(surplus, 0)]:
                os.remove(os.path.join(self.store.backup_dir, filename))
        except Exception:
            logging.exception("BACKUP FAILED; will try again in ten minutes")
            self._retry_after = time.monotonic() + RETRY_SECONDS
