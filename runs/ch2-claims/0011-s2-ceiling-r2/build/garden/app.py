"""Puts the parts together."""

import os
import threading

from . import categories, mail
from .claims import Claims
from .clock import Clock
from .db import Database
from .members import Members
from .schedule import Schedule
from .settings import Settings


class App:
    def __init__(self, data_dir, treasurer_email, categories_file, mail_command=None):
        os.makedirs(data_dir, exist_ok=True)
        self.clock = Clock(data_dir)
        self.db = Database(os.path.join(data_dir, "garden.db"))
        transport = (mail.command_transport(mail_command) if mail_command
                     else mail.outbox_transport(data_dir))
        self.mailer = mail.Mailer(self.db, self.clock, transport)
        self.members = Members(self.db, self.clock, self.mailer)
        self.settings = Settings(self.db)
        self.claims = Claims(self.db, self.clock, self.mailer, self.members,
                             self.settings, categories.load(categories_file), data_dir)
        self.schedule = Schedule(self.db, self.clock, self.mailer, self.members, self.claims)
        self.members.create_first_treasurer(treasurer_email)
        self.claims.save_all_files()

    def start_background_work(self):
        for work in (self.mailer.run, self.schedule.run):
            threading.Thread(target=work, daemon=True).start()
