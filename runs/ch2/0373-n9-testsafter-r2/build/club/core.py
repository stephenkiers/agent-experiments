"""The pieces everything else shares: the clock, the database and refusals."""
import contextlib
import datetime as dt
import os
import sqlite3
import threading
import traceback

UTC = dt.timezone.utc
HOUR = 3600
DAY = 24 * HOUR

SCHEMA = """
CREATE TABLE IF NOT EXISTS members (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    email TEXT,               -- NULL once erased
    email_key TEXT UNIQUE,    -- email without spaces or case, for comparing
    phone TEXT NOT NULL DEFAULT '',
    organiser INTEGER NOT NULL DEFAULT 0,
    active INTEGER NOT NULL DEFAULT 1,
    hidden INTEGER NOT NULL DEFAULT 0,
    erased INTEGER NOT NULL DEFAULT 0
);
-- Login links and sessions. Only a hash of each token is kept.
CREATE TABLE IF NOT EXISTS tokens (
    hash TEXT PRIMARY KEY,
    kind TEXT NOT NULL,       -- 'login' or 'session'
    member_id INTEGER NOT NULL,
    expires_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS link_requests (email_key TEXT NOT NULL, at REAL NOT NULL);
CREATE TABLE IF NOT EXISTS trips (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    starts_at INTEGER NOT NULL,
    places INTEGER NOT NULL,
    meeting_point TEXT NOT NULL DEFAULT '',
    description TEXT NOT NULL DEFAULT '',
    cancelled INTEGER NOT NULL DEFAULT 0,
    cancel_reason TEXT,
    empty_alert_sent INTEGER NOT NULL DEFAULT 0,
    reserve_limit INTEGER     -- most bookings on the waiting list; NULL for no limit
);
CREATE TABLE IF NOT EXISTS contacts (
    trip_id INTEGER NOT NULL, member_id INTEGER NOT NULL,
    PRIMARY KEY (trip_id, member_id)
);
CREATE TABLE IF NOT EXISTS bookings (
    seq INTEGER PRIMARY KEY AUTOINCREMENT,  -- order of joining: first come, first served
    trip_id INTEGER NOT NULL,
    member_id INTEGER NOT NULL,
    status TEXT NOT NULL,     -- 'going' or 'waiting'
    guest_name TEXT,
    offered INTEGER NOT NULL DEFAULT 0,     -- may accept a late free place now
    UNIQUE (trip_id, member_id)
);
-- Reminders already made, so that each goes out only once.
CREATE TABLE IF NOT EXISTS reminders (
    trip_id INTEGER NOT NULL, member_id INTEGER NOT NULL,
    PRIMARY KEY (trip_id, member_id)
);
-- Mail not yet delivered. Rows are removed once sent.
CREATE TABLE IF NOT EXISTS mail (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    message TEXT NOT NULL,
    kind TEXT NOT NULL,
    member_id INTEGER,
    trip_id INTEGER,
    trip_starts_at INTEGER,
    attempts INTEGER NOT NULL DEFAULT 0,
    first_failed_at REAL,
    next_attempt_at REAL NOT NULL DEFAULT 0,
    last_error TEXT,
    gave_up INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    at REAL NOT NULL,
    by_id INTEGER,            -- NULL when the service did it by itself
    action TEXT NOT NULL,
    member_id INTEGER,
    trip_id INTEGER
);
"""


class Refused(Exception):
    """A request the service will not carry out; becomes a 4xx reply."""

    def __init__(self, status, code, message):
        super().__init__(message)
        self.status, self.code, self.message = status, code, message


def bad(message):
    return Refused(400, "bad_request", message)


def parse_time(text):
    """ISO 8601 text to seconds since 1970. Times without a zone are UTC."""
    moment = dt.datetime.fromisoformat(text.strip().replace("Z", "+00:00"))
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=UTC)
    if not 1970 <= moment.year <= 2200:
        raise ValueError("year out of range")
    return int(moment.timestamp())


def iso(seconds):
    return dt.datetime.fromtimestamp(seconds, UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


class App:
    def __init__(self, data_dir, config):
        self.data_dir = data_dir
        self.config = config
        self.lock = threading.RLock()
        self.db = sqlite3.connect(os.path.join(data_dir, "club.db"), check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)
        self.upgrade()
        self.mailer = None  # set by club.main
        self.last_set_time = None  # last good reading of now.txt

    def upgrade(self):
        """Add to a database made by an earlier version the columns it lacks."""
        columns = [r["name"] for r in self.db.execute("PRAGMA table_info(trips)")]
        if "reserve_limit" not in columns:
            self.db.execute("ALTER TABLE trips ADD COLUMN reserve_limit INTEGER")

    @contextlib.contextmanager
    def transaction(self):
        """One change at a time; all of it is saved, or none of it."""
        with self.lock, self.db:
            yield self.db

    def now(self):
        try:
            with open(os.path.join(self.data_dir, "now.txt"), encoding="utf-8") as f:
                self.last_set_time = parse_time(f.read())
            return self.last_set_time
        except FileNotFoundError:
            self.last_set_time = None
        except (OSError, ValueError):
            # Perhaps caught half-written: better the last good value than the real time.
            if self.last_set_time is not None:
                return self.last_set_time
            self.log_error("now.txt could not be read; using the real time")
        return dt.datetime.now(UTC).timestamp()

    def local(self, seconds):
        return dt.datetime.fromtimestamp(seconds, self.config["tz"])

    def format_time(self, seconds):
        """A time as written in emails: the club's time zone, 24-hour clock."""
        t = self.local(seconds)
        return f"{t:%A} {t.day} {t:%B %Y} at {t:%H:%M}"

    def log_error(self, message, with_traceback=False):
        stamp = dt.datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
        text = f"{stamp} {message}\n"
        if with_traceback:
            text += traceback.format_exc()
        with self.lock, open(os.path.join(self.data_dir, "error.log"), "a", encoding="utf-8") as f:
            f.write(text)

    def record(self, action, by_id=None, member_id=None, trip_id=None):
        self.db.execute("INSERT INTO log (at, by_id, action, member_id, trip_id) VALUES (?,?,?,?,?)",
                        (self.now(), by_id, action, member_id, trip_id))

    def member(self, member_id):
        return self.db.execute("SELECT * FROM members WHERE id=?", (member_id,)).fetchone()

    def trip(self, trip_id):
        return self.db.execute("SELECT * FROM trips WHERE id=?", (trip_id,)).fetchone()
