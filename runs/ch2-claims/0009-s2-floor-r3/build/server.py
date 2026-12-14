#!/usr/bin/env python3
"""Start the garden expense claims service. Settings come from the environment (see README.md)."""

import os
import sys

from garden import db, members
from garden.clock import Clock
from garden.web import App, Server


def main():
    # Everything we write holds personal data: keep it readable by this user only.
    os.umask(0o077)
    data_dir = os.environ.get("DATA_DIR", "data")
    port = int(os.environ.get("PORT", "8000"))
    os.makedirs(data_dir, exist_ok=True)

    app = App(db.Database(os.path.join(data_dir, "garden.db")), Clock(data_dir), data_dir)
    try:
        with app.db.transaction() as conn:
            members.ensure_first_treasurer(conn, os.environ.get("TREASURER_EMAIL", ""))
    except members.SetupError as error:
        sys.exit(str(error))

    with Server(("127.0.0.1", port), app) as server:
        print(f"Listening on http://127.0.0.1:{port}, data in {data_dir}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
