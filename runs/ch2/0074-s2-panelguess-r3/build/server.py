"""Start the walking club trip service: PORT=8000 DATA_DIR=data python3 server.py"""

import sys

from club.api import serve

if __name__ == "__main__":
    sys.exit(serve())
