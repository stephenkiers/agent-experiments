"""The membership list and logging in."""
import hashlib
import re
import secrets

from .clock import DAY, HOUR
from .db import all_rows, one, record
from .errors import Refused, bad

LINK = "https://club.example/login?token="
EMAIL = re.compile(r"[^@,;<>()\"]+@[^@,;<>()\"]+\.[^@,;<>()\".]+")
FORMER = "Former member"


def clean_email(value):
    """The address with all spaces removed. Lower-case it to compare two addresses."""
    return "".join(value.split()) if isinstance(value, str) else ""


def _email(value):
    email = clean_email(value)
    if len(email) > 254 or not EMAIL.fullmatch(email):
        raise bad("That does not look like an email address.")
    return email


def _name(value):
    name = " ".join(value.split()) if isinstance(value, str) else ""
    if not name or len(name) > 100:
        raise bad("A name is needed, of no more than 100 characters.")
    return name


def _phone(value):
    if value is None:
        return ""
    if not isinstance(value, str) or len(value) > 50:
        raise bad("phone must be text of no more than 50 characters.")
    return value.strip()


def _flag(value, field):
    if not isinstance(value, bool):
        raise bad(f"{field} must be true or false.")
    return int(value)


def _hash(secret):
    return hashlib.sha256(secret.encode("utf-8", "surrogatepass")).hexdigest()


class Members:
    def __init__(self, clock, config, mailer, bookings):
        self.clock = clock
        self.config = config
        self.mail = mailer
        self.bookings = bookings

    def ensure_first_organiser(self, conn, email):
        """On the very first start, create the organiser named by ORGANISER_EMAIL."""
        if one(conn, "SELECT 1 FROM members LIMIT 1"):
            return
        email = clean_email(email)
        if "@" not in email:
            raise ValueError("Set ORGANISER_EMAIL to the first organiser's email address.")
        conn.execute(
            "INSERT INTO members (email, email_key, name, organiser) VALUES (?, ?, ?, 1)",
            (email, email.lower(), "Organiser"),
        )

    def get(self, conn, member_id, active_only=False):
        row = one(conn, "SELECT * FROM members WHERE id = ?", member_id)
        if row is None or (active_only and not row["active"]):
            raise Refused("not_found", "There is no such member.")
        return row

    # -- logging in ---------------------------------------------------------

    def request_link(self, conn, address):
        """Behaves the same to the caller whether or not the address belongs to a member."""
        key = clean_email(address).lower()
        if not key or len(key) > 254:
            raise bad("An email address is needed.")
        now = self.clock.now()
        conn.execute("DELETE FROM login_requests WHERE at <= ?", (now - HOUR,))
        recent = one(conn, "SELECT COUNT(*) AS n FROM login_requests WHERE email_key = ?", key)
        if recent["n"] >= self.config["login_links_per_hour"]:
            return
        conn.execute("INSERT INTO login_requests (email_key, at) VALUES (?, ?)", (key, now))
        member = one(conn, "SELECT * FROM members WHERE email_key = ? AND active", key)
        if member is None:
            return
        token = secrets.token_urlsafe(32)
        conn.execute(
            "INSERT INTO login_tokens VALUES (?, ?, ?)",
            (_hash(token), member["id"], now + self.config["login_link_days"] * DAY),
        )
        self.mail.queue(conn, "login", member, link=LINK + token)

    def log_in(self, conn, token):
        now = self.clock.now()
        row = None
        if isinstance(token, str):
            row = one(
                conn,
                "SELECT m.* FROM login_tokens t JOIN members m ON m.id = t.member_id"
                " WHERE t.hash = ? AND t.expires > ? AND m.active",
                _hash(token), now,
            )
        if row is None:
            raise Refused("not_logged_in", "That link doesn't work. Please ask for a new one.")
        session = secrets.token_urlsafe(32)
        conn.execute(
            "INSERT INTO sessions VALUES (?, ?, ?)",
            (_hash(session), row["id"], now + self.config["session_days"] * DAY),
        )
        return {"session": session, "member_id": row["id"], "organiser": bool(row["organiser"])}

    def for_session(self, conn, session):
        row = one(
            conn,
            "SELECT m.* FROM sessions s JOIN members m ON m.id = s.member_id"
            " WHERE s.hash = ? AND s.expires > ? AND m.active",
            _hash(session), self.clock.now(),
        )
        if row is None:
            raise Refused("not_logged_in", "Please log in.")
        return row

    def log_out(self, conn, session):
        conn.execute("DELETE FROM sessions WHERE hash = ?", (_hash(session),))

    def log_out_everywhere(self, conn, member_id):
        conn.execute("DELETE FROM sessions WHERE member_id = ?", (member_id,))

    # -- the membership list ------------------------------------------------

    def listing(self, conn):
        return [
            {
                "id": m["id"], "name": m["name"], "email": m["email"], "phone": m["phone"],
                "organiser": bool(m["organiser"]), "active": bool(m["active"]),
                "hidden": bool(m["hidden"]),
            }
            for m in all_rows(conn, "SELECT * FROM members ORDER BY id")
        ]

    def add(self, conn, actor, data):
        """Add a member, or switch a removed member's record back on."""
        email = _email(data.get("email"))
        name = _name(data.get("name"))
        phone = _phone(data.get("phone"))
        organiser = _flag(data.get("organiser", False), "organiser")
        old = one(conn, "SELECT * FROM members WHERE email_key = ?", email.lower())
        if old is not None and old["active"]:
            raise Refused("duplicate_email", "A member already has that email address.")
        if old is None:
            member_id = conn.execute(
                "INSERT INTO members (email, email_key, name, phone, organiser)"
                " VALUES (?, ?, ?, ?, ?)",
                (email, email.lower(), name, phone, organiser),
            ).lastrowid
        else:
            member_id = old["id"]
            conn.execute(
                "UPDATE members SET email = ?, name = ?, phone = ?, organiser = ?, active = 1"
                " WHERE id = ?",
                (email, name, phone, organiser, member_id),
            )
        record(conn, self.clock.now(), actor["id"], "member_added", member_id)
        self.mail.queue(conn, "welcome", self.get(conn, member_id))
        return member_id

    def change(self, conn, actor, member_id, data):
        if not actor["organiser"]:
            if member_id != actor["id"] or set(data) - {"name", "phone"}:
                raise Refused("not_allowed", "You can change only your own name and phone number.")
        member = self.get(conn, member_id, active_only=True)
        changes = {}
        if "name" in data:
            changes["name"] = _name(data["name"])
        if "phone" in data:
            changes["phone"] = _phone(data["phone"])
        if "hidden" in data:
            changes["hidden"] = _flag(data["hidden"], "hidden")
        if "organiser" in data:
            changes["organiser"] = _flag(data["organiser"], "organiser")
        if "email" in data:
            email = _email(data["email"])
            other = one(conn, "SELECT id FROM members WHERE email_key = ?", email.lower())
            if other is not None and other["id"] != member_id:
                raise Refused("duplicate_email", "A member already has that email address.")
            changes["email"] = email
            changes["email_key"] = email.lower()
        changes = {k: v for k, v in changes.items() if member[k] != v}
        if not changes:
            return
        if changes.get("organiser") == 0:
            self._keep_an_organiser(conn, member)
            conn.execute("DELETE FROM contacts WHERE member_id = ?", (member_id,))
        if "email_key" in changes:
            # Links already sent went to the old address.
            conn.execute("DELETE FROM login_tokens WHERE member_id = ?", (member_id,))
        if "email" in changes:
            self.mail.readdress(conn, member_id, changes["email"])
        columns = ", ".join(f"{column} = ?" for column in changes)  # fixed names, from above
        conn.execute(f"UPDATE members SET {columns} WHERE id = ?", (*changes.values(), member_id))
        record(conn, self.clock.now(), actor["id"], "member_changed", member_id)

    def remove(self, conn, actor, member_id):
        """Switch a member off. Their record and past trips are kept."""
        member = self.get(conn, member_id)
        if not member["active"]:
            return
        self._keep_an_organiser(conn, member)
        conn.execute("UPDATE members SET active = 0, organiser = 0 WHERE id = ?", (member_id,))
        for table in ("sessions", "login_tokens", "contacts", "mail"):
            conn.execute(f"DELETE FROM {table} WHERE member_id = ?", (member_id,))
        record(conn, self.clock.now(), actor["id"], "member_removed", member_id)
        self.bookings.release_member(conn, actor, member)

    def erase(self, conn, actor, member_id):
        """Remove a member and wipe who they were, leaving an anonymous place in the history."""
        member = self.get(conn, member_id)
        if member["erased"]:
            return
        self.remove(conn, actor, member_id)
        conn.execute("DELETE FROM login_requests WHERE email_key = ?", (member["email_key"],))
        conn.execute("DELETE FROM mail WHERE about_id = ? OR member_id = ?", (member_id, member_id))
        conn.execute(
            "UPDATE signups SET guest_name = 'Former guest'"
            " WHERE member_id = ? AND guest_name IS NOT NULL",
            (member_id,),
        )
        conn.execute(
            "UPDATE members SET name = ?, email = NULL, email_key = NULL, phone = '', erased = 1"
            " WHERE id = ?",
            (FORMER, member_id),
        )
        record(conn, self.clock.now(), actor["id"], "member_erased", member_id)

    def _keep_an_organiser(self, conn, member):
        if member["organiser"] and member["active"]:
            others = one(
                conn,
                "SELECT COUNT(*) AS n FROM members WHERE organiser AND active AND id != ?",
                member["id"],
            )
            if not others["n"]:
                raise Refused(
                    "last_organiser",
                    "The club must have an organiser. Make someone else an organiser first.",
                )
