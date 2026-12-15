"""Walking club trip sign-ups. Run: PORT=8000 DATA_DIR=./data ORGANISER_EMAIL=you@example.org python3 server.py"""

import os
import sys
from pathlib import Path

from club.api import Api, make_server
from club.app import App
from club.config import ConfigError


def main():
    try:
        port = int(os.environ["PORT"])
        data_dir = Path(os.environ["DATA_DIR"])
    except (KeyError, ValueError):
        sys.exit("PORT (a number) and DATA_DIR must be set.")
    try:
        app = App(data_dir, Path(__file__).parent / "templates",
                  os.environ.get("ORGANISER_EMAIL"), os.environ.get("MAIL_SENDER"))
    except (ConfigError, ImportError) as problem:
        sys.exit(f"Cannot start: {problem}")
    server = make_server(Api(app), port)
    app.start_timed_work()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
