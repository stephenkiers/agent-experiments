"""Reading back who did what, and when."""
from . import clock, validate

PAGE = 200


def listing(ctx, query):
    """Newest first. Narrow with trip_id or member_id; page back with before."""
    where, values = [], []
    for name, condition in (
        ("trip_id", "history.trip_id = ?"),
        ("member_id", "history.member_id = ?"),
        ("before", "history.id < ?"),
    ):
        if name in query:
            where.append(condition)
            values.append(validate.number(query[name], name))
    rows = ctx.db.execute(
        "SELECT history.*, actor.name AS actor_name, subject.name AS member_name, "
        "trips.title AS trip_title FROM history "
        "LEFT JOIN members AS actor ON actor.id = history.actor_id "
        "LEFT JOIN members AS subject ON subject.id = history.member_id "
        "LEFT JOIN trips ON trips.id = history.trip_id "
        f"{'WHERE ' + ' AND '.join(where) if where else ''} "
        "ORDER BY history.id DESC LIMIT ?",
        (*values, PAGE),
    )
    return {"history": [{**dict(row), "at": clock.to_iso(row["at"])} for row in rows]}
