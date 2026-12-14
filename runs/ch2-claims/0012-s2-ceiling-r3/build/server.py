"""Start the garden expenses service:  python3 server.py"""

import os
import sys
from pathlib import Path

from garden import web
from garden.app import App
from garden.members import looks_like_email

ROOT = Path(__file__).resolve().parent


def required(name):
    value = os.environ.get(name, "").strip()
    if not value:
        sys.exit(f"Cannot start: the environment variable {name} is not set.")
    return value


def main():
    treasurer_email = required("TREASURER_EMAIL")
    if not looks_like_email(treasurer_email):
        sys.exit("Cannot start: TREASURER_EMAIL is not an email address.")
    data_dir = Path(required("DATA_DIR"))
    try:
        port = int(required("PORT"))
    except ValueError:
        sys.exit("Cannot start: PORT must be a number.")

    app = App(
        data_dir=data_dir,
        categories_file=ROOT / "categories.txt",
        treasurer_email=treasurer_email,
        mail_command=os.environ.get("MAIL_COMMAND") or None,
    )
    web.serve(app, port)


if __name__ == "__main__":
    main()
