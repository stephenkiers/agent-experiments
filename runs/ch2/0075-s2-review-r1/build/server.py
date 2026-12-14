"""Start the service: python3 server.py (settings are described in README.md)."""

import logging
import os
import sys
from pathlib import Path

from club import files
from club.app import App
from club.config import ConfigError
from club.errors import Refused
from club.web import Server


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    missing = [name for name in ("PORT", "DATA_DIR", "ORGANISER_EMAIL") if not os.environ.get(name)]
    if missing:
        sys.exit("Please set: " + ", ".join(missing))
    data_dir = Path(os.environ["DATA_DIR"])
    files.make_private(data_dir)
    held = files.lock(data_dir)
    try:
        app = App(data_dir, os.environ["ORGANISER_EMAIL"])
    except Refused as refusal:
        sys.exit(f"Check ORGANISER_EMAIL: {refusal.message}")
    except ConfigError as error:
        sys.exit(f"Check {data_dir / 'config.json'}: {error}")
    server = Server(("127.0.0.1", int(os.environ["PORT"])), app)
    app.run_timed_work()
    logging.info("listening on http://127.0.0.1:%s", server.server_port)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        held.close()


if __name__ == "__main__":
    main()
