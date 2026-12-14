"""Walking club trip bookings. Start with: PORT=8000 DATA_DIR=data ORGANISER_EMAIL=... python3 server.py"""
import sys

from club.app import main

if __name__ == "__main__":
    sys.exit(main())
