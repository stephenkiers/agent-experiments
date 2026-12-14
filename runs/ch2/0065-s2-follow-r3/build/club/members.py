"""Adding, listing and removing club members."""

from . import auth, bookings, validate
from .errors import Refused


def get(ctx, member_id):
    member = ctx.db.execute("SELECT * FROM members WHERE id = ?", (member_id,)).fetchone()
    if not member:
        raise Refused(404, "There is no such member")
    return member


def add(ctx, email, name, phone, organiser):
    """Add a member, or switch a removed one back on (keeping their history)."""
    email = validate.email(email)
    name = validate.text(name, "name", 100)
    phone = validate.text(phone, "phone", 40, required=False)
    organiser = validate.flag(organiser, "organiser")

    existing = ctx.db.execute("SELECT * FROM members WHERE email = ?", (email,)).fetchone()
    if existing and existing["active"]:
        raise Refused(409, "There is already a member with that email address")
    if existing:
        ctx.db.execute(
            "UPDATE members SET name = ?, phone = ?, organiser = ?, active = 1 WHERE id = ?",
            (name, phone, organiser, existing["id"]),
        )
        return existing["id"]
    return ctx.db.execute(
        "INSERT INTO members (email, name, phone, organiser) VALUES (?, ?, ?, ?)",
        (email, name, phone, organiser),
    ).lastrowid


def ensure_first_organiser(ctx, email):
    """Make sure the organiser named at start-up exists.

    Someone who has since been removed stays removed, unless no organiser is left.
    """
    email = validate.email(email)
    existing = ctx.db.execute("SELECT * FROM members WHERE email = ?", (email,)).fetchone()
    if not existing:
        add(ctx, email, email.split("@")[0][:100], "", True)
    elif not _organisers(ctx):
        ctx.db.execute(
            "UPDATE members SET active = 1, organiser = 1 WHERE id = ?", (existing["id"],)
        )


def _organisers(ctx):
    rows = ctx.db.execute("SELECT id FROM members WHERE organiser AND active")
    return [row["id"] for row in rows]


def listing(ctx):
    rows = ctx.db.execute("SELECT * FROM members ORDER BY name COLLATE NOCASE, id")
    return [
        {
            "id": m["id"], "email": m["email"], "name": m["name"], "phone": m["phone"],
            "organiser": bool(m["organiser"]), "active": bool(m["active"]),
        }
        for m in rows
    ]


def remove(ctx, member_id):
    """Switch a member off, log them out and free their places on future trips."""
    member = get(ctx, member_id)
    if not member["active"]:
        return
    if _organisers(ctx) == [member_id]:
        raise Refused(409, "The club needs at least one organiser")
    ctx.db.execute("UPDATE members SET active = 0 WHERE id = ?", (member_id,))
    auth.forget(ctx, member_id)
    ctx.db.execute("DELETE FROM trip_contacts WHERE member_id = ?", (member_id,))
    bookings.release_future_places(ctx, member_id)
