"""Start-up: check settings, open the data, start the runner, serve HTTP."""

import logging
import signal
import sys
import threading

from .app import App
from .config import ConfigError, load_settings
from .http import make_server
from .store import StorageError

log = logging.getLogger("club")

HOST = "127.0.0.1"


def main():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        stream=sys.stderr,
    )
    try:
        settings = load_settings()
        app = App(settings)
        app.prepare_data()
    except (ConfigError, StorageError) as exc:
        print(f"Not starting: {exc}", file=sys.stderr)
        return 2

    try:
        server = make_server(app, HOST, settings.port)
    except OSError as exc:
        print(f"Not starting: cannot listen on {HOST}:{settings.port}: {exc}", file=sys.stderr)
        return 2

    def stop(signum, frame):
        log.info("stopping")
        threading.Thread(target=server.shutdown, daemon=True).start()

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)

    # Catch up straight away on anything that fell due while we were down.
    app.runner.run_once()
    app.runner.start()
    log.info("listening on http://%s:%d, data in %s", HOST, server.server_address[1], settings.data_dir)
    try:
        server.serve_forever(poll_interval=0.25)
    finally:
        app.runner.stop()
        server.server_close()
    return 0
