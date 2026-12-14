"""Who is in the group. Only treasurers reach these (see the routes in web.py)."""

from . import validate
from .errors import Refused


def ensure_first_treasurer(db, address):
    """Seed an empty database. False if it is empty and the address is unusable."""
    if db.execute("SELECT 1 FROM members LIMIT 1").fetchone():
        return True
    if not validate.is_email(address):
        return False
    db.execute(
        "INSERT INTO members (email, name, treasurer) VALUES (?, 'Treasurer', 1)", (address,)
    )
    return True


def list_members(req):
    rows = req.db.execute("SELECT * FROM members WHERE active = 1 ORDER BY id")
    return 200, {"members": [
        {"id": r["id"], "email": r["email"], "name": r["name"], "treasurer": bool(r["treasurer"])}
        for r in rows
    ]}


def add(req):
    address = validate.email(req.body)
    name = validate.text(req.body, "name", 100).strip()
    treasurer = validate.flag(req.body, "treasurer")
    existing = req.db.execute("SELECT * FROM members WHERE email = ?", (address,)).fetchone()
    if existing and existing["active"]:
        raise Refused(409, "Someone with that email address is already a member")
    if existing:
        # A returning member gets their old record, and so their old claims, back.
        req.db.execute(
            "UPDATE members SET email = ?, name = ?, treasurer = ?, active = 1 WHERE id = ?",
            (address, name, treasurer, existing["id"]),
        )
        return 201, {"id": existing["id"]}
    cursor = req.db.execute(
        "INSERT INTO members (email, name, treasurer) VALUES (?, ?, ?)",
        (address, name, treasurer),
    )
    return 201, {"id": cursor.lastrowid}


def remove(req, member_id):
    member = req.db.execute(
        "SELECT * FROM members WHERE id = ? AND active = 1", (member_id,)
    ).fetchone()
    if not member:
        raise Refused(404, "No such member")
    if member["treasurer"]:
        treasurers = req.db.execute(
            "SELECT COUNT(*) FROM members WHERE treasurer = 1 AND active = 1"
        ).fetchone()[0]
        if treasurers == 1:
            raise Refused(409, "You cannot remove the only treasurer; add another first")
    req.db.execute("UPDATE members SET active = 0 WHERE id = ?", (member_id,))
    req.db.execute("DELETE FROM sessions WHERE member_id = ?", (member_id,))
    req.db.execute("DELETE FROM login_tokens WHERE member_id = ?", (member_id,))
    return 200, {}
