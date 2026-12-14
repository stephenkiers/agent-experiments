"""Starts the club trips service: `python3 server.py`. See README.md."""
import os
import sys

from club.api import serve
from club.app import App
from club.config import ConfigError


def main():
    try:
        port = int(os.environ.get("PORT", "8000"))
        app = App(os.environ.get("DATA_DIR", "data"), os.environ)
    except (ConfigError, ValueError) as error:
        sys.exit("The service cannot start: %s" % error)
    serve(app, port)


if __name__ == "__main__":
    main()
