"""Start the walking club trip service: ``python3 server.py``.

Environment: PORT, DATA_DIR, ORGANISER_EMAIL, MAIL_SENDER, AUTH, IMPORT_FILE.
Club rules: DATA_DIR/config.json.  See README.md.
"""

import logging
import os
import sys

from club.app import App
from club.settings import SettingsError, load_settings
from club.store import StoreError


def main():
    logging.basicConfig(level=logging.INFO, stream=sys.stderr,
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    try:
        settings = load_settings(os.environ)
        app = App(settings)
        server = app.listen()
    except SettingsError as error:
        print("The server cannot start because of these settings:", file=sys.stderr)
        for problem in error.problems:
            print(f"  - {problem}", file=sys.stderr)
        return 2
    except StoreError as error:
        print(f"The server cannot start: {error}", file=sys.stderr)
        return 2
    except OSError as error:
        print(f"The server cannot start: {error}", file=sys.stderr)
        return 1
    app.serve(server)
    return 0


if __name__ == "__main__":
    sys.exit(main())
