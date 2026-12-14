"""Adding, listing and removing members."""

from . import validation
from .errors import Refused


def ensure_first_treasurer(db, address: str) -> None:
    """On the very first start, create the treasurer who can then add everyone else.

    Does nothing once any member exists, so a restart never undoes later changes.
    """
    if db.execute("SELECT 1 FROM members LIMIT 1").fetchone():
        return
    address = address.strip()
    if not validation.is_email(address):
        raise SystemExit("TREASURER_EMAIL must be set to an email address on the first start")
    db.execute(
        "INSERT INTO members (email, email_key, name, treasurer) VALUES (?, ?, 'Treasurer', 1)",
        (address, address.casefold()),
    )


def add(app, request):
    address = validation.email(request.body)
    name = validation.text(request.body, "name", 100).strip()
    treasurer = request.body.get("treasurer", False)
    if not isinstance(treasurer, bool):
        raise Refused(400, "'treasurer' must be true or false")

    existing = app.db.execute(
        "SELECT id, active FROM members WHERE email_key = ?", (address.casefold(),)
    ).fetchone()
    if existing and existing["active"]:
        raise Refused(409, "There is already a member with that email address")
    if existing:
        # Someone coming back keeps their id, and so their past claims.
        app.db.execute(
            "UPDATE members SET email = ?, name = ?, treasurer = ?, active = 1 WHERE id = ?",
            (address, name, treasurer, existing["id"]),
        )
        return 201, {"id": existing["id"]}
    added = app.db.execute(
        "INSERT INTO members (email, email_key, name, treasurer) VALUES (?, ?, ?, ?)",
        (address, address.casefold(), name, treasurer),
    )
    return 201, {"id": added.lastrowid}


def list_all(app, request):
    rows = app.db.execute("SELECT id, email, name, treasurer FROM members WHERE active ORDER BY id")
    return 200, {"members": [{**dict(row), "treasurer": bool(row["treasurer"])} for row in rows]}


def remove(app, request, member_id):
    # This also guarantees there is always at least one treasurer.
    if member_id == request.member["id"]:
        raise Refused(409, "You cannot remove yourself. Ask another treasurer to do it.")
    removed = app.db.execute("UPDATE members SET active = 0 WHERE id = ? AND active", (member_id,))
    if not removed.rowcount:
        raise Refused(404, "No such member")
    app.db.execute("DELETE FROM sessions WHERE member_id = ?", (member_id,))
    app.db.execute("DELETE FROM login_tokens WHERE member_id = ?", (member_id,))
    return 200, {}
