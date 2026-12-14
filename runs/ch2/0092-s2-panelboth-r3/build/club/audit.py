"""The organisers' log of who did what, and when. It is never trimmed."""


def record(tx, action, by=None, member=None, trip_id=None):
    """`by` and `member` are member rows (or None); `by` is None for automatic actions."""
    tx.run("INSERT INTO log (at, by, action, member, trip_id) VALUES (?, ?, ?, ?, ?)",
           tx.now, by and by["email"], action, member and member["email"], trip_id)


def entries(tx):
    return [dict(row) for row in
            tx.all("SELECT at, by, action, member, trip_id FROM log ORDER BY id")]
