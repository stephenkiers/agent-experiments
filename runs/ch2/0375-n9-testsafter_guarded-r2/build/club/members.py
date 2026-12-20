"""Members: adding, changing, removing and erasing them."""

from . import booking, clock, notify
from .config import EMAIL_PATTERN
from .db import all_rows, one
from .errors import Refused, bad

FORMER = "Former member"


def clean_email(value):
    """Return (address to use, key for comparing). Spaces and case are ignored."""
    if not isinstance(value, str):
        raise bad("An email address is needed.")
    address = "".join(value.split())
    if len(address) > 254 or not EMAIL_PATTERN.match(address):
        raise bad("That does not look like an email address.")
    return address, address.casefold()


def clean_text(value, what, required=False, limit=200):
    """One line of text with tidy spacing."""
    if not isinstance(value, str):
        raise bad(f"The {what} must be text.")
    value = " ".join(value.split())
    if required and not value:
        raise bad(f"A {what} is needed.")
    if len(value) > limit:
        raise bad(f"The {what} is too long.")
    return value


def clean_flag(value, what):
    if not isinstance(value, bool):
        raise bad(f"{what} must be true or false.")
    return value


def get(conn, member_id):
    row = one(conn, "SELECT * FROM members WHERE id = ?", member_id)
    if row is None or row["erased"]:
        raise Refused("not_found", "There is no such member.")
    return row


def check_not_last_organiser(conn, row):
    if row["organiser"] and row["active"]:
        count = one(conn, "SELECT COUNT(*) FROM members WHERE organiser = 1 AND active = 1")[0]
        if count <= 1:
            raise Refused("last_organiser", "The club must have at least one organiser. "
                          "Make someone else an organiser first.")


def add(app, conn, body, actor_id, now):
    email, key = clean_email(body.get("email"))
    name = clean_text(body.get("name"), "name", required=True)
    phone = clean_text(body.get("phone") or "", "phone number", limit=50)
    organiser = clean_flag(body.get("organiser", False), "organiser")
    old = one(conn, "SELECT * FROM members WHERE email_key = ?", key)
    if old is not None and old["active"]:
        raise Refused("duplicate_email", "A member with that email address already exists.")
    if old is None:
        member_id = conn.execute(
            "INSERT INTO members (email, email_key, name, phone, organiser) VALUES (?,?,?,?,?)",
            (email, key, name, phone, organiser)).lastrowid
    else:
        # A returning member gets their old record, and history, back.
        member_id = old["id"]
        conn.execute("UPDATE members SET email = ?, name = ?, phone = ?, organiser = ?,"
                     " active = 1 WHERE id = ?", (email, name, phone, organiser, member_id))
    booking.record(conn, now, actor_id, "member_added", member_id)
    notify.member(app, conn, "welcome", member_id)
    return member_id


def change(app, conn, member_id, body, actor, now):
    row = get(conn, member_id)
    allowed = {"name", "phone", "email", "organiser", "hidden"}
    if not actor["organiser"]:
        if member_id != actor["id"] or set(body) & {"email", "organiser", "hidden"}:
            raise Refused("not_allowed", "You can only change your own name and phone number.")
    if not row["active"]:
        raise Refused("not_found", "That person is no longer a member.")
    changes = {}
    if "name" in body:
        changes["name"] = clean_text(body["name"], "name", required=True)
    if "phone" in body:
        changes["phone"] = clean_text(body["phone"] or "", "phone number", limit=50)
    if "email" in body:
        changes["email"], changes["email_key"] = clean_email(body["email"])
        other = one(conn, "SELECT id FROM members WHERE email_key = ?", changes["email_key"])
        if other is not None and other["id"] != member_id:
            raise Refused("duplicate_email", "A member with that email address already exists.")
    for flag in ("organiser", "hidden"):
        if flag in body:
            changes[flag] = clean_flag(body[flag], flag)
    if not set(body) & allowed:
        return
    if changes.get("organiser") is False:
        check_not_last_organiser(conn, row)
        conn.execute("DELETE FROM contacts WHERE member_id = ?", (member_id,))
    if changes.get("email_key", row["email_key"]) != row["email_key"]:
        # Links sent to the old address must stop working.
        conn.execute("DELETE FROM login_tokens WHERE member_id = ?", (member_id,))
        # Unsent mail follows the member, except login emails, whose links are now dead.
        conn.execute("DELETE FROM mail WHERE member_id = ? AND kind = 'login'", (member_id,))
    columns = ", ".join(f"{column} = ?" for column in changes)  # names are fixed above
    conn.execute(f"UPDATE members SET {columns} WHERE id = ?", (*changes.values(), member_id))
    if "email" in changes:
        conn.execute("UPDATE mail SET recipient = ? WHERE member_id = ?",
                     (changes["email"], member_id))
    booking.record(conn, now, actor["id"], "member_changed", member_id)


def remove(app, conn, member_id, actor_id, now, action="member_removed"):
    """Switch a member off and pass on their future places. They are not emailed."""
    row = get(conn, member_id)
    if not row["active"]:
        return
    check_not_last_organiser(conn, row)
    conn.execute("UPDATE members SET active = 0 WHERE id = ?", (member_id,))
    for table in ("sessions", "login_tokens", "contacts", "mail"):
        conn.execute(f"DELETE FROM {table} WHERE member_id = ?", (member_id,))
    booking.record(conn, now, actor_id, action, member_id)
    future = all_rows(
        conn,
        "SELECT t.*, s.status AS signup_status FROM signups s JOIN trips t ON t.id = s.trip_id"
        " WHERE s.member_id = ? AND t.starts_at > ?",
        member_id, clock.stamp(now))
    for trip in future:
        conn.execute("DELETE FROM signups WHERE trip_id = ? AND member_id = ?",
                     (trip["id"], member_id))
        booking.record(conn, now, actor_id, "dropped_out", member_id, trip["id"])
        # A cancelled trip may be reopened, but there is no news to pass on yet.
        if trip["signup_status"] == "going" and not trip["cancelled"]:
            booking.news_for_contacts(app, conn, trip, now,
                                      f"{row['name']} has left the club and dropped out.", row)
        booking.settle(app, conn, trip["id"], now, actor_id)


def erase(app, conn, member_id, actor_id, now):
    """Remove a member and wipe their details, leaving an anonymous history."""
    row = get(conn, member_id)
    # First, so that news queued by the removal below still reaches organisers.
    conn.execute("DELETE FROM mail WHERE member_id = ? OR about_id = ?", (member_id, member_id))
    if row["active"]:
        remove(app, conn, member_id, actor_id, now, action="member_erased")
    else:
        booking.record(conn, now, actor_id, "member_erased", member_id)
    conn.execute("DELETE FROM login_requests WHERE email_key = ?", (row["email_key"],))
    conn.execute("UPDATE signups SET guest_name = 'Guest' WHERE member_id = ?"
                 " AND guest_name IS NOT NULL", (member_id,))
    conn.execute("UPDATE members SET email = NULL, email_key = NULL, name = ?, phone = '',"
                 " organiser = 0, erased = 1 WHERE id = ?", (FORMER, member_id))


def listing(conn):
    rows = all_rows(conn, "SELECT * FROM members WHERE erased = 0 ORDER BY id")
    return [
        {
            "id": row["id"], "name": row["name"], "email": row["email"], "phone": row["phone"],
            "organiser": bool(row["organiser"]), "active": bool(row["active"]),
            "hidden": bool(row["hidden"]),
        }
        for row in rows
    ]


def log_entries(conn):
    """The record of actions, with people shown by email address."""
    who = {row["id"]: row["email"] or FORMER for row in all_rows(conn, "SELECT * FROM members")}
    return [
        {
            "at": row["at"], "by": who.get(row["by_id"]), "action": row["action"],
            "member": who.get(row["member_id"]), "trip_id": row["trip_id"],
        }
        for row in all_rows(conn, "SELECT * FROM log ORDER BY id")
    ]
