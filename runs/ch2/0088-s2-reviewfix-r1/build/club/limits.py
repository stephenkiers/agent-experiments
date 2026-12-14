"""Fixed limits of the program. Club policy that may change lives in config.py."""

HOUR = 3600
DAY = 24 * HOUR

# What people may type.
NAME_MAX = 100
GUEST_NAME_MAX = 100
PHONE_MAX = 40
TITLE_MAX = 200
REASON_MAX = 500
EMAIL_MAX = 254
PLACES_MAX = 10_000
TRIP_DAYS_AHEAD_MAX = 730
ID_MAX = 2 ** 62  # safely inside SQLite's integers

# Requests.
REQUEST_ID_LENGTH = 12
BODY_MAX_BYTES = 64 * 1024
REQUEST_THREADS_MAX = 32
REQUEST_BACKLOG = 128
SOCKET_TIMEOUT_SECONDS = 30
LOGIN_REPLY_SECONDS = 0.25  # every /login/request takes this long, member or not

# Timed work and mail.
TICK_SECONDS = 0.5  # timed work must happen within 2 seconds of falling due
ERROR_PAUSE_SECONDS = 1.0
MAIL_IDLE_SECONDS = 0.5
MAIL_WAIT_SECONDS = 1.0  # how long a request waits for its mail to go
MAIL_BATCH = 50
MAIL_RETRY_SECONDS = (5, 30, 120, 600, HOUR)  # the last one repeats
# Hourly, this outlasts the furthest trip, so it never cuts off a trip's mail early.
MAIL_ATTEMPTS_MAX = 20_000
MAIL_EXPIRY_SECONDS = 3 * DAY  # for mail that is not about a trip
SENT_MAIL_KEPT_SECONDS = 90 * DAY
ERROR_TEXT_MAX = 300

# Reading now.txt, which may be caught halfway through being rewritten.
FILE_READ_ATTEMPTS = 5
FILE_READ_PAUSE_SECONDS = 0.01
