"""Walking club trip sign-up service.

    PORT=8000 DATA_DIR=./data ORGANISER_EMAIL=you@example.org python3 server.py

See README.md for what it does and CONTRACT.md for the HTTP interface.
"""

import os
import sys

from clubtrips import service
from clubtrips.api import App, make_server, start_scheduler
from clubtrips.clock import Clock
from clubtrips.store import Store


def main():
    port = int(os.environ.get("PORT", "8000"))
    data_dir = os.environ.get("DATA_DIR", "data")
    organiser_email = os.environ.get("ORGANISER_EMAIL", "")

    clock = Clock(data_dir)
    store = Store(data_dir)
    if store.is_new:
        with store.transaction() as tx:
            service.ensure_first_organiser(tx, organiser_email, clock.now())

    httpd = make_server(App(store, clock), "127.0.0.1", port)
    start_scheduler(store, clock)
    print(f"Walking club service on http://127.0.0.1:{port} (data in {data_dir})", flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
