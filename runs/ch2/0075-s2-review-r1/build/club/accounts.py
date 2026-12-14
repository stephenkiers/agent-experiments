"""Members, and logging in with an emailed link."""

import hashlib
import secrets
from datetime import timedelta

from . import clock, history, trips, validation
from .errors import Refused

LINK_LIFE = timedelta(days=7)
SESSION_LIFE = timedelta(days=90)
LINKS_PER_HOUR = 3  # for each address, member or not
MAX_IMPORT = 1000


def _digest(secret):
    return hashlib.sha256(secret.encode("utf-8", "surrogatepass")).hexdigest()


def _find_by_email(db, email):
    return db.execute(
        "SELECT * FROM members WHERE email = ? AND removed = 0", (email,)
    ).fetchone()


def find(db, member_id):
    """A current member."""
    member = db.execute(
        "SELECT * FROM members WHERE id = ? AND removed = 0", (member_id,)
    ).fetchone()
    if member is None:
        raise Refused(404, "no such member")
    return member


def ensure_first_organiser(db, email):
    """Create the ORGANISER_EMAIL organiser the first time it is seen.

    An organiser who was later removed is not brought back by a restart, nor is
    one whose address has since been changed.
    """
    email = validation.email({"email": email})
    seen = db.execute("SELECT 1 FROM members WHERE email = ?", (email,)).fetchone()
    changed = db.execute(
        "SELECT 1 FROM history WHERE action = 'member-changed'"
        " AND lower(json_extract(detail, '$.email.was')) = lower(?)",
        (email,),
    ).fetchone()
    if not seen and not changed:
        db.execute(
            "INSERT INTO members (email, name, phone, organiser) VALUES (?, 'Organiser', '', 1)",
            (email,),
        )


# Logging in

def request_login(app, db, body):
    """Email a login link. The reply never says whether the address is known."""
    email = validation.email(body)
    now = app.clock.now()
    db.execute("DELETE FROM login_tokens WHERE expires_at <= ?", (clock.stamp(now),))
    db.execute(
        "DELETE FROM login_requests WHERE at <= ?", (clock.stamp(now - timedelta(hours=1)),)
    )
    recent = db.execute(
        "SELECT COUNT(*) FROM login_requests WHERE email = ?", (email,)
    ).fetchone()[0]
    if recent >= LINKS_PER_HOUR:
        return
    db.execute("INSERT INTO login_requests VALUES (?, ?)", (email, clock.stamp(now)))
    member = _find_by_email(db, email)
    if member is None:
        return
    token = secrets.token_urlsafe(32)
    db.execute(
        "INSERT INTO login_tokens VALUES (?, ?, ?)",
        (_digest(token), member["id"], clock.stamp(now + LINK_LIFE)),
    )
    url = app.config.login_url
    link = f"{url}{'&' if '?' in url else '?'}token={token}"
    app.messages.send(
        db, "login", member,
        extra=[link, f"It works for {LINK_LIFE.days} days, and you can use it more than once."],
    )


def log_in(app, db, body):
    """Swap a login token for a session. The token stays usable until it expires."""
    token = body.get("token")
    if not isinstance(token, str):
        raise Refused(400, "token is required")
    now = app.clock.now()
    row = db.execute(
        "SELECT members.* FROM login_tokens JOIN members ON members.id = member_id"
        " WHERE hash = ? AND expires_at > ? AND removed = 0",
        (_digest(token), clock.stamp(now)),
    ).fetchone()
    if row is None:
        raise Refused(401, "this login link is not valid; ask for a new one")
    db.execute("DELETE FROM sessions WHERE expires_at <= ?", (clock.stamp(now),))
    session = secrets.token_urlsafe(32)
    db.execute(
        "INSERT INTO sessions VALUES (?, ?, ?)",
        (_digest(session), row["id"], clock.stamp(now + SESSION_LIFE)),
    )
    return {"session": session, "member_id": row["id"], "organiser": bool(row["organiser"])}


def member_for_session(app, db, session):
    member = db.execute(
        "SELECT members.* FROM sessions JOIN members ON members.id = member_id"
        " WHERE hash = ? AND expires_at > ? AND removed = 0",
        (_digest(session), clock.stamp(app.clock.now())),
    ).fetchone()
    if member is None:
        raise Refused(401, "you need to log in")
    return member


def log_out(db, session):
    db.execute("DELETE FROM sessions WHERE hash = ?", (_digest(session),))


def _end_all_access(db, member_id):
    """End every session, and every login link that could start another."""
    db.execute("DELETE FROM sessions WHERE member_id = ?", (member_id,))
    db.execute("DELETE FROM login_tokens WHERE member_id = ?", (member_id,))


def log_out_everywhere(app, db, actor, member_id):
    find(db, member_id)
    _end_all_access(db, member_id)
    history.record(app, db, actor, "logged-out-everywhere", member_id=member_id)


# Members

def list_members(db):
    rows = db.execute("SELECT * FROM members WHERE removed = 0 ORDER BY name COLLATE NOCASE, id")
    return [
        {"id": r["id"], "email": r["email"], "name": r["name"], "phone": r["phone"],
         "organiser": bool(r["organiser"])}
        for r in rows
    ]


def add_member(app, db, actor, body):
    email = validation.email(body)
    name = validation.text(body, "name")
    phone = validation.phone(body)
    organiser = validation.boolean(body, "organiser", False)
    if _find_by_email(db, email):
        raise Refused(409, "there is already a member with that email address")
    member_id = db.execute(
        "INSERT INTO members (email, name, phone, organiser) VALUES (?, ?, ?, ?)",
        (email, name, phone, organiser),
    ).lastrowid
    history.record(app, db, actor, "member-added", member_id=member_id, organiser=organiser)
    app.messages.send(
        db, "welcome", find(db, member_id),
        extra=[f"To log in, go to {app.config.login_url} and enter this email address. "
               "We will send you a link; there is no password."],
    )
    return member_id


def import_members(app, db, actor, body):
    """Add many members. A bad entry is reported and does not stop the others."""
    entries = body.get("members")
    if not isinstance(entries, list) or len(entries) > MAX_IMPORT:
        raise Refused(400, f"members must be a list of at most {MAX_IMPORT} people")
    added, failed = [], []
    for index, entry in enumerate(entries):
        email = entry.get("email") if isinstance(entry, dict) else None
        try:
            if not isinstance(entry, dict):
                raise Refused(400, "each entry must be an object")
            member_id = add_member(app, db, actor, entry)
        except Refused as refusal:
            failed.append({"index": index, "email": email, "error": refusal.message})
        else:
            added.append({"index": index, "email": email, "id": member_id})
    return {"added": added, "failed": failed}


def _require_another_organiser(db, member_id):
    others = db.execute(
        "SELECT COUNT(*) FROM members WHERE organiser = 1 AND removed = 0 AND id != ?",
        (member_id,),
    ).fetchone()[0]
    if not others:
        raise Refused(409, "the club must keep at least one organiser")


def change_member(app, db, actor, member_id, body):
    """Edit a member in place. Members may only change their own phone number."""
    given = {"name", "email", "phone", "organiser"} & body.keys()
    if not actor["organiser"] and (member_id != actor["id"] or given - {"phone"}):
        raise Refused(403, "you can only change your own phone number")
    member = find(db, member_id)
    if not given:
        raise Refused(400, "give a name, email, phone or organiser to change")
    new = dict(member)
    if "name" in body:
        new["name"] = validation.text(body, "name")
    if "email" in body:
        new["email"] = validation.email(body)
    if "phone" in body:
        new["phone"] = validation.phone(body)
    if "organiser" in body:
        new["organiser"] = int(validation.boolean(body, "organiser", False))

    other = _find_by_email(db, new["email"])
    if other and other["id"] != member_id:
        raise Refused(409, "there is already a member with that email address")
    if member["organiser"] and not new["organiser"]:
        _require_another_organiser(db, member_id)

    changes = {
        key: {"was": member[key], "now": new[key]} for key in given if member[key] != new[key]
    }
    if not changes:
        return
    db.execute(
        "UPDATE members SET name = ?, email = ?, phone = ?, organiser = ? WHERE id = ?",
        (new["name"], new["email"], new["phone"], new["organiser"], member_id),
    )
    # Whoever reads the old inbox must not stay logged in as this member.
    if new["email"].lower() != member["email"].lower():
        _end_all_access(db, member_id)
    history.record(app, db, actor, "member-changed", member_id=member_id, **changes)


def remove_member(app, db, actor, member_id):
    """Switch a member off, freeing their places on trips that haven't started."""
    member = find(db, member_id)
    if member["organiser"]:
        _require_another_organiser(db, member_id)
    titles = trips.withdraw_from_upcoming(app, db, actor, member)
    db.execute("UPDATE members SET removed = 1 WHERE id = ?", (member_id,))
    _end_all_access(db, member_id)
    history.record(app, db, actor, "member-removed", member_id=member_id)
    lost = "\n".join(f"- {title}" for title in titles)
    app.messages.send(
        db, "membership-removed", member,
        extra=[f"You are no longer signed up for:\n{lost}" if titles else ""],
    )
