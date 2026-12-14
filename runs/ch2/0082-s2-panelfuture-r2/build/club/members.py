"""Members and organisers: adding, changing, removing and recovering them."""
import re

from . import bookings, history
from .db import insert
from .errors import Refused

EMAIL = re.compile(r"[^@\s,;<>]+@[^@\s,;<>]+\.[^@\s,;<>]+")


def email_key(email):
    """Addresses are the same if they differ only in case or spaces."""
    return "".join(email.split()).casefold()


def clean_email(value):
    email = "".join(value.split()) if isinstance(value, str) else ""
    if len(email) > 254 or not EMAIL.fullmatch(email):
        raise Refused("That does not look like an email address.", 400)
    return email


def clean_line(value, what, required=True):
    if value is None:
        value = ""
    if not isinstance(value, str):
        raise Refused(f"{what} must be text.", 400)
    value = " ".join(value.split())
    if required and not value:
        raise Refused(f"{what} cannot be blank.", 400)
    if len(value) > 200:
        raise Refused(f"{what} is too long.", 400)
    return value


def clean_flag(value):
    if not isinstance(value, bool):
        raise Refused("organiser must be true or false.", 400)
    return int(value)


def get(conn, member_id):
    member = None
    if type(member_id) is int and 0 < member_id < 2**62:
        member = conn.execute("SELECT * FROM members WHERE id = ?", (member_id,)).fetchone()
    if member is None:
        raise Refused("There is no such member.", 404)
    return member


def get_active(conn, member_id):
    member = get(conn, member_id)
    if not member["active"]:
        raise Refused("That member has been removed from the club.")
    return member


def find_by_email(conn, email):
    return conn.execute("SELECT * FROM members WHERE email_key = ?",
                        (email_key(email),)).fetchone()


def listing(conn):
    rows = conn.execute("SELECT id, name, email, phone, organiser, active FROM members "
                        "ORDER BY name COLLATE NOCASE, id")
    return [dict(row, organiser=bool(row["organiser"]), active=bool(row["active"]))
            for row in rows]


def _require_another_organiser(conn, member):
    others = conn.execute("SELECT 1 FROM members WHERE organiser AND active AND id != ?",
                          (member["id"],)).fetchone()
    if member["organiser"] and member["active"] and not others:
        raise Refused("That is the only organiser. Make someone else an organiser first.")


def add(app, conn, actor, body):
    """Add a member, or switch a removed one back on with their history."""
    email = clean_email(body.get("email"))
    values = {"email": email, "email_key": email_key(email),
              "name": clean_line(body.get("name"), "Name"),
              "phone": clean_line(body.get("phone"), "Phone", required=False),
              "organiser": clean_flag(body.get("organiser", False)), "active": 1}
    existing = find_by_email(conn, email)
    if existing is None:
        member_id = insert(conn, "members", **values)
        action = "member_added"
    elif existing["active"]:
        raise Refused("A member with that email address already exists.")
    else:
        member_id = existing["id"]
        sets = ", ".join(f"{column} = ?" for column in values)
        conn.execute(f"UPDATE members SET {sets} WHERE id = ?", [*values.values(), member_id])
        action = "member_readded"
    history.record(app, conn, action, actor, member_id=member_id,
                   organiser=bool(values["organiser"]))
    return member_id


def update(app, conn, actor, member_id, body):
    member = get_active(conn, member_id)
    changes = {}
    if "name" in body:
        changes["name"] = clean_line(body["name"], "Name")
    if "phone" in body:
        changes["phone"] = clean_line(body["phone"], "Phone", required=False)
    if "organiser" in body:
        changes["organiser"] = clean_flag(body["organiser"])
    if "email" in body:
        changes["email"] = clean_email(body["email"])
        changes["email_key"] = email_key(changes["email"])
        other = find_by_email(conn, changes["email"])
        if other and other["id"] != member["id"]:
            raise Refused("Another member, present or removed, has that email address.")
    changes = {key: value for key, value in changes.items() if member[key] != value}
    if not changes:
        return
    if changes.get("organiser") == 0:
        _require_another_organiser(conn, member)
        conn.execute("DELETE FROM trip_contacts WHERE member_id = ?", (member["id"],))
    if "email_key" in changes:  # links sent to the old address stop working
        conn.execute("DELETE FROM login_tokens WHERE member_id = ?", (member["id"],))
    sets = ", ".join(f"{column} = ?" for column in changes)
    conn.execute(f"UPDATE members SET {sets} WHERE id = ?", [*changes.values(), member["id"]])
    history.record(app, conn, "member_updated", actor, member_id=member["id"],
                   changes={key: {"from": member[key], "to": value}
                            for key, value in changes.items() if key != "email_key"})


def remove(app, conn, actor, member_id):
    """Switch a member off. They are never deleted: past trips still show them."""
    member = get_active(conn, member_id)
    _require_another_organiser(conn, member)
    conn.execute("UPDATE members SET active = 0, organiser = 0 WHERE id = ?", (member["id"],))
    for table in ("sessions", "login_tokens", "trip_contacts"):
        conn.execute(f"DELETE FROM {table} WHERE member_id = ?", (member["id"],))
    conn.execute("DELETE FROM mail WHERE member_id = ? AND attempts = 0", (member["id"],))
    history.record(app, conn, "member_removed", actor, member_id=member["id"])
    bookings.release_all(app, conn, actor, member)


def apply_organiser_email(app, conn, address):
    """Make ORGANISER_EMAIL an organiser.

    Done when the address is new to us (first start, or someone changed it to
    recover access) or when no organiser is left. Otherwise an organiser who
    has since left the club would come back at every restart.
    """
    applied = conn.execute("SELECT value FROM meta WHERE key = 'organiser_email'").fetchone()
    has_organiser = conn.execute("SELECT 1 FROM members WHERE organiser AND active").fetchone()
    if applied and applied["value"] == email_key(address) and has_organiser:
        return
    member = find_by_email(conn, address)
    if member is None:
        member_id = insert(conn, "members", email="".join(address.split()),
                           email_key=email_key(address), name="Organiser", phone="",
                           organiser=1, active=1)
    else:
        member_id = member["id"]
        conn.execute("UPDATE members SET organiser = 1, active = 1 WHERE id = ?", (member_id,))
    if member is None or not (member["organiser"] and member["active"]):
        history.record(app, conn, "organiser_set_at_startup", member_id=member_id)
    conn.execute("INSERT OR REPLACE INTO meta VALUES ('organiser_email', ?)",
                 (email_key(address),))
