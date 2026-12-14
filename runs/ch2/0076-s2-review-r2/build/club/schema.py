"""The database tables, as a series of upgrades.

To change the stored data, add a step to the END of MIGRATIONS. Never edit a
step that has been released: installations that already ran it will not run it
again. The database remembers how many steps it has had.
"""

MIGRATIONS = [
    # 1: the first release.
    """
    CREATE TABLE IF NOT EXISTS members (
        id        INTEGER PRIMARY KEY AUTOINCREMENT,
        email     TEXT NOT NULL UNIQUE COLLATE NOCASE,
        name      TEXT NOT NULL,
        phone     TEXT NOT NULL DEFAULT '',
        organiser INTEGER NOT NULL DEFAULT 0
    );
    CREATE TABLE IF NOT EXISTS login_tokens (
        token_hash TEXT PRIMARY KEY,
        member_id  INTEGER NOT NULL REFERENCES members(id) ON DELETE CASCADE,
        expires_at INTEGER NOT NULL
    );
    CREATE TABLE IF NOT EXISTS sessions (
        session_hash TEXT PRIMARY KEY,
        member_id    INTEGER NOT NULL REFERENCES members(id) ON DELETE CASCADE,
        last_used_at INTEGER NOT NULL
    );
    CREATE TABLE IF NOT EXISTS trips (
        id        INTEGER PRIMARY KEY AUTOINCREMENT,
        title     TEXT NOT NULL,
        starts_at INTEGER NOT NULL,
        places    INTEGER NOT NULL,
        cancelled INTEGER NOT NULL DEFAULT 0
    );
    CREATE TABLE IF NOT EXISTS signups (
        trip_id   INTEGER NOT NULL REFERENCES trips(id) ON DELETE CASCADE,
        member_id INTEGER NOT NULL REFERENCES members(id) ON DELETE CASCADE,
        status    TEXT NOT NULL CHECK (status IN ('going', 'waiting')),
        seq       INTEGER NOT NULL,  -- order within the status, lowest first
        reminded  INTEGER NOT NULL DEFAULT 0,
        PRIMARY KEY (trip_id, member_id)
    );
    CREATE TABLE IF NOT EXISTS outbox (
        id        INTEGER PRIMARY KEY AUTOINCREMENT,
        recipient TEXT NOT NULL,
        subject   TEXT NOT NULL,
        body      TEXT NOT NULL,
        kind      TEXT NOT NULL
    );
    """,
    # 2: former members, trip details, fixed-length sessions, limits on login
    # links, and the record of organisers' actions.
    """
    ALTER TABLE members ADD COLUMN former INTEGER NOT NULL DEFAULT 0;
    ALTER TABLE trips ADD COLUMN meeting_place TEXT NOT NULL DEFAULT '';
    ALTER TABLE trips ADD COLUMN description TEXT NOT NULL DEFAULT '';
    ALTER TABLE sessions RENAME COLUMN last_used_at TO created_at;
    CREATE TABLE login_requests (
        address      TEXT NOT NULL,  -- lower case
        requested_at INTEGER NOT NULL
    );
    CREATE TABLE audit_log (
        id         INTEGER PRIMARY KEY AUTOINCREMENT,
        at         INTEGER NOT NULL,
        actor_id   INTEGER,          -- empty when the server did it itself
        actor_name TEXT NOT NULL,
        action     TEXT NOT NULL,
        member_id  INTEGER,
        trip_id    INTEGER,
        details    TEXT NOT NULL     -- JSON
    );
    """,
]
