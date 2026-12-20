"""The parts every feature needs, bundled together."""

from dataclasses import dataclass

from .clock import Clock
from .db import Database
from .mail import Mailer
from .settings import Settings


@dataclass
class App:
    settings: Settings
    clock: Clock
    db: Database
    mail: Mailer

    @classmethod
    def open(cls, data_dir, environ):
        settings = Settings.load(data_dir)
        clock = Clock(data_dir)
        db = Database(data_dir)
        mail = Mailer(data_dir, db, clock, settings, environ.get("MAIL_SENDER"))
        return cls(settings, clock, db, mail)
