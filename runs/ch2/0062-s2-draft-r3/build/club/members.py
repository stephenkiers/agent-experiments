"""Adding, listing and removing members."""
import re

from . import bookings, mail, validate
from .errors import Refused, conflict, not_found

EMAIL = re.compile(r"[^@\s,;<>]+@[^@\s,;<>]+")


def normalise_email(value):
    """Lower-cased address, or "" if it does not look like one."""
    if not isinstance(value, str):
        return ""
    value = value.strip().lower()
    return value if len(value) <= 254 and value.isprintable() and EMAIL.fullmatch(value) else ""


def find_active(ctx, member_id):
    row = ctx.db.execute(
        "SELECT * FROM members WHERE id = ? AND active = 1", (member_id,)
    ).fetchone()
    if row is None:
        raise not_found("member")
    return row


def create_first_organiser(ctx, email):
    ctx.db.execute(
        "INSERT INTO members (email, name, organiser) VALUES (?, ?, 1)", (email, email)
    )


def add(ctx, data):
    email = normalise_email(data.get("email"))
    if not email:
        raise Refused("Please give a valid email address.")
    name = validate.text(data.get("name"), "a name")
    phone = validate.text(data.get("phone"), "a phone number", required=False)
    organiser = data.get("organiser", False)
    if not isinstance(organiser, bool):
        raise Refused("organiser must be true or false.")

    old = ctx.db.execute("SELECT id, active FROM members WHERE email = ?", (email,)).fetchone()
    if old and old["active"]:
        raise conflict("There is already a member with that email address.")
    if old:
        member_id = old["id"]
        ctx.db.execute(
            "UPDATE members SET name = ?, phone = ?, organiser = ?, active = 1 WHERE id = ?",
            (name, phone, organiser, member_id),
        )
    else:
        member_id = ctx.db.execute(
            "INSERT INTO members (email, name, phone, organiser) VALUES (?, ?, ?, ?)",
            (email, name, phone, organiser),
        ).lastrowid
    mail.send(
        ctx,
        email,
        "welcome",
        f"Hello {name},\n\nYou have been added as a member. To sign up for trips, ask for a "
        "login link using this email address.",
        "welcome",
    )
    return member_id


def listing(ctx):
    rows = ctx.db.execute("SELECT * FROM members WHERE active = 1 ORDER BY name, id")
    return [
        {
            "id": row["id"],
            "name": row["name"],
            "email": row["email"],
            "phone": row["phone"],
            "organiser": bool(row["organiser"]),
        }
        for row in rows
    ]


def remove(ctx, member_id):
    """Switch a member off and free their places on trips that have not started."""
    member = ctx.db.execute("SELECT * FROM members WHERE id = ?", (member_id,)).fetchone()
    if member is None:
        raise not_found("member")
    if not member["active"]:
        return
    if member["organiser"]:
        others = ctx.db.execute(
            "SELECT COUNT(*) FROM members WHERE organiser = 1 AND active = 1 AND id != ?",
            (member_id,),
        ).fetchone()[0]
        if not others:
            raise conflict("The last organiser cannot be removed.")

    ctx.db.execute("UPDATE members SET active = 0 WHERE id = ?", (member_id,))
    ctx.db.execute("DELETE FROM credentials WHERE member_id = ?", (member_id,))
    ctx.db.execute("DELETE FROM trip_contacts WHERE member_id = ?", (member_id,))
    bookings.remove_from_upcoming(ctx, member)
