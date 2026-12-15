#!/usr/bin/env python3
"""Start the club's trip sign-up service.

    PORT=8000 DATA_DIR=./data ORGANISER_EMAIL=you@example.com python3 server.py

The calls it answers, and the settings it reads, are in CONTRACT.md. How it is
built and where to change things is in README.md.
"""

import os
import sys

from club.app import build
from club.config import ConfigError
from club.web import serve


def main():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    try:
        club, port = build(os.environ, base_dir)
        serve(club, port)
    except ConfigError as error:
        print(f"Cannot start: {error}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
