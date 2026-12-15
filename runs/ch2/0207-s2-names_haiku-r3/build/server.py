"""Start the walking club's sign-up server: `python3 server.py`.

Settings come from environment variables (PORT, DATA_DIR, ORGANISER_EMAIL, MAIL_SENDER)
and from DATA_DIR/config.json. See README.md.
"""

import sys

from walkclub.app import main

if __name__ == "__main__":
    sys.exit(main())
