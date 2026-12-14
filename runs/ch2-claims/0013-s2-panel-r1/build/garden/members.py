"""The membership list."""

from . import fields, mail
from .errors import Refused


def find_by_email(db, address):
    return db.execute("SELECT * FROM members WHERE email_key = ?",
                      (address.casefold(),)).fetchone()


def get_active(db, member_id):
    row = db.execute("SELECT * FROM members WHERE id = ? AND active", (member_id,)).fetchone()
    if row is None:
        raise Refused(404, "no such member")
    return row


def treasurers(db):
    return db.execute("SELECT * FROM members WHERE treasurer AND active ORDER BY id").fetchall()


def create_first_treasurer(db, address):
    """Only on a brand new database: later changes to the list are never undone."""
    if db.execute("SELECT 1 FROM members").fetchone():
        return
    if not address:
        raise SystemExit("Set TREASURER_EMAIL to the first treasurer's address.")
    address = fields.email(address)
    db.execute("INSERT INTO members (email, email_key, name, treasurer) VALUES (?, ?, ?, 1)",
               (address, address.casefold(), address.split("@")[0]))


def tell_other_treasurers(app, actor, subject, body):
    """So that use of treasurer powers gets noticed."""
    for treasurer in treasurers(app.db):
        if treasurer["id"] != actor["id"]:
            mail.queue(app.db, treasurer["email"], "notice", subject, body)


def _roles(body, treasurer=False, examiner=False):
    treasurer = fields.flag(body.get("treasurer", treasurer), "treasurer")
    examiner = fields.flag(body.get("examiner", examiner), "examiner")
    if treasurer and examiner:
        raise Refused(400, "the examiner cannot also be a treasurer")
    return treasurer, examiner


def _end_access(db, member_id):
    db.execute("DELETE FROM sessions WHERE member_id = ?", (member_id,))
    db.execute("DELETE FROM login_tokens WHERE member_id = ?", (member_id,))


def add(app, request):
    request.require_treasurer()
    address = fields.email(request.body.get("email"))
    name = fields.text(request.body.get("name"), "name", 100).strip()
    treasurer, examiner = _roles(request.body)

    existing = find_by_email(app.db, address)
    if existing and existing["active"]:
        raise Refused(409, "there is already a member with that email address")
    values = (address, address.casefold(), name, treasurer, examiner)
    if existing:  # someone coming back keeps their number and their old claims
        member_id = existing["id"]
        app.db.execute("UPDATE members SET email = ?, email_key = ?, name = ?, treasurer = ?,"
                       " examiner = ?, active = 1 WHERE id = ?", (*values, member_id))
    else:
        member_id = app.db.execute(
            "INSERT INTO members (email, email_key, name, treasurer, examiner)"
            " VALUES (?, ?, ?, ?, ?)", values).lastrowid
    if treasurer:
        tell_other_treasurers(app, request.member, "New treasurer",
                              f"{request.member['name']} made {name} ({address}) a treasurer.")
    return 201, {"id": member_id}


def change(app, request, member_id):
    """Correct a name or address, or give or take away a role."""
    request.require_treasurer()
    member = get_active(app.db, member_id)
    body = request.body
    address = fields.email(body["email"]) if "email" in body else member["email"]
    name = fields.text(body["name"], "name", 100).strip() if "name" in body else member["name"]
    treasurer, examiner = _roles(body, bool(member["treasurer"]), bool(member["examiner"]))

    other = find_by_email(app.db, address)
    if other and other["id"] != member_id:
        raise Refused(409, "that email address belongs to another member, or a former one")
    if member["treasurer"] and not treasurer and len(treasurers(app.db)) == 1:
        raise Refused(409, "the last treasurer must stay a treasurer")

    app.db.execute("UPDATE members SET email = ?, email_key = ?, name = ?, treasurer = ?,"
                   " examiner = ? WHERE id = ?",
                   (address, address.casefold(), name, treasurer, examiner, member_id))
    role_changed = (treasurer, examiner) != (member["treasurer"], member["examiner"])
    if role_changed or address.casefold() != member["email_key"]:
        _end_access(app.db, member_id)
    if treasurer != member["treasurer"] or (treasurer and address != member["email"]):
        verb = "is now" if treasurer else "is no longer"
        tell_other_treasurers(app, request.member, "Treasurers changed",
                              f"{request.member['name']} changed the treasurers: "
                              f"{name} ({address}) {verb} a treasurer.")
    return 200, {"id": member_id}


def remove(app, request, member_id):
    request.require_treasurer()
    member = get_active(app.db, member_id)
    if member["treasurer"] and len(treasurers(app.db)) == 1:
        raise Refused(409, "the last treasurer cannot be removed")
    app.db.execute("UPDATE members SET active = 0, treasurer = 0, examiner = 0 WHERE id = ?",
                   (member_id,))
    _end_access(app.db, member_id)
    if member["treasurer"]:
        tell_other_treasurers(app, request.member, "Treasurer removed",
                              f"{request.member['name']} removed the treasurer {member['name']}.")
    return 200, {}


def listing(app, request):
    request.require_reader()
    rows = app.db.execute("SELECT * FROM members ORDER BY id").fetchall()
    return 200, {"members": [
        {"id": row["id"], "email": row["email"], "name": row["name"],
         "treasurer": bool(row["treasurer"]), "examiner": bool(row["examiner"]),
         "removed": not row["active"]} for row in rows]}
