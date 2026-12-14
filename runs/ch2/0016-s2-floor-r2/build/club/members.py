"""The membership list."""
from . import messages, trips, validation
from .errors import Refused


def _insert(conn, email, name, phone, organiser):
    cursor = conn.execute(
        "INSERT INTO members (email, name, phone, organiser) VALUES (?, ?, ?, ?)",
        (email, name, phone, organiser))
    return cursor.lastrowid


def has_organiser(conn):
    return conn.execute(
        "SELECT 1 FROM members WHERE organiser = 1 AND removed = 0").fetchone() is not None


def ensure_first_organiser(conn, address):
    """Create (or promote) the first organiser if the club has none."""
    if has_organiser(conn):
        return
    email = validation.email({"email": address})
    updated = conn.execute(
        "UPDATE members SET organiser = 1 WHERE email = ? AND removed = 0", (email,))
    if not updated.rowcount:
        _insert(conn, email, email.partition("@")[0], "", True)


def add(conn, data):
    email = validation.email(data)
    name = validation.text(data, "name")
    phone = validation.text(data, "phone", required=False, limit=40)
    organiser = validation.boolean(data, "organiser", False)
    if conn.execute("SELECT 1 FROM members WHERE email = ? AND removed = 0",
                    (email,)).fetchone():
        raise Refused(409, "there is already a member with that email address")
    member_id = _insert(conn, email, name, phone, organiser)
    messages.welcome(conn, {"email": email, "name": name})
    return member_id


def list_all(conn):
    rows = conn.execute("SELECT * FROM members WHERE removed = 0 ORDER BY name, id")
    return [{"id": row["id"], "email": row["email"], "name": row["name"],
             "phone": row["phone"], "organiser": bool(row["organiser"])}
            for row in rows]


def remove(conn, now, member_id):
    member = conn.execute(
        "SELECT * FROM members WHERE id = ? AND removed = 0", (member_id,)).fetchone()
    if member is None:
        raise Refused(404, "no such member")
    conn.execute("UPDATE members SET removed = 1 WHERE id = ?", (member_id,))
    if not has_organiser(conn):
        raise Refused(409, "the club must keep at least one organiser")  # rolls back
    trips.release_places(conn, now, member_id)
    conn.execute("DELETE FROM tokens WHERE member_id = ?", (member_id,))
    messages.removed(conn, member)
