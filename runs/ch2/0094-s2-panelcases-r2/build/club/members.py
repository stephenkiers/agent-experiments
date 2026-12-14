"""The membership list.  Members are switched off, never deleted."""
from . import places
from .config import looks_like_email
from .errors import Refused


def tidy_email(value):
    if not looks_like_email(value):
        raise Refused(400, "A valid email address is needed.")
    return "".join(value.split())


def email_key(email):
    """Addresses are compared ignoring case and spaces."""
    return "".join(email.split()).casefold()


def _name(value):
    if not isinstance(value, str) or not value.strip():
        raise Refused(400, "A name is needed.")
    return " ".join(value.split())


def _phone(value):
    if value is None:
        return ""
    if not isinstance(value, str):
        raise Refused(400, "phone must be text.")
    return value.strip()


def _flag(value):
    if not isinstance(value, bool):
        raise Refused(400, "organiser must be true or false.")
    return value


def seed(op, first_organiser):
    """Create the first organiser, on the very first start only."""
    if op.one("SELECT 1 FROM members"):
        return
    email = tidy_email(first_organiser)
    op.run("INSERT INTO members (email, email_key, name, organiser) VALUES (?,?,'Organiser',1)",
           email, email_key(email))


def add(op, actor, body):
    email = tidy_email(body.get("email"))
    values = (email, _name(body.get("name")), _phone(body.get("phone")),
              _flag(body.get("organiser", False)))
    old = op.one("SELECT * FROM members WHERE email_key=?", email_key(email))
    if old is None:
        member_id = op.run(
            "INSERT INTO members (email, name, phone, organiser, email_key) VALUES (?,?,?,?,?)",
            *values, email_key(email)).lastrowid
        op.log(actor["id"], "member_added", member_id=member_id)
    elif old["active"]:
        raise Refused(409, "A member with that email address already exists.")
    else:
        member_id = old["id"]
        op.run("UPDATE members SET email=?, name=?, phone=?, organiser=?, active=1 WHERE id=?",
               *values, member_id)
        op.log(actor["id"], "member_restored", member_id=member_id)
    return {"id": member_id}


def _find(op, member_id):
    member = op.one("SELECT * FROM members WHERE id=?", member_id)
    if member is None:
        raise Refused(404, "There is no such member.")
    return member


def _keep_an_organiser(op, member):
    if member["organiser"] and not op.one(
            "SELECT 1 FROM members WHERE organiser=1 AND active=1 AND id<>?", member["id"]):
        raise Refused(409, "The club must have at least one organiser.")


def _sign_out(op, member_id):
    op.run("DELETE FROM sessions WHERE member_id=?", member_id)
    op.run("DELETE FROM login_tokens WHERE member_id=?", member_id)
    # A login link still waiting to be sent is now dead, so do not send it.
    op.run("UPDATE mail SET status='dropped' WHERE member_id=? AND kind='login'"
           " AND status='pending'", member_id)


def update(op, actor, member_id, body):
    member = _find(op, member_id)
    if not member["active"]:
        raise Refused(409, "That member has been removed. Add them again first.")
    new = {}
    if "name" in body:
        new["name"] = _name(body["name"])
    if "phone" in body:
        new["phone"] = _phone(body["phone"])
    if "organiser" in body:
        new["organiser"] = _flag(body["organiser"])
    if "email" in body:
        new["email"] = tidy_email(body["email"])
        new["email_key"] = email_key(new["email"])
        if op.one("SELECT 1 FROM members WHERE email_key=? AND id<>?",
                  new["email_key"], member_id):
            raise Refused(409, "Another member record already has that email address.")
    if new.get("organiser") is False:
        _keep_an_organiser(op, member)
        op.run("DELETE FROM contacts WHERE member_id=?", member_id)
    if new.get("email_key", member["email_key"]) != member["email_key"]:
        _sign_out(op, member_id)
    changes = [f"{name}: {member[name]!r} to {value!r}" for name, value in new.items()
               if name != "email_key" and value != member[name]]
    for name, value in new.items():     # names come from the fixed list above
        op.run(f"UPDATE members SET {name}=? WHERE id=?", value, member_id)
    if changes:
        op.log(actor["id"], "member_changed", member_id=member_id, detail="; ".join(changes))
    return {"id": member_id}


def remove(op, actor, member_id):
    member = _find(op, member_id)
    if not member["active"]:
        return {"id": member_id}
    _keep_an_organiser(op, member)
    op.run("UPDATE members SET active=0, organiser=0 WHERE id=?", member_id)
    _sign_out(op, member_id)
    op.run("DELETE FROM contacts WHERE member_id=?", member_id)
    op.log(actor["id"], "member_removed", member_id=member_id)
    upcoming = op.all(
        "SELECT t.*, b.status FROM bookings b JOIN trips t ON t.id=b.trip_id"
        " WHERE b.member_id=? AND t.cancelled=0 AND t.starts_at>?", member_id, op.now)
    for trip in upcoming:
        op.run("DELETE FROM bookings WHERE trip_id=? AND member_id=?", trip["id"], member_id)
        op.log(actor["id"], "dropout", trip["id"], member_id, "removed from the club")
        places.settle(op, trip["id"])
        if trip["status"] == "going" and places.is_late(op, trip):
            places.tell_contacts(op, "late_dropout", trip, actor["id"], member_id)
        places.send_reminders(op, trip["id"])
    return {"id": member_id}


def listing(op):
    return {"members": [
        {"id": row["id"], "email": row["email"], "name": row["name"], "phone": row["phone"],
         "organiser": bool(row["organiser"]), "active": bool(row["active"])}
        for row in op.all("SELECT * FROM members ORDER BY name COLLATE NOCASE, id")]}
