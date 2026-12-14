"""Start the walking club service: PORT=8000 DATA_DIR=data ORGANISER_EMAIL=... python3 server.py"""

import logging
import os
import sys
import threading
from pathlib import Path

from club import config, web
from club.app import App


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    missing = [name for name in ("PORT", "DATA_DIR", "ORGANISER_EMAIL") if not os.environ.get(name)]
    if missing:
        sys.exit(f"please set {', '.join(missing)}")
    data_dir = Path(os.environ["DATA_DIR"])
    organiser = os.environ["ORGANISER_EMAIL"].strip().lower()

    app = App(data_dir, config.load(data_dir, organiser), organiser)
    server = web.Server(("127.0.0.1", int(os.environ["PORT"])), app)
    stop = threading.Event()
    threading.Thread(target=app.run_timer, args=(stop,), daemon=True).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        stop.set()
        server.server_close()


if __name__ == "__main__":
    main()
