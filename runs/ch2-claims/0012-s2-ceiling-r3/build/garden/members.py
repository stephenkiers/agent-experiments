"""Who is in the group. Removed members are kept: the group may still owe them."""

import re

from . import validate
from .errors import Refusal


def looks_like_email(value):
    return isinstance(value, str) and bool(
        re.fullmatch(r"[^\s@,;<>\"]+@[^\s@,;<>\"]+", value.strip())
    ) and len(value) <= 254


def normalise_email(value):
    if not looks_like_email(value):
        raise Refusal("Please give an email address.", "email")
    return validate.text(value.strip().lower(), "email", "the email address", 254)


def get(db, member_id):
    return db.one("SELECT * FROM members WHERE id = ?", member_id)


def find_active(db, email):
    return db.one("SELECT * FROM members WHERE email = ? AND active", email)


def treasurers(db):
    return db.all("SELECT * FROM members WHERE treasurer AND active ORDER BY id")


def create_first_treasurer(db, email):
    """Only on the very first start, when there is nobody at all."""
    if not db.one("SELECT 1 FROM members"):
        db.run(
            "INSERT INTO members (email, name, treasurer, examiner) VALUES (?, 'Treasurer', 1, 0)",
            normalise_email(email),
        )


def _flag(data, name):
    value = data.get(name)
    if value is None:
        return False
    if not isinstance(value, bool):
        raise Refusal(f"'{name}' must be true or false.", name)
    return value


def add(app, request):
    data = request.data
    email = normalise_email(data.get("email"))
    name = validate.text(data.get("name"), "name", "a name", 100).strip()
    treasurer, examiner = _flag(data, "treasurer"), _flag(data, "examiner")
    if treasurer and examiner:
        raise Refusal("The examiner must be independent, so cannot also be a treasurer.", "examiner")

    existing = app.db.one("SELECT * FROM members WHERE email = ?", email)
    if existing and existing["active"]:
        raise Refusal("Someone with that email address is already a member.", "email", 409)
    if existing:  # Someone coming back keeps their old claims.
        app.db.run(
            "UPDATE members SET name = ?, treasurer = ?, examiner = ?, active = 1 WHERE id = ?",
            name, treasurer, examiner, existing["id"],
        )
        return 201, {"id": existing["id"]}
    cursor = app.db.run(
        "INSERT INTO members (email, name, treasurer, examiner) VALUES (?, ?, ?, ?)",
        email, name, treasurer, examiner,
    )
    return 201, {"id": cursor.lastrowid}


def remove(app, request):
    member_id = request.params["id"]
    member = None
    if re.fullmatch(r"[0-9]{1,12}", member_id):
        member = get(app.db, int(member_id))
    if not member or not member["active"]:
        raise Refusal("There is no member with that number.", status=404)
    if member["treasurer"] and len(treasurers(app.db)) == 1:
        raise Refusal("This is the only treasurer. Add another before removing this one.", status=409)
    app.db.run("UPDATE members SET active = 0 WHERE id = ?", member["id"])
    app.db.run("DELETE FROM sessions WHERE member_id = ?", member["id"])
    app.db.run("DELETE FROM login_tokens WHERE member_id = ?", member["id"])
    return 200, {}
