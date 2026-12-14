"""The club's membership list."""

from . import notices, trips, validate
from .errors import Refused


def _insert(db, email, name, phone, organiser):
    return db.execute(
        "INSERT INTO members (email, name, phone, organiser) VALUES (?, ?, ?, ?)",
        (email, name, phone, organiser),
    ).lastrowid


def _find_by_email(db, email):
    return db.execute(
        "SELECT * FROM members WHERE email = ? AND removed = 0", (email,)
    ).fetchone()


def ensure_organiser(db, email):
    """At start-up: if the club has no organiser, make `email` one."""
    if db.execute("SELECT 1 FROM members WHERE organiser = 1 AND removed = 0").fetchone():
        return
    if not email:
        raise SystemExit("Set ORGANISER_EMAIL to the first organiser's email address.")
    try:
        email = validate.email({"email": email})
    except Refused:
        raise SystemExit("ORGANISER_EMAIL is not an email address.") from None
    member = _find_by_email(db, email)
    if member:
        db.execute("UPDATE members SET organiser = 1 WHERE id = ?", (member["id"],))
    else:
        _insert(db, email, "Organiser", "", True)


def add(request):
    db, body = request.db, request.body
    email = validate.email(body)
    name = validate.text(body, "name")
    phone = validate.text(body, "phone", limit=50, required=False)
    organiser = validate.boolean(body, "organiser", default=False)
    if _find_by_email(db, email):
        raise Refused(409, "there is already a member with that email address")
    member_id = _insert(db, email, name, phone, organiser)
    notices.welcome(db, _find_by_email(db, email))
    return 201, {"id": member_id}


def list_all(request):
    rows = request.db.execute(
        "SELECT * FROM members WHERE removed = 0 ORDER BY name COLLATE NOCASE, id"
    )
    return 200, {"members": [
        {"id": row["id"], "email": row["email"], "name": row["name"],
         "phone": row["phone"], "organiser": bool(row["organiser"])}
        for row in rows
    ]}


def remove(request, member_id):
    db = request.db
    member = db.execute(
        "SELECT * FROM members WHERE id = ? AND removed = 0", (member_id,)
    ).fetchone()
    if not member:
        raise Refused(404, "no such member")
    # This also means there is always at least one organiser left.
    if member["id"] == request.member["id"]:
        raise Refused(409, "you cannot remove yourself; ask another organiser")

    lost = trips.withdraw_everywhere(db, member["id"], request.now)
    db.execute("UPDATE members SET removed = 1 WHERE id = ?", (member["id"],))
    db.execute("DELETE FROM sessions WHERE member_id = ?", (member["id"],))
    db.execute("DELETE FROM login_tokens WHERE member_id = ?", (member["id"],))
    notices.removed(db, member, lost)
    return 200, {}
