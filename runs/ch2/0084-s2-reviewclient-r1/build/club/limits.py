"""Every fixed size and bound, named once. Things the committee may change are in config.py."""

# Text fields, in characters
MAX_EMAIL = 254
MAX_NAME = 100            # members and guests
MAX_PHONE = 40
MAX_TITLE = 200
MAX_DESCRIPTION = 2000
MAX_REASON = 1000
MAX_URL = 500
MAX_PATH = 1000           # DATA_DIR

# Numbers
MAX_PLACES = 10_000
MAX_YEAR = 2200
MAX_ID = 10**15
MAX_ID_DIGITS = 15
MAX_OFFSET = 10**9
MAX_PORT = 65_535

# Page sizes for lists: the default is also the most that can be asked for.
TRIPS_PAGE = 500
MEMBERS_PAGE = 1000
LOG_PAGE = 1000
FAILURES_PAGE = 500

# Mail
MAIL_BATCH = 500                     # sent per pass, enough to tell the whole club at once
MAIL_RETRY_MINUTES = (1, 5, 15, 60, 180)  # then every three hours
SENT_MAIL_DAYS = 30                  # then removed from the database
FAILED_MAIL_DAYS = 365

MAIL_ID_RANDOM_CHARS = 8

# Tokens
LOGIN_TOKEN_BYTES = 24
SESSION_TOKEN_BYTES = 32
REQUEST_ID_BYTES = 6
LOGIN_RATE_WINDOW_HOURS = 1

# Server
MAX_BODY_BYTES = 64 * 1024
MAX_REQUEST_THREADS = 32
CONNECTION_BACKLOG = 64
SOCKET_TIMEOUT_SECONDS = 30
TICK_SECONDS = 0.5
MAIL_WAIT_SECONDS = 1.0
STOP_WAIT_SECONDS = 5.0
UNHEALTHY_AFTER_FAILURES = 3
REPEAT_FAILURE_LOG_EVERY = 100
CLOCK_READ_ATTEMPTS = 5
CLOCK_RETRY_SECONDS = 0.02
