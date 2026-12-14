"""Start the garden expense-claims service: `python3 server.py`. See README.md."""
import sys

from gardenclaims.app import main

if __name__ == "__main__":
    sys.exit(main())
