"""Members, their roles, and logging in by emailed link."""
import hashlib
import re
import secrets
from datetime import timedelta

from . import mail
from .common import Refused, flag, parse_stamp, stamp, text

LINK_LIFETIME = timedelta(minutes=30)
TREASURER_SESSION = timedelta(hours=8)
MEMBER_SESSION = timedelta(days=30)
LINKS_PER_HOUR = 10
LOGIN_URL = "https://garden.example/login?token="


def _hash(token):
    # Only hashes are stored, so a copy of the database holds no usable logins.
    return hashlib.sha256(token.encode("utf-8", "surrogatepass")).hexdigest()


def _email(value):
    value = value.strip().lower()
    if not re.fullmatch(r"[^@\s,;<>]+@[^@\s,;<>]+", value):
        raise Refused(400, "that does not look like an email address")
    return value


def get(db, member_id):
    return db.execute("SELECT * FROM members WHERE id = ?", (member_id,)).fetchone()


def treasurers(db):
    return db.execute("SELECT * FROM members WHERE treasurer AND active ORDER BY id").fetchall()


def public(member):
    return {"id": member["id"], "email": member["email"], "name": member["name"],
            "treasurer": bool(member["treasurer"]), "examiner": bool(member["examiner"]),
            "active": bool(member["active"])}


def create_first_treasurer(db, email):
    """On an empty database only; afterwards members are managed through the API."""
    if db.execute("SELECT 1 FROM members").fetchone():
        return
    if not email:
        raise SystemExit("Set TREASURER_EMAIL for the first start.")
    email = _email(email)
    db.execute("INSERT INTO members (email, name, treasurer) VALUES (?, ?, 1)",
               (email, email.split("@")[0]))


def request_link(db, now, data):
    email = _email(text(data, "email", 254))
    member = db.execute("SELECT * FROM members WHERE email = ? AND active", (email,)).fetchone()
    if not member:
        raise Refused(404, "That address is not on the members' list. Please ask the treasurer.")
    hour_ago = stamp(now - timedelta(hours=1))
    db.execute("DELETE FROM login_requests WHERE at <= ?", (hour_ago,))
    recent = db.execute("SELECT COUNT(*) FROM login_requests WHERE member_id = ?",
                        (member["id"],)).fetchone()[0]
    if recent >= LINKS_PER_HOUR:
        raise Refused(429, "Too many login links asked for. Use the newest one, or try later.")
    db.execute("INSERT INTO login_requests VALUES (?, ?)", (member["id"], stamp(now)))
    token = secrets.token_urlsafe(32)
    db.execute("REPLACE INTO login_tokens VALUES (?, ?, ?)",
               (member["id"], _hash(token), stamp(now + LINK_LIFETIME)))
    mail.queue(db, email, "login", "Your garden login link",
               f"Hello {member['name']},\n\nUse this link to log in. It works once, for 30 "
               f"minutes, and replaces any earlier link:\n\n{LOGIN_URL}{token}\n")


def log_in(db, now, data):
    token_hash = _hash(text(data, "token", 200))
    link = db.execute("SELECT * FROM login_tokens WHERE hash = ?", (token_hash,)).fetchone()
    if not link or stamp(now) >= link["expires"]:
        raise Refused(401, "That link is no longer good. Ask for a new one.")
    db.execute("DELETE FROM login_tokens WHERE hash = ?", (token_hash,))
    member = get(db, link["member_id"])
    session = secrets.token_urlsafe(32)
    lifetime = TREASURER_SESSION if member["treasurer"] else MEMBER_SESSION
    db.execute("INSERT INTO sessions VALUES (?, ?, ?, ?)",
               (_hash(session), member["id"], stamp(now), stamp(now + lifetime)))
    return {"session": session, "member_id": member["id"],
            "treasurer": bool(member["treasurer"]), "examiner": bool(member["examiner"])}


def from_session(db, now, authorization):
    """The member making this call, or a 401."""
    scheme, _, token = (authorization or "").partition(" ")
    if scheme.lower() == "bearer" and token:
        session = db.execute("SELECT * FROM sessions WHERE hash = ?",
                             (_hash(token.strip()),)).fetchone()
        if session and stamp(now) < session["expires"]:
            member = get(db, session["member_id"])
            # Someone made treasurer since logging in gets the shorter lifetime at once.
            too_old = (member["treasurer"]
                       and now >= parse_stamp(session["created"]) + TREASURER_SESSION)
            if member["active"] and not too_old:
                return member
    raise Refused(401, "Please log in.")


def log_out(db, authorization):
    token = authorization.partition(" ")[2].strip()
    db.execute("DELETE FROM sessions WHERE hash = ?", (_hash(token),))


def _end_access(db, member_id):
    db.execute("DELETE FROM sessions WHERE member_id = ?", (member_id,))
    db.execute("DELETE FROM login_tokens WHERE member_id = ?", (member_id,))


def _tell_of_role_change(db, actor, member, what):
    """So that misuse of treasurer powers gets noticed."""
    recipients = {t["email"] for t in treasurers(db) if t["id"] != actor["id"]}
    recipients.add(member["email"])
    for email in sorted(recipients):
        mail.queue(db, email, "notice", "Garden treasurers have changed",
                   f"{actor['name']} {what} {member['name']} ({member['email']}).\n")


def _roles(data, treasurer=False, examiner=False):
    treasurer = flag(data, "treasurer", treasurer)
    examiner = flag(data, "examiner", examiner)
    if treasurer and examiner:
        raise Refused(400, "The independent examiner cannot also be a treasurer.")
    return treasurer, examiner


def add(db, actor, data):
    """Add a member. Adding a removed member's address brings that same person back."""
    email = _email(text(data, "email", 254))
    name = text(data, "name", 100, one_line=True).strip()
    treasurer, examiner = _roles(data)
    old = db.execute("SELECT * FROM members WHERE email = ?", (email,)).fetchone()
    if old and old["active"]:
        raise Refused(409, "That address already belongs to a member.")
    if old:
        member_id = old["id"]
        db.execute("UPDATE members SET name = ?, treasurer = ?, examiner = ?, active = 1 "
                   "WHERE id = ?", (name, treasurer, examiner, member_id))
    else:
        member_id = db.execute(
            "INSERT INTO members (email, name, treasurer, examiner) VALUES (?, ?, ?, ?)",
            (email, name, treasurer, examiner)).lastrowid
    if treasurer:
        _tell_of_role_change(db, actor, get(db, member_id), "made a treasurer of")
    return member_id


def _find_active(db, member_id):
    member = get(db, member_id)
    if not member or not member["active"]:
        raise Refused(404, "No such member.")
    return member


def _keep_a_treasurer(db, member):
    if member["treasurer"] and len(treasurers(db)) == 1:
        raise Refused(409, "The last treasurer cannot be removed. Appoint another first.")


def change(db, actor, member_id, data):
    """Correct a name or address, or change someone's role."""
    member = _find_active(db, member_id)
    name = text(data, "name", 100, one_line=True).strip() if "name" in data else member["name"]
    email = _email(text(data, "email", 254)) if "email" in data else member["email"]
    treasurer, examiner = _roles(data, bool(member["treasurer"]), bool(member["examiner"]))
    if db.execute("SELECT 1 FROM members WHERE email = ? AND id != ?",
                  (email, member_id)).fetchone():
        raise Refused(409, "That address belongs to someone else.")
    if not treasurer:
        _keep_a_treasurer(db, member)
    db.execute("UPDATE members SET name = ?, email = ?, treasurer = ?, examiner = ? WHERE id = ?",
               (name, email, treasurer, examiner, member_id))
    if email != member["email"]:
        _end_access(db, member_id)
    if treasurer != bool(member["treasurer"]):
        what = "made a treasurer of" if treasurer else "stopped the treasurer role of"
        _tell_of_role_change(db, actor, get(db, member_id), what)


def remove(db, actor, member_id):
    """Their claims stay, and can still be approved and paid."""
    member = _find_active(db, member_id)
    _keep_a_treasurer(db, member)
    db.execute("UPDATE members SET active = 0, treasurer = 0, examiner = 0 WHERE id = ?",
               (member_id,))
    _end_access(db, member_id)
    if member["treasurer"]:
        _tell_of_role_change(db, actor, member, "removed the treasurer")
