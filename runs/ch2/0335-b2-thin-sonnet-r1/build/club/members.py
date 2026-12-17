"""The membership list. Members are switched off, never deleted."""
from . import clock, validate
from .errors import Refused


def _public(row):
    return {"id": row["id"], "email": row["email"], "name": row["name"],
            "phone": row["phone"], "organiser": bool(row["organiser"])}


def save(db, email, name, phone, organiser):
    """Add a member, or bring back a removed one under their old id."""
    old = db.execute("SELECT * FROM members WHERE email = ?", (email,)).fetchone()
    if old is None:
        return db.execute(
            "INSERT INTO members (email, name, phone, organiser) VALUES (?, ?, ?, ?)",
            (email, name, phone, organiser)).lastrowid
    if old["active"]:
        raise Refused(409, "there is already a member with that email")
    db.execute("UPDATE members SET name = ?, phone = ?, organiser = ?, active = 1 "
               "WHERE id = ?", (name, phone, organiser, old["id"]))
    return old["id"]


def create(ctx):
    body = ctx.body
    member_id = save(ctx.db, validate.email(body.get("email")),
                     validate.text(body.get("name"), "name"),
                     validate.text(body.get("phone", ""), "phone", required=False),
                     validate.flag(body.get("organiser", False), "organiser"))
    return 201, {"id": member_id}


def listing(ctx):
    rows = ctx.db.execute("SELECT * FROM members WHERE active ORDER BY name, id")
    return 200, {"members": [_public(row) for row in rows]}


def _keep_an_organiser(ctx, member):
    others = ctx.db.execute(
        "SELECT count(*) FROM members WHERE active AND organiser AND id != ?",
        (member["id"],)).fetchone()[0]
    if member["organiser"] and not others:
        raise Refused(409, "the club needs at least one organiser")


def update(ctx, member_id):
    member = ctx.member(member_id)
    unknown = set(ctx.body) - {"name", "phone", "organiser"}
    if unknown:
        raise Refused(400, f"cannot change: {', '.join(sorted(unknown))}")
    name = validate.text(ctx.body.get("name", member["name"]), "name")
    phone = validate.text(ctx.body.get("phone", member["phone"]), "phone", required=False)
    organiser = validate.flag(
        ctx.body.get("organiser", bool(member["organiser"])), "organiser")
    if not organiser:
        _keep_an_organiser(ctx, member)
        ctx.db.execute("DELETE FROM contacts WHERE member_id = ?", (member_id,))
    ctx.db.execute("UPDATE members SET name = ?, phone = ?, organiser = ? WHERE id = ?",
                   (name, phone, organiser, member_id))
    return 200, {}


def remove(ctx, member_id):
    member = ctx.member(member_id)
    _keep_an_organiser(ctx, member)
    ctx.db.execute("UPDATE members SET active = 0 WHERE id = ?", (member_id,))
    ctx.db.execute("DELETE FROM tokens WHERE member_id = ?", (member_id,))
    ctx.db.execute("DELETE FROM contacts WHERE member_id = ?", (member_id,))
    # Past trips keep their record; places on future ones are passed on.
    future = ctx.db.execute(
        "SELECT b.trip_id FROM bookings b JOIN trips t ON t.id = b.trip_id "
        "WHERE b.member_id = ? AND t.starts_at > ?",
        (member_id, clock.stamp(ctx.now))).fetchall()
    for row in future:
        ctx.db.execute("DELETE FROM bookings WHERE trip_id = ? AND member_id = ?",
                       (row["trip_id"], member_id))
        ctx.settle(row["trip_id"])
    return 200, {}
