"""Wiring: read the environment, open the data folder, start serving."""

import os
from pathlib import Path

from .app import App
from .web import make_server

ROOT = Path(__file__).resolve().parent.parent


def main():
    try:
        port = int(os.environ["PORT"])
        data_dir = Path(os.environ["DATA_DIR"])
    except (KeyError, ValueError):
        print("Set PORT (a number) and DATA_DIR (a folder) before starting.")
        return 2

    app = App(
        data_dir,
        categories_file=ROOT / "categories.txt",
        mail_command=os.environ.get("MAIL_COMMAND"),
    )
    if not app.ensure_first_treasurer(os.environ.get("TREASURER_EMAIL")):
        print("Set TREASURER_EMAIL to a valid address for the first start.")
        return 2

    server = make_server(app, port)
    app.start_background_work()
    print(f"Listening on http://127.0.0.1:{port}, data in {data_dir}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0
