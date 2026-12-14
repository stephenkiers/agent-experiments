"""Start the garden expense-claims service: PORT=8000 DATA_DIR=data python3 server.py"""

import os
import sys
from pathlib import Path

from garden.app import App
from garden.web import make_server


def main():
    try:
        port = int(os.environ["PORT"])
        data_dir = os.environ["DATA_DIR"]
    except (KeyError, ValueError):
        sys.exit("Set PORT (a number) and DATA_DIR before starting. See README.md.")

    app = App(
        data_dir=data_dir,
        categories_file=Path(__file__).resolve().parent / "categories.txt",
        treasurer_email=os.environ.get("TREASURER_EMAIL"),
        site_url=os.environ.get("SITE_URL") or "https://garden.example",
        mail_command=os.environ.get("MAIL_COMMAND"),
    )
    server = make_server(app, port)
    app.start_background_work()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
