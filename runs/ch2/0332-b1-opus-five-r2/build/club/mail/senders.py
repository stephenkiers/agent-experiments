"""How mail leaves the service.

A sender is any callable ``send(message)``, where ``message`` is a dict with
``to``, ``subject``, ``body``, ``kind`` and, on trip mail, ``reply_to`` (a list
of addresses). It returns normally when the mail is accepted and raises any
exception when it is not; the service then keeps the mail and retries it.

``MAIL_SENDER`` unset (or ``outbox``) uses ``OutboxSender``, which writes each
message as one JSON file in ``DATA_DIR/outbox/``. To use a real mail service,
put a module with a ``send(message)`` function on the Python path (for example
``my_mail_service.py`` next to server.py) and set ``MAIL_SENDER=my_mail_service``.
"""

import json
import os
import time
import uuid

from ..store import fsync_directory


class OutboxSender:
    def __init__(self, data_dir):
        self.outbox = os.path.join(data_dir, "outbox")
        # Files are written here first and then moved into the outbox whole,
        # so nobody reading the outbox ever sees a half-written file.
        self.staging = os.path.join(data_dir, ".outbox-staging")
        os.makedirs(self.outbox, exist_ok=True)
        os.makedirs(self.staging, exist_ok=True)

    def __call__(self, message):
        name = f"{time.time_ns()}-{uuid.uuid4().hex[:8]}-{message.get('kind', 'mail')}.json"
        staged = os.path.join(self.staging, name)
        data = json.dumps(message, ensure_ascii=False, indent=2).encode("utf-8")
        with open(staged, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(staged, os.path.join(self.outbox, name))
        fsync_directory(self.outbox)
