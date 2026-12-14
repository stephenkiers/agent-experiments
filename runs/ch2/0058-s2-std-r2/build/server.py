"""Start the walking club's service: `python3 server.py`."""

import logging
import os
import signal
import sqlite3
import sys
import threading
from pathlib import Path
from types import FrameType

from walking.app import Service
from walking.config import ConfigError, load_settings


def main() -> int:
    """Run until interrupted. Returns 2 for bad settings, 1 if it cannot run."""
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    try:
        settings = load_settings(os.environ, Path(__file__).with_name("config.json"))
    except ConfigError as error:
        print(f"cannot start: {error}", file=sys.stderr)
        return 2
    try:
        service = Service(settings)
    except (OSError, sqlite3.Error) as error:
        print(f"cannot start: {error}", file=sys.stderr)
        return 1

    # The signature is the one `signal` requires.
    def stop(signum: int, frame: FrameType | None) -> None:  # noqa: ARG001
        # shutdown() would deadlock if called on the thread that is serving.
        threading.Thread(target=service.stop).start()

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    return 0 if service.run() else 1


if __name__ == "__main__":
    sys.exit(main())
