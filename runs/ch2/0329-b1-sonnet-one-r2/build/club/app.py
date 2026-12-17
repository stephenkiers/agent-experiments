"""The shared pieces that every part of the service works with."""
import os

from . import clock
from .db import Database
from .mail import Mailer
from .wording import Wording

TEMPLATES = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "templates")


class App:
    def __init__(self, settings):
        self.settings = settings
        self.db = Database(settings.data_dir)
        self.clock = clock.Clock(settings.data_dir)
        self.mail = Mailer(settings, self.db, self.clock)
        self.wording = Wording(TEMPLATES)

    def now(self):
        return clock.text(self.clock.now())

    def record(self, actor, action, member_id=None, trip_id=None):
        """Add to the organisers' log. Nothing edits or removes entries."""
        self.db.run("INSERT INTO log (at, actor_id, action, member_id, trip_id)"
                    " VALUES (?, ?, ?, ?, ?)", self.now(), actor["id"], action, member_id, trip_id)
