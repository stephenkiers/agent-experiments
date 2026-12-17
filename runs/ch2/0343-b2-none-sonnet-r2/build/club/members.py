"""Adding, listing and removing members."""

from . import auth, mail, trips, validate
from .errors import Refused


def ensure_organiser(db, address):
    """Make `address` an organiser if the club has none (that is, on first start)."""
    if db.execute("SELECT 1 FROM members WHERE organiser = 1 AND removed = 0").fetchone():
        return
    changed = db.execute(
        "UPDATE members SET organiser = 1 WHERE email = ? AND removed = 0", (address,)
    ).rowcount
    if not changed:
        db.execute(
            "INSERT INTO members (email, name, phone, organiser) VALUES (?, ?, '', 1)",
            (address, "Organiser"),
        )


def add(db, body):
    address = validate.email(body)
    name = validate.text(body, "name")
    phone = validate.text(body, "phone", max_length=50, required=False)
    organiser = validate.flag(body, "organiser")
    if db.execute(
        "SELECT 1 FROM members WHERE email = ? AND removed = 0", (address,)
    ).fetchone():
        raise Refused(409, "there is already a member with that email address")
    member_id = db.execute(
        "INSERT INTO members (email, name, phone, organiser) VALUES (?, ?, ?, ?)",
        (address, name, phone, organiser),
    ).lastrowid
    mail.queue(
        db,
        address,
        "Welcome to the walking club",
        f"Hello {name},\n\nYou have been added as a member. To sign up for trips, "
        f"ask for a login link using this email address.",
        "welcome",
    )
    return {"id": member_id}


def list_all(db):
    rows = db.execute("SELECT * FROM members WHERE removed = 0 ORDER BY name, id")
    return {
        "members": [
            {
                "id": row["id"],
                "email": row["email"],
                "name": row["name"],
                "phone": row["phone"],
                "organiser": bool(row["organiser"]),
            }
            for row in rows
        ]
    }


def remove(db, now, member_id):
    """Remove a member, freeing their places on trips that have not started.

    The row is kept, without contact details, so past trips still show who went.
    """
    member = db.execute(
        "SELECT * FROM members WHERE id = ? AND removed = 0", (member_id,)
    ).fetchone()
    if not member:
        raise Refused(404, "no such member")
    if member["organiser"]:
        organisers = db.execute(
            "SELECT COUNT(*) FROM members WHERE organiser = 1 AND removed = 0"
        ).fetchone()[0]
        if organisers == 1:
            raise Refused(409, "the club must keep at least one organiser")
    trips.withdraw_everywhere(db, now, member_id)
    auth.revoke_all(db, member_id)
    db.execute(
        "UPDATE members SET removed = 1, email = '', phone = '' WHERE id = ?",
        (member_id,),
    )
    mail.queue(
        db,
        member["email"],
        "Your club membership has ended",
        f"Hello {member['name']},\n\nYou have been removed from the club's members, "
        f"and from any upcoming trips you had signed up for.",
        "removed",
    )
    return {}
