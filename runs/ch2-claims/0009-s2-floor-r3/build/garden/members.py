"""Who belongs to the group. Removed members are kept, inactive, so their claims stay on record."""

from . import validate
from .errors import Conflict, NotFound, Refused


class SetupError(Exception):
    pass


def ensure_first_treasurer(conn, address):
    """On the very first start, create the treasurer. Later starts change nothing."""
    if conn.execute("SELECT 1 FROM members LIMIT 1").fetchone():
        return
    try:
        address = validate.email({"email": address})
    except Refused:
        raise SetupError("Set TREASURER_EMAIL to the first treasurer's email address.") from None
    conn.execute("INSERT INTO members (email, name, treasurer) VALUES (?, 'Treasurer', 1)",
                 (address,))


def add(request):
    address = validate.email(request.body)
    name = validate.text(request.body, "name", 100).strip()
    treasurer = request.body.get("treasurer", False)
    if not isinstance(treasurer, bool):
        raise Refused("'treasurer' must be true or false")

    conn = request.conn
    existing = conn.execute("SELECT * FROM members WHERE email = ?", (address,)).fetchone()
    if existing and existing["active"]:
        raise Conflict("There is already a member with that email address")
    if existing:  # someone who left and has come back keeps their id and history
        conn.execute("UPDATE members SET name = ?, treasurer = ?, active = 1 WHERE id = ?",
                     (name, treasurer, existing["id"]))
        return 201, {"id": existing["id"]}
    cursor = conn.execute("INSERT INTO members (email, name, treasurer) VALUES (?, ?, ?)",
                          (address, name, treasurer))
    return 201, {"id": cursor.lastrowid}


def list_all(request):
    rows = request.conn.execute("SELECT * FROM members WHERE active ORDER BY name, id")
    return 200, {"members": [
        {"id": row["id"], "email": row["email"], "name": row["name"],
         "treasurer": bool(row["treasurer"])} for row in rows]}


def remove(request, member_id):
    conn = request.conn
    member = conn.execute("SELECT * FROM members WHERE id = ? AND active", (member_id,)).fetchone()
    if not member:
        raise NotFound("No such member")
    if member["treasurer"]:
        treasurers = conn.execute(
            "SELECT COUNT(*) FROM members WHERE treasurer AND active").fetchone()[0]
        if treasurers == 1:
            raise Conflict("The only treasurer cannot be removed. Add another one first.")
    conn.execute("UPDATE members SET active = 0 WHERE id = ?", (member_id,))
    conn.execute("DELETE FROM sessions WHERE member_id = ?", (member_id,))
    conn.execute("DELETE FROM login_tokens WHERE member_id = ?", (member_id,))
    return 200, {}
