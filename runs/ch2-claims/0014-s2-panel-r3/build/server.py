"""Starts the garden expense claims service. See README.md."""
import logging
import os
import sys
from pathlib import Path

from garden.app import App, read_categories
from garden.web import Server


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    try:
        port = int(os.environ["PORT"])
        data_dir = Path(os.environ["DATA_DIR"])
    except (KeyError, ValueError):
        sys.exit("Set PORT (a number) and DATA_DIR (a folder).")
    categories = read_categories(Path(__file__).resolve().parent / "categories.txt")
    app = App(data_dir, categories, os.environ.get("TREASURER_EMAIL"),
              os.environ.get("MAIL_COMMAND"))
    server = Server(("127.0.0.1", port), app)
    app.start_ticking()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
