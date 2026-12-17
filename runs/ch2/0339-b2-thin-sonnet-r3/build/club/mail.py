"""Outgoing email: the wording, and delivery to DATA_DIR/outbox.

Messages are queued in the database as part of the change that causes them and
written out after it is committed (`flush`).
"""

import json
import os

from . import clock

LOGIN_URL = "https://club.example/login?token="


class Mailer:
    def __init__(self, data_dir, config):
        self.config = config
        self.outbox = os.path.join(data_dir, "outbox")
        self.scratch = os.path.join(data_dir, "tmp")
        os.makedirs(self.outbox, exist_ok=True)
        os.makedirs(self.scratch, exist_ok=True)

    def when(self, starts_at):
        """A start time as members read it: club time, 24-hour."""
        local = clock.parse(starts_at).astimezone(self.config.tz)
        return f"{local:%A} {local.day} {local:%B %Y} at {local:%H:%M}"

    def queue(self, conn, recipient, kind, subject, body):
        conn.execute(
            "INSERT INTO mail (recipient, subject, body, kind) VALUES (?, ?, ?, ?)",
            (recipient, subject, body, kind),
        )

    def login_link(self, conn, member, token):
        self.queue(
            conn, member["email"], "login", "Your login link",
            f"Hello {member['name']},\n\nUse this link to log in. "
            f"It works for seven days.\n\n{LOGIN_URL}{token}\n",
        )

    def about_trip(self, conn, member, trip, kind, subject, message):
        """Tell one member something about one trip."""
        details = f"{trip['title']}\n{self.when(trip['starts_at'])}\n"
        if trip["meeting_point"]:
            details += f"Meet at: {trip['meeting_point']}\n"
        self.queue(
            conn, member["email"], kind, f"{subject}: {trip['title']}",
            f"Hello {member['name']},\n\n{message}\n\n{details}",
        )

    def to_organisers(self, conn, recipients, trip, kind, subject, message):
        for recipient in recipients:
            self.queue(
                conn, recipient, kind, f"{subject}: {trip['title']}",
                f"{message}\n\n{trip['title']}\n{self.when(trip['starts_at'])}\n",
            )

    def flush(self, conn):
        for row in conn.execute("SELECT * FROM mail ORDER BY id").fetchall():
            name = f"{row['id']:08d}-{row['kind']}.json"
            scratch = os.path.join(self.scratch, name)
            with open(scratch, "w", encoding="utf-8") as f:
                json.dump(
                    {"to": row["recipient"], "subject": row["subject"],
                     "body": row["body"], "kind": row["kind"]},
                    f,
                )
            os.replace(scratch, os.path.join(self.outbox, name))
            conn.execute("DELETE FROM mail WHERE id = ?", (row["id"],))
