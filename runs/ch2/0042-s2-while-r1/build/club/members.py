"""Adding, changing and removing members."""
from . import bookings, clock, validate
from .errors import Refused, conflict, not_found


def get(conn, member_id):
    """An active member, or 404."""
    member = None
    if type(member_id) is int and 0 < member_id < 2**63:
        member = conn.execute("SELECT * FROM members WHERE id = ? AND active",
                              (member_id,)).fetchone()
    if not member:
        raise not_found("member")
    return member


def _by_email(conn, address):
    return conn.execute("SELECT * FROM members WHERE email_key = ?",
                        (validate.email_key(address),)).fetchone()


def ensure_first_organiser(conn, address):
    address = validate.email({"email": address})
    if not _by_email(conn, address):
        conn.execute("INSERT INTO members (email, email_key, name, phone, organiser) "
                     "VALUES (?, ?, 'Organiser', '', 1)",
                     (address, validate.email_key(address)))


def index(ctx, conn, user, body):
    rows = conn.execute("SELECT * FROM members WHERE active ORDER BY name COLLATE NOCASE, id")
    return 200, {"members": [
        {"id": m["id"], "email": m["email"], "name": m["name"], "phone": m["phone"],
         "organiser": bool(m["organiser"])} for m in rows]}


def add(ctx, conn, user, body):
    address = validate.email(body)
    values = (address, validate.email_key(address), validate.text(body, "name"),
              validate.text(body, "phone", required=False, limit=40),
              validate.flag(body, "organiser"))
    existing = _by_email(conn, address)
    if existing and existing["active"]:
        raise conflict("there is already a member with that email address")
    if existing:  # a returning member gets their old record, and so their history
        conn.execute("UPDATE members SET email = ?, email_key = ?, name = ?, phone = ?, "
                     "organiser = ?, active = 1 WHERE id = ?", (*values, existing["id"]))
        return 201, {"id": existing["id"]}
    cursor = conn.execute("INSERT INTO members (email, email_key, name, phone, organiser) "
                          "VALUES (?, ?, ?, ?, ?)", values)
    return 201, {"id": cursor.lastrowid}


def _require_another_organiser(conn, member):
    others = conn.execute("SELECT 1 FROM members WHERE organiser AND active AND id != ?",
                          (member["id"],)).fetchone()
    if member["organiser"] and not others:
        raise conflict("the club must keep at least one organiser")


def _stop_being_contact(ctx, conn, member_id):
    """Take a former organiser off trip contacts, leaving no coming trip without one."""
    conn.execute("DELETE FROM contacts WHERE member_id = ?", (member_id,))
    conn.execute(
        "INSERT INTO contacts (trip_id, member_id) "
        "SELECT id, (SELECT MIN(id) FROM members WHERE organiser AND active AND id != ?) "
        "FROM trips WHERE starts_at > ? AND id NOT IN (SELECT trip_id FROM contacts)",
        (member_id, clock.format(ctx.clock.now())))


def change(ctx, conn, user, body, member_id):
    member = get(conn, member_id)
    updates = {}
    if "name" in body:
        updates["name"] = validate.text(body, "name")
    if "phone" in body:
        updates["phone"] = validate.text(body, "phone", required=False, limit=40)
    if "email" in body:
        address = validate.email(body)
        other = _by_email(conn, address)
        if other and other["id"] != member_id:
            raise conflict("that email address belongs to another member record")
        updates["email"], updates["email_key"] = address, validate.email_key(address)
        if updates["email_key"] != member["email_key"]:  # old links went to the old address
            conn.execute("DELETE FROM credentials WHERE member_id = ? AND kind = 'login'",
                         (member_id,))
    if "organiser" in body:
        updates["organiser"] = validate.flag(body, "organiser")
        if member["organiser"] and not updates["organiser"]:
            _require_another_organiser(conn, member)
            _stop_being_contact(ctx, conn, member_id)
    if not updates:
        raise Refused("nothing to change")
    columns = ", ".join(f"{column} = ?" for column in updates)  # column names are ours
    conn.execute(f"UPDATE members SET {columns} WHERE id = ?", (*updates.values(), member_id))
    return 200, {}


def remove(ctx, conn, user, body, member_id):
    member = get(conn, member_id)
    _require_another_organiser(conn, member)
    conn.execute("UPDATE members SET active = 0, organiser = 0 WHERE id = ?", (member_id,))
    conn.execute("DELETE FROM credentials WHERE member_id = ?", (member_id,))
    _stop_being_contact(ctx, conn, member_id)
    bookings.release_future_places(ctx, conn, member_id)
    return 200, {}
