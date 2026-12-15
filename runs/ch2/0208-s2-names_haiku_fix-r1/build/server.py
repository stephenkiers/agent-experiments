#!/usr/bin/env python3
"""Start the club's trips service.

    PORT=8000 DATA_DIR=./data ORGANISER_EMAIL=you@example.com python3 server.py

Settings (see README.md):
  PORT            port to listen on, on 127.0.0.1 (default 8000)
  DATA_DIR        where everything is saved (default ./data)
  ORGANISER_EMAIL the club's first organiser; needed the first time only
  ORGANISER_NAME  that organiser's name (default "Club organiser")
  MAIL_SENDER     optional module with send(message); default writes to DATA_DIR/outbox
"""

import os
import sys
from pathlib import Path

from club.api import make_server
from club.app import App
from club.config import ConfigError
from club.errors import StartupError

BASE_DIR = Path(__file__).resolve().parent


def main():
    env = os.environ
    try:
        port = int(env.get("PORT", "8000"))
    except ValueError:
        print("Can't start: PORT must be a number, such as 8000.", file=sys.stderr)
        return 1
    data_dir = Path(env.get("DATA_DIR") or BASE_DIR / "data")

    app = App(BASE_DIR, data_dir, env)
    try:
        app.start()
    except (ConfigError, StartupError) as exc:
        print(f"Can't start: {exc}", file=sys.stderr)
        return 1

    try:
        server = make_server(app, port)
    except OSError as exc:
        print(f"Can't start: couldn't listen on 127.0.0.1:{port} ({exc}). Is the port free?", file=sys.stderr)
        return 1
    print(f"Club trips service listening on http://127.0.0.1:{port} (data in {data_dir})", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        if app.worker is not None:
            app.worker.stop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
