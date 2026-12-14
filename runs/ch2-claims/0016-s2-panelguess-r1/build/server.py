"""Start the garden group's expense claims service. See README.md."""

import os
import sys
from pathlib import Path

from garden.app import App
from garden.web import make_server

ROOT = Path(__file__).resolve().parent


def main():
    port = os.environ.get("PORT")
    data_dir = os.environ.get("DATA_DIR")
    if not port or not data_dir:
        sys.exit("Set PORT and DATA_DIR before starting the server.")
    try:
        app = App(
            data_dir=Path(data_dir),
            categories_file=ROOT / "categories.txt",
            first_treasurer=os.environ.get("TREASURER_EMAIL"),
            mail_command=os.environ.get("MAIL_COMMAND"),
            login_url=os.environ.get("LOGIN_URL") or "https://garden.example/login",
        )
        server = make_server(app, int(port))
    except (ValueError, OSError) as problem:
        sys.exit(f"Cannot start: {problem}")
    app.start_background_work()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
