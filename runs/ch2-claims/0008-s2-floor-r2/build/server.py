"""Start the garden expenses service: `python3 server.py`. See README.md."""

import os
import sys

from garden import members
from garden.store import Store
from garden.web import make_server


def main():
    try:
        port = int(os.environ["PORT"])
        data_dir = os.environ["DATA_DIR"]
    except (KeyError, ValueError):
        sys.exit("Set PORT (a number) and DATA_DIR (a folder) before starting.")

    store = Store(data_dir)
    treasurer = os.environ.get("TREASURER_EMAIL", "").strip()
    with store.transaction() as db:
        if not members.ensure_first_treasurer(db, treasurer):
            sys.exit("Set TREASURER_EMAIL to a valid address for the first start.")

    server = make_server(port, store)
    print(f"Listening on http://127.0.0.1:{port}", file=sys.stderr)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
