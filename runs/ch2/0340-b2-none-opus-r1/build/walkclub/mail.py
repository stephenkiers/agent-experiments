"""Outgoing mail.

There is no mail server: every email is written as one JSON file in
DATA_DIR/outbox/ with `to`, `subject`, `body` and `kind`. Something else
(a cron job, a relay script) can pick them up and send them for real.

Files are written to a temporary name outside the outbox and then renamed
in, so a reader never sees a half-written email.
"""

import itertools
import json
import os
import uuid


class Outbox:
    def __init__(self, data_dir):
        self.dir = os.path.join(data_dir, "outbox")
        self.tmp_dir = os.path.join(data_dir, "tmp")
        os.makedirs(self.dir, exist_ok=True)
        os.makedirs(self.tmp_dir, exist_ok=True)
        self._counter = itertools.count(1)

    def send(self, to, subject, body, kind, sent_at):
        message = {
            "to": to,
            "subject": subject,
            "body": body,
            "kind": kind,
            "sent_at": sent_at,
        }
        # Names sort in the order the emails were written.
        name = "%s-%06d-%s.json" % (
            sent_at.replace(":", "").replace("-", ""),
            next(self._counter),
            uuid.uuid4().hex[:8],
        )
        tmp_path = os.path.join(self.tmp_dir, name)
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(message, f, indent=2)
            f.write("\n")
        os.replace(tmp_path, os.path.join(self.dir, name))
