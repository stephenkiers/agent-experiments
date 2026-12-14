"""Wires the pieces together and runs the server and its timer."""
import os
import sys
import threading
import traceback

from . import api, bookings, config, members
from .store import Store

TICK_SECONDS = 0.5


def run_timer(store, stop):
    """Do whatever has become due: offers, reminders and empty-place emails."""
    while True:
        try:
            with store.transaction() as ctx:
                bookings.settle_all(ctx)
        except Exception:  # the timer must survive anything
            traceback.print_exc()
        if stop.wait(TICK_SECONDS):
            return


def main():
    try:
        port = int(os.environ["PORT"])
        data_dir = os.environ["DATA_DIR"]
        settings = config.load(data_dir)
        store = Store(data_dir, settings)
        with store.transaction() as ctx:
            members.ensure_first_organiser(ctx, os.environ.get("ORGANISER_EMAIL"))
    except KeyError as error:
        print(f"Please set the {error.args[0]} environment variable.", file=sys.stderr)
        return 1
    except ValueError as error:
        print(f"Cannot start: {error}", file=sys.stderr)
        return 1

    server = api.make_server(port, store)
    stop = threading.Event()
    timer = threading.Thread(target=run_timer, args=(store, stop), daemon=True)
    timer.start()
    print(f"Listening on http://127.0.0.1:{port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        stop.set()
        server.server_close()
    return 0
