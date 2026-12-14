"""The membership list, maintained by organisers."""

from . import bookings, history, validate
from .errors import Refused


def email_key(email):
    """Addresses are the same if they match ignoring case and spaces."""
    return "".join(email.split()).casefold()


def find_by_email(tx, email):
    return tx.execute("SELECT * FROM members WHERE email_key = ? AND active = 1",
                      (email_key(email),)).fetchone()


def _get(tx, member_id):
    member = tx.execute("SELECT * FROM members WHERE id = ? AND active = 1",
                        (member_id,)).fetchone()
    if member is None:
        raise Refused(404, "there is no such member")
    return member


def _require_another_organiser(tx, member_id):
    if not tx.execute("SELECT 1 FROM members WHERE organiser = 1 AND active = 1 AND id != ?",
                      (member_id,)).fetchone():
        raise Refused(409, "the club must always have an organiser")


def add(app, tx, actor, data):
    """Add a member. Re-adding a removed address brings back the old record."""
    email = validate.address(data.get("email"))
    name = validate.text(data, "name")
    phone = validate.text(data, "phone", required=False, limit=50)
    organiser = validate.flag(data, "organiser")
    existing = tx.execute("SELECT * FROM members WHERE email_key = ?",
                          (email_key(email),)).fetchone()
    if existing and existing["active"]:
        raise Refused(409, "there is already a member with that email address")
    if existing:
        member_id = existing["id"]
        tx.execute("UPDATE members SET email = ?, name = ?, phone = ?, organiser = ?,"
                   " active = 1 WHERE id = ?", (email, name, phone, organiser, member_id))
    else:
        member_id = tx.execute(
            "INSERT INTO members (email, email_key, name, phone, organiser)"
            " VALUES (?, ?, ?, ?, ?)",
            (email, email_key(email), name, phone, organiser)).lastrowid
    history.record(app, tx, actor, "added member", member_id=member_id,
                   detail="as organiser" if organiser else "")
    return {"id": member_id}


def update(app, tx, actor, member_id, data):
    """Organisers can change anyone; members only their own name and phone."""
    own_fields = set(data) <= {"name", "phone"}
    if not actor["organiser"] and not (actor["id"] == member_id and own_fields):
        raise Refused(403, "only an organiser can do that")
    member = _get(tx, member_id)
    changes = {}
    if "name" in data:
        changes["name"] = validate.text(data, "name")
    if "phone" in data:
        changes["phone"] = validate.text(data, "phone", required=False, limit=50)
    if "email" in data:
        changes["email"] = validate.address(data["email"])
        changes["email_key"] = email_key(changes["email"])
        if tx.execute("SELECT 1 FROM members WHERE email_key = ? AND id != ?",
                      (changes["email_key"], member_id)).fetchone():
            raise Refused(409, "that email address belongs to another member")
    if "organiser" in data:
        changes["organiser"] = int(validate.flag(data, "organiser"))
        if member["organiser"] and not changes["organiser"]:
            _require_another_organiser(tx, member_id)
            tx.execute("DELETE FROM contacts WHERE member_id = ?", (member_id,))
    changes = {key: value for key, value in changes.items() if value != member[key]}
    if not changes:
        return {}
    for column, value in changes.items():  # column names are the fixed ones above
        tx.execute(f"UPDATE members SET {column} = ? WHERE id = ?", (value, member_id))
    if "email" in changes:  # links sent to the old address stop working
        tx.execute("DELETE FROM login_tokens WHERE member_id = ?", (member_id,))
    history.record(app, tx, actor, "changed member", member_id=member_id, detail="; ".join(
        f"{key}: {member[key]} -> {value}" for key, value in changes.items()
        if key != "email_key"))
    return {}


def remove(app, tx, actor, member_id):
    """Switch a member off. Their record and past trips are kept."""
    member = _get(tx, member_id)
    if member["organiser"]:
        _require_another_organiser(tx, member_id)
    tx.execute("UPDATE members SET active = 0 WHERE id = ?", (member_id,))
    for table in ("sessions", "login_tokens", "contacts"):
        tx.execute(f"DELETE FROM {table} WHERE member_id = ?", (member_id,))
    history.record(app, tx, actor, "removed member", member_id=member_id)
    bookings.remove_from_future_trips(app, tx, actor, member_id)
    return {}


def listing(tx):
    rows = tx.execute("SELECT * FROM members WHERE active = 1 ORDER BY name, id").fetchall()
    return {"members": [{"id": r["id"], "email": r["email"], "name": r["name"],
                         "phone": r["phone"], "organiser": bool(r["organiser"])} for r in rows]}


def ensure_first_organiser(tx, email):
    """Create the first organiser on first start (or if somehow none is left)."""
    if tx.execute("SELECT 1 FROM members WHERE organiser = 1 AND active = 1").fetchone():
        return
    email = validate.address(email)
    tx.execute(
        "INSERT INTO members (email, email_key, name, phone, organiser)"
        " VALUES (?, ?, 'Organiser', '', 1) ON CONFLICT (email_key)"
        " DO UPDATE SET organiser = 1, active = 1",
        (email, email_key(email)))
