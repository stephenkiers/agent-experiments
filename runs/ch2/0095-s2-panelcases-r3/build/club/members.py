"""Members, login links and sessions."""
import hashlib
import secrets
from datetime import timedelta

from . import journal
from .clock import to_iso
from .errors import Refused, bad
from .validate import boolean, clean_email, email_key, text

NOT_LOGGED_IN = "Please log in again."


def _hash(secret):
    return hashlib.sha256(secret.encode("utf-8", "surrogatepass")).hexdigest()


def _email(value):
    address = clean_email(value)
    if address is None:
        raise bad("Please give a valid email address.")
    return address


class Members:
    def __init__(self, db, config, bookings, mailbox):
        self.db, self.config, self.bookings, self.mailbox = db, config, bookings, mailbox

    def get(self, member_id):
        row = self.db.one("SELECT * FROM members WHERE id = ?", member_id)
        if row is None:
            raise Refused("There is no such member.", 404)
        return row

    def active(self, member_id):
        member = self.get(member_id)
        if not member["active"]:
            raise Refused("That member has been switched off.")
        return member

    def listing(self):
        return [
            {"id": m["id"], "name": m["name"], "email": m["email"], "phone": m["phone"],
             "organiser": bool(m["organiser"]), "active": bool(m["active"]), "erased": bool(m["erased"])}
            for m in self.db.all("SELECT * FROM members ORDER BY id")
        ]

    # ---- organisers managing members

    def add(self, body, by, now):
        address = _email(body.get("email"))
        name = text(body.get("name"), "name")
        phone = text(body.get("phone"), "phone number", required=False, limit=50)
        organiser = boolean(body.get("organiser", False), "organiser")
        existing = self.db.one("SELECT * FROM members WHERE email_key = ?", email_key(address))
        if existing and existing["active"]:
            raise Refused("There is already a member with that email address.")
        if existing:
            member_id = existing["id"]
            self.db.run("UPDATE members SET email = ?, name = ?, phone = ?, organiser = ?, active = 1 WHERE id = ?",
                        address, name, phone, organiser, member_id)
        else:
            member_id = self.db.run(
                "INSERT INTO members (email, email_key, name, phone, organiser) VALUES (?, ?, ?, ?, ?)",
                address, email_key(address), name, phone, organiser).lastrowid
        journal.record(self.db, now, by, "add_member", member_id, organiser=organiser)
        return member_id

    def change(self, member_id, body, by, now):
        member = self.get(member_id)
        if member["erased"]:
            raise Refused("This member's details have been erased.")
        changes = {}
        if "name" in body:
            changes["name"] = text(body["name"], "name")
        if "phone" in body:
            changes["phone"] = text(body["phone"], "phone number", required=False, limit=50)
        if "organiser" in body:
            changes["organiser"] = int(boolean(body["organiser"], "organiser"))
        if "email" in body:
            changes["email"] = _email(body["email"])
            changes["email_key"] = email_key(changes["email"])
            other = self.db.one("SELECT id FROM members WHERE email_key = ?", changes["email_key"])
            if other and other["id"] != member_id:
                raise Refused("Another member record already has that email address.")
        changes = {key: value for key, value in changes.items() if value != member[key]}
        if not changes:
            return
        if changes.get("organiser") == 0 and member["active"]:
            self._keep_an_organiser(member)
            self.db.run("DELETE FROM contacts WHERE member_id = ?", member_id)
        for column, value in changes.items():
            self.db.run(f"UPDATE members SET {column} = ? WHERE id = ?", value, member_id)
        if "email_key" in changes:
            # Links sent to the old address must stop working. Logged-in phones stay.
            self.db.run("DELETE FROM login_tokens WHERE member_id = ?", member_id)
            self.mailbox.discard(topic="login", to_member=member_id)
        journal.record(self.db, now, by, "change_member", member_id,
                       changed=sorted(key for key in changes if key != "email_key"))

    def _keep_an_organiser(self, member):
        if not member["organiser"]:
            return
        others = self.db.one("SELECT COUNT(*) FROM members WHERE organiser = 1 AND active = 1 AND id != ?",
                             member["id"])[0]
        if not others:
            raise Refused("This is the only organiser. Make someone else an organiser first.")

    def switch_off(self, member_id, by, now):
        member = self.get(member_id)
        if not member["active"]:
            return
        self._keep_an_organiser(member)
        self.db.run("UPDATE members SET active = 0 WHERE id = ?", member_id)
        self.sign_out_everywhere(member_id)
        self.db.run("DELETE FROM login_tokens WHERE member_id = ?", member_id)
        # Before places are passed on, so no notice goes to them.
        self.db.run("DELETE FROM contacts WHERE member_id = ?", member_id)
        self.mailbox.discard(to_member=member_id)
        journal.record(self.db, now, by, "switch_off_member", member_id)
        self.bookings.take_off_everything(member_id, by, now)

    def erase(self, member_id, by, now):
        member = self.get(member_id)
        if member["erased"]:
            return
        if member["active"]:
            raise Refused("Switch the member off before erasing their details.")
        # Unsent mail to them, or about them, goes; so does the text of sent mail.
        self.db.run("DELETE FROM mail WHERE to_member = ? OR about_member = ?", member_id, member_id)
        self.db.run("DELETE FROM login_requests WHERE email_key = ?", member["email_key"])
        self.db.run("UPDATE bookings SET guest_name = 'Guest' WHERE member_id = ? AND guest_name IS NOT NULL",
                    member_id)
        self.db.run("UPDATE members SET email = NULL, email_key = NULL, name = 'Former member', phone = '',"
                    " organiser = 0, erased = 1 WHERE id = ?", member_id)
        journal.record(self.db, now, by, "erase_member", member_id)

    # ---- logging in

    def request_link(self, address, now):
        """Does nothing visible for strangers, so nobody can find out who is a member."""
        key = email_key(_email(address))
        self.db.run("DELETE FROM login_requests WHERE at <= ?", to_iso(now - timedelta(hours=1)))
        recent = self.db.one("SELECT COUNT(*) FROM login_requests WHERE email_key = ?", key)[0]
        if recent >= self.config.login_links_per_hour:
            return
        self.db.run("INSERT INTO login_requests (email_key, at) VALUES (?, ?)", key, to_iso(now))
        member = self.db.one("SELECT * FROM members WHERE email_key = ? AND active = 1", key)
        if member is None:
            return
        token = secrets.token_urlsafe(32)
        days = self.config.login_link_days
        self.db.run("INSERT INTO login_tokens (hash, member_id, expires_at) VALUES (?, ?, ?)",
                    _hash(token), member["id"], to_iso(now + timedelta(days=days)))
        separator = "&" if "?" in self.config.login_url else "?"
        self.mailbox.queue("login", {"link": f"{self.config.login_url}{separator}token={token}", "days": days},
                           now, topic="login", to_member=member["id"])

    def log_in(self, token, now):
        if not isinstance(token, str):
            raise bad("The login link is missing.")
        row = self.db.one(
            "SELECT m.* FROM login_tokens t JOIN members m ON m.id = t.member_id"
            " WHERE t.hash = ? AND t.expires_at > ? AND m.active = 1", _hash(token), to_iso(now))
        if row is None:
            raise Refused("That login link no longer works. Please ask for a new one.", 401)
        session = secrets.token_urlsafe(32)
        self.db.run("INSERT INTO sessions (hash, member_id, expires_at) VALUES (?, ?, ?)",
                    _hash(session), row["id"], to_iso(now + timedelta(days=self.config.session_days)))
        return {"session": session, "member_id": row["id"], "organiser": bool(row["organiser"])}

    def signed_in(self, session, now):
        row = self.db.one(
            "SELECT m.* FROM sessions s JOIN members m ON m.id = s.member_id"
            " WHERE s.hash = ? AND s.expires_at > ? AND m.active = 1", _hash(session), to_iso(now))
        if row is None:
            raise Refused(NOT_LOGGED_IN, 401)
        return row

    def sign_out(self, session):
        self.db.run("DELETE FROM sessions WHERE hash = ?", _hash(session))

    def sign_out_everywhere(self, member_id):
        self.db.run("DELETE FROM sessions WHERE member_id = ?", member_id)
