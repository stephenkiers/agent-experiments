"""Start the trip sign-up service: PORT=8000 DATA_DIR=data python3 server.py"""
import sys

from club.app import main

if __name__ == "__main__":
    sys.exit(main())
