"""Members and their roles: ordinary member, treasurer or independent examiner."""

import re

from . import notices
from .errors import Refusal, invalid

_EMAIL = re.compile(r"[^@\s,;<>\"]+@[^@\s,;<>\"]+")


def email_key(email):
    return email.strip().casefold()


def check_email(value):
    if not isinstance(value, str) or not _EMAIL.fullmatch(value.strip()) or len(value) > 254:
        raise invalid("email", "Give a valid email address.")
    return value.strip()


def _check_name(value):
    if not isinstance(value, str) or not value.strip() or len(value) > 200 \
            or not value.strip().isprintable():
        raise invalid("name", "Give the member's name, on one line.")
    return value.strip()


def _check_flag(data, key, default):
    value = data.get(key)
    if value is None:
        return default
    if not isinstance(value, bool):
        raise invalid(key, f"{key} must be true or false.")
    return value


def find(db, member_id):
    return db.one("SELECT * FROM members WHERE id = ?", member_id)


def find_by_email(db, email):
    return db.one("SELECT * FROM members WHERE email_key = ?", email_key(email))


def active_treasurers(db):
    return db.all("SELECT * FROM members WHERE treasurer AND NOT removed ORDER BY id")


def as_json(member):
    return {
        "id": member["id"],
        "name": member["name"],
        "email": member["email"],
        "treasurer": bool(member["treasurer"]),
        "examiner": bool(member["examiner"]),
        "removed": bool(member["removed"]),
    }


def create_first_treasurer(db, email):
    email = email.strip()
    db.run(
        "INSERT INTO members (email, email_key, name, treasurer) VALUES (?,?,?,1)",
        email, email_key(email), email,
    )


def log_out_everywhere(db, member_id):
    """End the person's sessions and cancel any unused login link."""
    db.run("DELETE FROM sessions WHERE member_id = ?", member_id)
    db.run("DELETE FROM login_tokens WHERE member_id = ?", member_id)


def add(app, actor, data):
    """Add a member. Adding a removed person's address brings the same person back."""
    db = app.db
    email = check_email(data.get("email"))
    name = _check_name(data.get("name"))
    treasurer = _check_flag(data, "treasurer", False)
    examiner = _check_flag(data, "examiner", False)
    _check_roles(treasurer, examiner)

    existing = find_by_email(db, email)
    if existing and not existing["removed"]:
        raise Refusal(409, "There is already a member with that email address.", "email")
    if existing:
        member_id = existing["id"]
        db.run(
            "UPDATE members SET email = ?, name = ?, treasurer = ?, examiner = ?, removed = 0 "
            "WHERE id = ?", email, name, treasurer, examiner, member_id,
        )
    else:
        member_id = db.run(
            "INSERT INTO members (email, email_key, name, treasurer, examiner) VALUES (?,?,?,?,?)",
            email, email_key(email), name, treasurer, examiner,
        ).lastrowid
    if treasurer:
        _tell_treasurers(app, actor, find(db, member_id), "has been made a treasurer")
    return member_id


def update(app, actor, member_id, data):
    """Correct a name or email address, or change a role."""
    db = app.db
    member = find(db, member_id)
    if not member:
        raise Refusal(404, "There is no such member.")

    name = _check_name(data["name"]) if "name" in data else member["name"]
    email = check_email(data["email"]) if "email" in data else member["email"]
    treasurer = _check_flag(data, "treasurer", bool(member["treasurer"]))
    examiner = _check_flag(data, "examiner", bool(member["examiner"]))
    _check_roles(treasurer, examiner)

    if member["removed"] and (treasurer or examiner):
        raise Refusal(409, "This person has been removed. Add them again before giving them a role.")
    other = find_by_email(db, email)
    if other and other["id"] != member_id:
        raise Refusal(409, "That email address belongs to someone else.", "email")
    role_changed = treasurer != bool(member["treasurer"])
    if role_changed and not treasurer:
        _keep_one_treasurer(db)

    details_changed = (name, email) != (member["name"], member["email"])
    db.run(
        "UPDATE members SET name = ?, email = ?, email_key = ?, treasurer = ?, examiner = ? "
        "WHERE id = ?", name, email, email_key(email), treasurer, examiner, member_id,
    )
    if role_changed or details_changed:
        log_out_everywhere(db, member_id)
        app.mailer.forget_unsent_login_links(member["email"])
    updated = find(db, member_id)
    if role_changed:
        what = "has been made a treasurer" if treasurer else "is no longer a treasurer"
        _tell_treasurers(app, actor, updated, what)
    return as_json(updated)


def remove(app, actor, member_id):
    """Remove a member. Their claims and name stay; they can no longer log in."""
    db = app.db
    member = find(db, member_id)
    if not member or member["removed"]:
        raise Refusal(404, "There is no such member.")
    if member["treasurer"]:
        _keep_one_treasurer(db)
    db.run("UPDATE members SET removed = 1, treasurer = 0, examiner = 0 WHERE id = ?", member_id)
    log_out_everywhere(db, member_id)
    app.mailer.forget_unsent_login_links(member["email"])
    if member["treasurer"]:
        _tell_treasurers(app, actor, member, "has been removed as a treasurer and member")


def _check_roles(treasurer, examiner):
    if treasurer and examiner:
        raise invalid("examiner", "The examiner cannot also be a treasurer.")


def _keep_one_treasurer(db):
    if len(active_treasurers(db)) <= 1:
        raise Refusal(409, "There must always be at least one treasurer.")


def _tell_treasurers(app, actor, affected, what):
    """Tell every treasurer, and the person affected, about a change of treasurers."""
    recipients = {t["id"]: t for t in active_treasurers(app.db)}
    recipients[affected["id"]] = affected
    for recipient in recipients.values():
        notices.treasurer_change(app.mailer, recipient, affected, what, actor)
