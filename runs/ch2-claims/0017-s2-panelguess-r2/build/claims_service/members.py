"""The member list and who holds which role."""

import re

from . import auth, mail
from .errors import Refused, bad_request, conflict, not_found

_EMAIL = re.compile(r"[^@\s,;<>\"]+@[^@\s,;<>\"]+")


def display_name(member):
    return member["name"] or member["email"]


def current(ctx, member_id):
    """The member with this id, unless removed."""
    return ctx.db.execute(
        "SELECT * FROM members WHERE id = ? AND removed = 0", (member_id,)
    ).fetchone()


def by_id(ctx, member_id):
    """Any member, including removed ones: their claims live on."""
    return ctx.db.execute("SELECT * FROM members WHERE id = ?", (member_id,)).fetchone()


def find_by_email(ctx, email):
    return ctx.db.execute(
        "SELECT * FROM members WHERE email_key = ? AND removed = 0", (email.strip().casefold(),)
    ).fetchone()


def treasurers(ctx):
    return ctx.db.execute(
        "SELECT * FROM members WHERE treasurer = 1 AND removed = 0 ORDER BY id"
    ).fetchall()


def _valid_email(value):
    email = value.strip() if isinstance(value, str) else ""
    if len(email) > 254 or not email.isprintable() or not _EMAIL.fullmatch(email):
        raise bad_request("Give a valid email address.")
    return email


def _valid_name(value):
    name = value.strip() if isinstance(value, str) else ""
    if not name or len(name) > 100 or not name.isprintable():
        raise bad_request("Give a name of up to 100 characters.")
    return name


def _flag(data, field, default):
    value = data.get(field)
    if value is None:
        return default
    if not isinstance(value, bool):
        raise bad_request(f"{field} must be true or false.")
    return value


def _check_roles(treasurer, examiner):
    if treasurer and examiner:
        raise bad_request("The independent examiner cannot also be a treasurer.")


def ensure_first_treasurer(ctx, email):
    if ctx.db.execute("SELECT 1 FROM members").fetchone():
        return True
    try:
        email = _valid_email(email)
    except Refused:
        return False
    ctx.db.execute(
        "INSERT INTO members (email, email_key, treasurer) VALUES (?, ?, 1)",
        (email, email.casefold()),
    )
    return True


def listing(ctx):
    rows = ctx.db.execute("SELECT * FROM members WHERE removed = 0 ORDER BY id")
    return [
        {
            "id": row["id"],
            "email": row["email"],
            "name": display_name(row),
            "treasurer": bool(row["treasurer"]),
            "examiner": bool(row["examiner"]),
        }
        for row in rows
    ]


def add(ctx, actor, data):
    """Add a member. Someone removed earlier comes back as the same member."""
    email = _valid_email(data.get("email"))
    name = _valid_name(data.get("name"))
    treasurer = _flag(data, "treasurer", False)
    examiner = _flag(data, "examiner", False)
    _check_roles(treasurer, examiner)
    if find_by_email(ctx, email):
        raise conflict("A member with that email address already exists.")

    former = ctx.db.execute(
        "SELECT id FROM members WHERE email_key = ? AND removed = 1 ORDER BY id DESC",
        (email.casefold(),),
    ).fetchone()
    values = (email, email.casefold(), name, treasurer, examiner)
    if former:
        member_id = former["id"]
        ctx.db.execute(
            "UPDATE members SET email = ?, email_key = ?, name = ?, treasurer = ?,"
            " examiner = ?, removed = 0 WHERE id = ?",
            (*values, member_id),
        )
    else:
        member_id = ctx.db.execute(
            "INSERT INTO members (email, email_key, name, treasurer, examiner)"
            " VALUES (?, ?, ?, ?, ?)",
            values,
        ).lastrowid
    if treasurer:
        _tell_role_change(ctx, actor, member_id, "was made a treasurer")
    return member_id


def update(ctx, actor, member_id, data):
    """Correct a name or address, or change roles."""
    member = current(ctx, member_id)
    if not member:
        raise not_found("No such member.")
    name = member["name"] if data.get("name") is None else _valid_name(data["name"])
    email = member["email"] if data.get("email") is None else _valid_email(data["email"])
    treasurer = _flag(data, "treasurer", bool(member["treasurer"]))
    examiner = _flag(data, "examiner", bool(member["examiner"]))
    _check_roles(treasurer, examiner)

    other = find_by_email(ctx, email)
    if other and other["id"] != member_id:
        raise conflict("A member with that email address already exists.")
    if member["treasurer"] and not treasurer:
        _keep_one_treasurer(ctx)

    ctx.db.execute(
        "UPDATE members SET name = ?, email = ?, email_key = ?, treasurer = ?, examiner = ?"
        " WHERE id = ?",
        (name, email, email.casefold(), treasurer, examiner, member_id),
    )
    email_changed = email.casefold() != member["email_key"]
    roles_changed = (treasurer, examiner) != (bool(member["treasurer"]), bool(member["examiner"]))
    if email_changed:
        auth.cancel_links(ctx, member_id)
    if email_changed or roles_changed:
        auth.end_sessions(ctx, member_id)
    if treasurer != bool(member["treasurer"]):
        what = "was made a treasurer" if treasurer else "is no longer a treasurer"
        _tell_role_change(ctx, actor, member_id, what)


def remove(ctx, actor, member_id):
    member = current(ctx, member_id)
    if not member:
        raise not_found("No such member.")
    if member["treasurer"]:
        _keep_one_treasurer(ctx)
    ctx.db.execute(
        "UPDATE members SET removed = 1, treasurer = 0, examiner = 0 WHERE id = ?", (member_id,)
    )
    auth.end_sessions(ctx, member_id)
    auth.cancel_links(ctx, member_id)
    if member["treasurer"]:
        _tell_role_change(ctx, actor, member_id, "was removed (they were a treasurer)")


def _keep_one_treasurer(ctx):
    if len(treasurers(ctx)) <= 1:
        raise conflict("This is the only treasurer. Make someone else a treasurer first.")


def _tell_role_change(ctx, actor, member_id, what):
    affected = by_id(ctx, member_id)
    recipients = {row["id"]: row for row in [*treasurers(ctx), affected]}
    body = f"{display_name(affected)} ({affected['email']}) {what}.\nChanged by {display_name(actor)}."
    for recipient in recipients.values():
        mail.queue(ctx, recipient, "role", "A change to the garden's treasurers", body)
