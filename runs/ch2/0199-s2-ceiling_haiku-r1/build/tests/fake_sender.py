"""Test double for MAIL_SENDER: appends every message to the JSON file named by FAKE_SENT_FILE."""

import json
import os


def send(message):
    path = os.environ["FAKE_SENT_FILE"]
    sent = []
    if os.path.exists(path):
        with open(path, encoding="utf-8") as handle:
            sent = json.load(handle)
    sent.append(message)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(sent, handle)
