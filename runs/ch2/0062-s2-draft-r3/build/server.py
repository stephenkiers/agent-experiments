#!/usr/bin/env python3
"""Start the walking club service. Settings come from the environment; see README.md."""
import os
import sys

from club.app import App, StartupError
from club.web import serve


def main():
    try:
        app = App(os.environ.get("DATA_DIR", "data"), os.environ.get("ORGANISER_EMAIL", ""))
        port = int(os.environ.get("PORT", "8000"))
    except (StartupError, ValueError) as error:
        sys.exit(f"Cannot start: {error}")
    serve(app, port)


if __name__ == "__main__":
    main()
