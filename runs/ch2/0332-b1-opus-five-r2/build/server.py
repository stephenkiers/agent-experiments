"""Entry point: `python3 server.py` starts the walking club service.

Configuration comes from the environment (PORT, DATA_DIR, ORGANISER_EMAIL,
MAIL_SENDER, AUTH, IMPORT_FILE) and from DATA_DIR/config.json. See README.md.
"""

import sys

from club.main import main

if __name__ == "__main__":
    sys.exit(main())
