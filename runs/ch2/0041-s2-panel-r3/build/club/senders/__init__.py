"""Ways of sending mail, chosen with the MAIL_SENDER environment variable.

A sender is a module with `create(data_dir)` returning an object with
`send(message)`. `message` is a dict with id, to, subject, body, kind and
reply_to (a list). Raise any exception if the message was not sent.

To use a real mail service, add e.g. club/senders/smtp.py and set MAIL_SENDER=smtp.
"""
import importlib


def load(name, data_dir):
    module = name if "." in name else f"{__name__}.{name}"
    return importlib.import_module(module).create(data_dir)
