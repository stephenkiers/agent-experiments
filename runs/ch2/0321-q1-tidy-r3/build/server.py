#!/usr/bin/env python3
"""Start the walking club trip sign-up service."""

import os
import sys

from club.app import App
from club.errors import SetupError
from club.web import serve


def main():
    try:
        app = App.from_environment(os.environ, os.path.dirname(os.path.abspath(__file__)))
        serve(app, os.environ.get("PORT", "8000"))
    except SetupError as error:
        print(f"Cannot start: {' '.join(str(error).split())}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
