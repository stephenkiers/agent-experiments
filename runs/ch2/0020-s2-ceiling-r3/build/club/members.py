"""The club's members, and the organisers' record of who did what."""
from . import bookings
from .clock import parse, stored
from .errors import Refusal


def normalise_email(text):
    """Addresses are compared ignoring case and spaces."""
    return "".join(text.split()).lower()


def valid_email(text):
    local, at, domain = text.rpartition("@")
    return bool(local and at and domain) and len(text) <= 254 and "@" not in local


def get(conn, member_id):
    return conn.execute("SELECT * FROM members WHERE id = ?", (member_id,)).fetchone()


def active(conn, member_id):
    row = get(conn, member_id)
    if row is None or not row["active"]:
        raise Refusal("We could not find that member in the club.", 404)
    return row


def by_email(conn, email):
    return conn.execute("SELECT * FROM members WHERE email = ?",
                        (normalise_email(email),)).fetchone()


def record(club, conn, by, action, member=None, trip_id=None):
    conn.execute("INSERT INTO log (at, by, action, member, trip_id) VALUES (?, ?, ?, ?, ?)",
                 (stored(club.clock.now()), by["email"], action,
                  member["email"] if member else None, trip_id))


def add(club, conn, by, email, name, phone, organiser):
    email = normalise_email(email)
    if not valid_email(email):
        raise Refusal("That does not look like an email address.")
    old = by_email(conn, email)
    if old and old["active"]:
        raise Refusal("There is already a member with that email address.", 409)
    if old:  # someone coming back keeps their history
        conn.execute("UPDATE members SET name = ?, phone = ?, organiser = ?, active = 1 "
                     "WHERE id = ?", (name, phone, int(organiser), old["id"]))
        member_id = old["id"]
    else:
        member_id = conn.execute(
            "INSERT INTO members (email, name, phone, organiser, active) VALUES (?, ?, ?, ?, 1)",
            (email, name, phone, int(organiser))).lastrowid
    record(club, conn, by, "added member", get(conn, member_id))
    return member_id


def remove(club, conn, by, member_id):
    """Switch a member off. Past trips keep them; future places are passed on."""
    member = get(conn, member_id)
    if member is None:
        raise Refusal("We could not find that member in the club.", 404)
    if not member["active"]:
        return
    if member["organiser"]:
        others = conn.execute("SELECT COUNT(*) FROM members WHERE organiser AND active "
                              "AND id != ?", (member_id,)).fetchone()[0]
        if not others:
            raise Refusal("The club must keep at least one organiser.", 409)

    conn.execute("UPDATE members SET active = 0 WHERE id = ?", (member_id,))
    for table in ("sessions", "login_links"):
        conn.execute(f"DELETE FROM {table} WHERE member_id = ?", (member_id,))

    now = club.clock.now()
    future = [t for t in conn.execute("SELECT * FROM trips").fetchall()
              if parse(t["starts_at"]) > now]
    for trip in future:
        conn.execute("DELETE FROM contacts WHERE trip_id = ? AND member_id = ?",
                     (trip["id"], member_id))
        freed = conn.execute("DELETE FROM bookings WHERE trip_id = ? AND member_id = ?",
                             (trip["id"], member_id)).rowcount
        if freed:
            bookings.bring_up_to_date(club, conn, trip["id"])
    record(club, conn, by, "removed member", member)
