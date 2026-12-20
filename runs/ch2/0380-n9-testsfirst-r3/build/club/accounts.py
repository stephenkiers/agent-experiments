"""Members, login links and sessions."""
import hashlib
import re
import secrets
from datetime import timedelta

from . import clock
from .errors import Refused, invalid

LINK = "https://club.example/login?token="


def clean_email(value):
    """Addresses are compared ignoring case and spaces."""
    if not isinstance(value, str):
        raise invalid("An email address is needed.")
    email = "".join(value.split())
    if len(email) > 254 or not re.fullmatch(r"[^@,;<>]+@[^@,;<>]+", email):
        raise invalid("That is not an email address.")
    return email


def clean_text(value, label, limit=100, required=True):
    if value is None and not required:
        return ""
    if not isinstance(value, str):
        raise invalid(f"The {label} must be text.")
    text = " ".join(value.split())
    if required and not text:
        raise invalid(f"The {label} must not be blank.")
    if len(text) > limit:
        raise invalid(f"The {label} is too long.")
    return text


def clean_flag(value):
    if not isinstance(value, bool):
        raise invalid("organiser must be true or false.")
    return value


def short_name(name):
    """'Mary Jane Oakes' becomes 'Mary O.', which is all other members see."""
    parts = name.split()
    return f"{parts[0]} {parts[-1][0].upper()}." if len(parts) > 1 else name


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


class Accounts:
    def __init__(self, db, config, mailer, history):
        self.db, self.config, self.mailer, self.history = db, config, mailer, history

    def create_first_organiser(self, email):
        with self.db.transaction():
            if self.db.one("SELECT 1 FROM members") is None:
                email = clean_email(email)
                self.db.run("INSERT INTO members (email, email_key, name, phone, organiser) "
                            "VALUES (?,?,?,?,1)", email, email.lower(), "Organiser", "")

    def get(self, member_id):
        row = None
        if type(member_id) is int and 0 < member_id < 2**62:
            row = self.db.one("SELECT * FROM members WHERE id = ?", member_id)
        if row is None:
            raise Refused(404, "not_found", "There is no such member.")
        return row

    def club_contact(self):
        return self.config["club_contact"].strip() or self.get(1)["email"]

    # Logging in

    def _new_token(self, kind, member_id, now, days):
        token = secrets.token_urlsafe(32)
        self.db.run("DELETE FROM tokens WHERE expires_at < ?", clock.stamp(now))
        self.db.run("INSERT INTO tokens VALUES (?,?,?,?)", digest(token), kind, member_id,
                    clock.stamp(now + timedelta(days=days)))
        return token

    def _token_owner(self, kind, token, now):
        if not isinstance(token, str):
            return None
        return self.db.one(
            "SELECT m.* FROM tokens t JOIN members m ON m.id = t.member_id "
            "WHERE t.hash = ? AND t.kind = ? AND t.expires_at >= ? AND m.active",
            digest(token), kind, clock.stamp(now))

    def request_link(self, email, now):
        """Says nothing about whether the address belongs to a member."""
        key = clean_email(email).lower()
        self.db.run("DELETE FROM link_requests WHERE at <= ?",
                    clock.stamp(now - timedelta(hours=1)))
        count = self.db.one("SELECT COUNT(*) FROM link_requests WHERE email_key = ?", key)[0]
        if count >= self.config["login_links_per_hour"]:
            return
        self.db.run("INSERT INTO link_requests VALUES (?,?)", key, clock.stamp(now))
        member = self.db.one("SELECT * FROM members WHERE email_key = ? AND active", key)
        if member:
            token = self._new_token("link", member["id"], now, self.config["login_link_days"])
            self.mailer.queue("login", member["email"],
                              {"name": member["name"], "link": LINK + token},
                              [self.club_contact()], member_id=member["id"])

    def log_in(self, token, now):
        member = self._token_owner("link", token, now)
        if member is None:
            raise Refused(401, "bad_link", "That link has expired or is not valid. "
                          "Please ask for a new one.")
        session = self._new_token("session", member["id"], now, self.config["session_days"])
        return {"session": session, "member_id": member["id"],
                "organiser": bool(member["organiser"])}

    def signed_in(self, session, now):
        member = self._token_owner("session", session, now)
        if member is None:
            raise Refused(401, "not_logged_in", "Please log in.")
        return member

    def log_out(self, session):
        self.db.run("DELETE FROM tokens WHERE hash = ?", digest(session))

    def log_out_everywhere(self, member_id):
        self.db.run("DELETE FROM tokens WHERE member_id = ? AND kind = 'session'", member_id)

    # Managing members

    def listing(self):
        return [{"id": m["id"], "name": m["name"], "email": m["email"], "phone": m["phone"],
                 "organiser": bool(m["organiser"]), "active": bool(m["active"])}
                for m in self.db.all("SELECT * FROM members ORDER BY id")]

    def count(self):
        """How many members the club has now; removed ones are not counted."""
        return self.db.one("SELECT COUNT(*) FROM members WHERE active")[0]

    def add(self, body, actor, now):
        email = clean_email(body.get("email"))
        name = clean_text(body.get("name"), "name")
        phone = clean_text(body.get("phone"), "phone number", 50, required=False)
        organiser = clean_flag(body.get("organiser", False))
        old = self.db.one("SELECT * FROM members WHERE email_key = ?", email.lower())
        if old and old["active"]:
            raise Refused(409, "email_taken", "A member already has that email address.")
        if old:
            member_id = old["id"]
            self.db.run("UPDATE members SET email = ?, name = ?, phone = ?, organiser = ?, "
                        "active = 1 WHERE id = ?", email, name, phone, organiser, member_id)
        else:
            member_id = self.db.run(
                "INSERT INTO members (email, email_key, name, phone, organiser) "
                "VALUES (?,?,?,?,?)", email, email.lower(), name, phone, organiser).lastrowid
        self.history.record(now, actor, "member_added", self.get(member_id))
        self.mailer.queue("welcome", email, {"name": name}, [self.club_contact()],
                          member_id=member_id)
        return member_id

    def _keep_an_organiser(self, member):
        if member["organiser"] and member["active"] and self.db.one(
                "SELECT COUNT(*) FROM members WHERE organiser AND active")[0] == 1:
            raise Refused(409, "last_organiser", "The club must keep at least one organiser.")

    def change(self, member_id, body, actor, now):
        member = self.get(member_id)
        if not member["active"]:
            raise Refused(404, "not_found", "That member has been removed.")
        email, name = member["email"], member["name"]
        phone, organiser = member["phone"], bool(member["organiser"])
        if "email" in body:
            email = clean_email(body["email"])
            if self.db.one("SELECT 1 FROM members WHERE email_key = ? AND id != ?",
                           email.lower(), member_id):
                raise Refused(409, "email_taken", "A member already has that email address.")
        if "name" in body:
            name = clean_text(body["name"], "name")
        if "phone" in body:
            phone = clean_text(body["phone"], "phone number", 50, required=False)
        if "organiser" in body:
            organiser = clean_flag(body["organiser"])
        if not organiser:
            self._keep_an_organiser(member)
            self.db.run("DELETE FROM contacts WHERE member_id = ?", member_id)
        if email.lower() != member["email_key"]:
            # Links sent to the old address must not keep working.
            self.db.run("DELETE FROM tokens WHERE member_id = ? AND kind = 'link'", member_id)
            # An unsent login email carries one of those links; other unsent mail moves.
            self.mailer.withdraw(["login"], member_id=member_id)
            self.mailer.readdress(member_id, email)
        self.db.run("UPDATE members SET email = ?, email_key = ?, name = ?, phone = ?, "
                    "organiser = ? WHERE id = ?",
                    email, email.lower(), name, phone, organiser, member_id)
        self.history.record(now, actor, "member_changed", self.get(member_id))

    def switch_off(self, member_id, actor, now):
        """Returns False if they were already switched off."""
        member = self.get(member_id)
        if not member["active"]:
            return False
        self._keep_an_organiser(member)
        self.db.run("UPDATE members SET active = 0 WHERE id = ?", member_id)
        self.db.run("DELETE FROM tokens WHERE member_id = ?", member_id)
        self.db.run("DELETE FROM contacts WHERE member_id = ?", member_id)
        self.mailer.withdraw(member_id=member_id)
        self.history.record(now, actor, "member_removed", member)
        return True
