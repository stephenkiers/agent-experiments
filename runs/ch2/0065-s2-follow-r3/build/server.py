#!/usr/bin/env python3
"""Start the walking club sign-up service: PORT, DATA_DIR, ORGANISER_EMAIL."""

import os
import sys
from pathlib import Path

from club import members, scheduler, web
from club.app import App
from club.config import load_config


def main():
    try:
        port = int(os.environ["PORT"])
        data_dir = Path(os.environ["DATA_DIR"])
    except (KeyError, ValueError):
        sys.exit("Set PORT (a number) and DATA_DIR (a folder) before starting.")
    organiser_email = os.environ.get("ORGANISER_EMAIL", "").strip().lower()

    data_dir.mkdir(parents=True, exist_ok=True)
    config = load_config(Path(__file__).parent, data_dir, organiser_email)
    app = App(data_dir, config)
    if organiser_email:
        app.run(lambda ctx: members.ensure_first_organiser(ctx, organiser_email))

    server = web.make_server(app, port)
    scheduler.start(app)
    print(f"Listening on http://127.0.0.1:{port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
