"""The default mail sender: one JSON file per email in DATA_DIR/outbox/.

To use a real mail service, write a module with a `send(message)` function and
name it in MAIL_SENDER. `message` is a dict with to, subject, body, kind,
reply_to (a list) and id. `send` should raise if the mail wasn't accepted, and
should use a timeout so that it can't hang.
"""
import json
import os


def send(message):
    folder = os.path.join(os.environ["DATA_DIR"], "outbox")
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, message["id"] + ".json")
    content = {key: value for key, value in message.items() if key != "id"}
    # Written aside then renamed, so a reader never sees half a file. Sending
    # the same id again overwrites it, so a restart can't duplicate mail.
    with open(path + ".tmp", "w", encoding="utf-8") as handle:
        json.dump(content, handle, ensure_ascii=False, indent=1)
    os.replace(path + ".tmp", path)
