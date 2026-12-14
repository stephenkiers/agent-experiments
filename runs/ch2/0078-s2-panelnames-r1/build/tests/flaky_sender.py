"""Stands in for a mail service that is down for everything but sign-in links."""

import json
import os


def send(message):
    if message["kind"] != "login":
        raise ConnectionError("the mail service is down")
    folder = os.path.join(os.environ["DATA_DIR"], "outbox")
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, f"{message['id']}.json")
    with open(path + ".part", "w") as handle:
        json.dump(message, handle)
    os.replace(path + ".part", path)
