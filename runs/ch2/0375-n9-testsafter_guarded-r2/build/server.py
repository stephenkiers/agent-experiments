"""Start the club trip service: `python3 server.py` (see README.md)."""

import sys

from club.api import serve
from club.app import App
from club.config import ConfigError


def main():
    try:
        app = App.from_environment()
    except ConfigError as error:
        sys.exit(f"Cannot start: {error}")
    serve(app)


if __name__ == "__main__":
    main()
