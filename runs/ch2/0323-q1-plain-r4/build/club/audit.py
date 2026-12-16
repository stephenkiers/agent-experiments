"""The record of what organisers did, and when."""


def record(app, now, actor, action, member=None, trip_id=None):
    app.store.run(
        "INSERT INTO log (at, by, action, member, trip_id) VALUES (?, ?, ?, ?, ?)",
        now, actor["email"], action, member["email"] if member else None, trip_id,
    )
