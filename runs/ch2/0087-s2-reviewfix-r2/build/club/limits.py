"""Every fixed limit, in one place.

Numbers the committee may want to change are not here: they are in
DATA_DIR/config.json (see config.py).
"""
import datetime as dt

# Text accepted from requests.
MAX_EMAIL_LENGTH = 254
MAX_NAME_LENGTH = 100
MAX_PHONE_LENGTH = 50
MAX_TITLE_LENGTH = 200
MAX_DETAILS_LENGTH = 4000
MAX_REASON_LENGTH = 1000
MAX_SECRET_LENGTH = 200  # login tokens and session keys
MAX_URL_LENGTH = 200

MAX_PLACES = 10_000
MAX_CONTACTS = 20
MAX_ID = 2**62

# The server.
MAX_BODY_BYTES = 64 * 1024
MAX_CONCURRENT_REQUESTS = 64
LISTEN_BACKLOG = 128
REQUEST_TIMEOUT_SECONDS = 30
TICK_SECONDS = 0.25  # timed work must happen within 2 seconds
THREAD_STOP_SECONDS = 5
SECRET_BYTES = 32
REQUEST_ID_BYTES = 6
MAIL_ID_BYTES = 8
MAX_PATH_SETTING_LENGTH = 1000
MAX_SENDER_SETTING_LENGTH = 200

# The clock file may be caught half written.
CLOCK_READ_ATTEMPTS = 5
CLOCK_RETRY_SECONDS = 0.02

# Login link requests remembered at once, for addresses that are not members.
MAX_STRANGER_LOGIN_REQUESTS = 5_000

# Mail.
RETRY_MINUTES = (1, 5, 30, 120, 360, 720)  # after the 1st, 2nd, ... failure
GIVE_UP_AFTER = dt.timedelta(days=3)
MAX_ERROR_LENGTH = 200

# How long old records are kept.
KEEP_SENT_MAIL = dt.timedelta(days=30)
KEEP_FAILED_MAIL = dt.timedelta(days=90)
KEEP_LOG = dt.timedelta(days=3 * 365)
KEEP_REMINDER_MARKS = dt.timedelta(days=30)  # after the trip
PRUNE_EVERY = dt.timedelta(hours=1)

# Page sizes: (default, largest).
MEMBERS_PAGE = (500, 1000)
TRIPS_PAGE = (100, 500)
LOG_PAGE = (200, 1000)
FAILURES_PAGE = (100, 500)
