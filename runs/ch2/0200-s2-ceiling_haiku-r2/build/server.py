#!/usr/bin/env python3
"""Start the walking club's sign-up server, from the repository root: python3 server.py

Settings come from the environment (PORT, DATA_DIR, ORGANISER_EMAIL, AUTH, MAIL_SENDER,
IMPORT_FILE) and from DATA_DIR/config.json. See README.md.
"""

import os
import sys

from club.app import run

if __name__ == "__main__":
    sys.exit(run(os.environ, os.path.dirname(os.path.abspath(__file__))))
