"""Members: adding, changing, switching off and erasing.

A member is never deleted: switching off keeps the record for the trip history,
and erasing also wipes who they were. The club always keeps at least one active
organiser.

Other parts of the service react through app.on_switched_off and app.on_demoted
(see app.py).
"""
from .. import actionlog, auth, emails, mail
from ..errors import Refusal
from ..web import MEMBER, ORGANISER

MAX_NAME, MAX_PHONE, MAX_EMAIL = 200, 50, 254


def _name(value):
    if not isinstance(value, str) or not value.strip() or len(value.strip()) > MAX_NAME:
        raise Refusal("invalid_input", f"A name of up to {MAX_NAME} characters is needed.")
    return value.strip()


def _phone(value):
    """Optional: null and "" both mean none."""
    if value is None:
        return ""
    if not isinstance(value, str) or len(value.strip()) > MAX_PHONE:
        raise Refusal("invalid_input", f"A phone number must be text of up to {MAX_PHONE} characters.")
    return value.strip()


def _email(value):
    if not emails.is_valid(value) or len(emails.clean(value)) > MAX_EMAIL:
        raise Refusal("invalid_input", "A valid email address is needed.")
    return emails.clean(value)


def _organiser(value):
    if not isinstance(value, bool):
        raise Refusal("invalid_input", "organiser must be true or false.")
    return int(value)


def _own_details(member):
    return {"id": member["id"], "name": member["name"], "email": member["email"],
            "phone": member["phone"], "organiser": bool(member["organiser"])}


def _find(db, member_id):
    member = db.execute("SELECT * FROM members WHERE id = ?", (member_id,)).fetchone()
    if member is None:
        raise Refusal("not_found", "There is no such member.")
    return member


def _is_erased(member):
    return member["email"] is None


def _keep_an_organiser(db, member):
    """Refuse if `member` is the only active organiser."""
    if member["organiser"] and member["active"] and not db.execute(
            "SELECT 1 FROM members WHERE organiser = 1 AND active = 1 AND id != ?", (member["id"],)).fetchone():
        raise Refusal("last_organiser", "The club must always have an organiser. Make someone else one first.")


def _update(db, member_id, changes):
    """`changes` maps column names (fixed in this module, never from a caller) to values."""
    columns = ", ".join(f"{column} = ?" for column in changes)
    db.execute(f"UPDATE members SET {columns} WHERE id = ?", (*changes.values(), member_id))


def _cancel_login_links(db, member_id):
    db.execute("DELETE FROM login_links WHERE member_id = ?", (member_id,))
    mail.withdraw(db, auth.login_mail_label(member_id))


def register(app):

    def add(request):
        body, db = request.body, request.db
        address = _email(body.get("email"))
        details = {"name": _name(body.get("name")), "email": address,
                   "organiser": _organiser(body.get("organiser", False)), "active": 1}
        if "phone" in body:
            details["phone"] = _phone(body["phone"])
        old = db.execute("SELECT * FROM members WHERE email_key = ?", (emails.key(address),)).fetchone()
        if old is None:
            member_id = db.execute(
                "INSERT INTO members (name, email, email_key, phone, organiser) VALUES (?, ?, ?, ?, ?)",
                (details["name"], address, emails.key(address), details.get("phone", ""),
                 details["organiser"])).lastrowid
        elif old["active"]:
            raise Refusal("email_taken", "There is already a member with that email address.")
        else:  # someone coming back gets their old record and history
            member_id = old["id"]
            _update(db, member_id, details)
        actionlog.record(db, request.now, request.member["id"], "member_added", member_id)
        return 201, {"id": member_id}

    def list_all(request):
        rows = request.db.execute("SELECT * FROM members ORDER BY id")
        return {"members": [dict(_own_details(row), active=bool(row["active"])) for row in rows]}

    def change(request, member, changes):
        """Save those of `changes` that differ, and log them. Returns {}."""
        db = request.db
        changes = {column: value for column, value in changes.items() if member[column] != value}
        if not changes:
            return {}
        demoted = changes.get("organiser") == 0
        if demoted:
            _keep_an_organiser(db, member)
        if "email" in changes:
            key = emails.key(changes["email"])
            if db.execute("SELECT 1 FROM members WHERE email_key = ? AND id != ?",
                          (key, member["id"])).fetchone():
                raise Refusal("email_taken", "Another member, perhaps a switched-off one, has that email address.")
            changes["email_key"] = key
            if key != member["email_key"]:
                _cancel_login_links(db, member["id"])  # they went to the old address
        _update(db, member["id"], changes)
        if demoted:
            for hook in app.on_demoted:
                hook(db, member["id"], request.now)
        actionlog.record(db, request.now, request.member["id"], "member_changed", member["id"])
        return {}

    def edit(request):
        member = _find(request.db, request.params["id"])
        if _is_erased(member):
            raise Refusal("not_allowed", "That member has been erased and cannot be changed.")
        checks = {"name": _name, "phone": _phone, "email": _email, "organiser": _organiser}
        return change(request, member, {field: check(request.body[field])
                                        for field, check in checks.items() if field in request.body})

    def edit_own(request):
        body, member = request.body, request.member
        # A screen may send these back unchanged; only a real change is refused.
        if "email" in body and body["email"] != member["email"]:
            raise Refusal("not_allowed", "Only an organiser can change an email address.")
        if "organiser" in body and body["organiser"] is not bool(member["organiser"]):
            raise Refusal("not_allowed", "That can only be changed from the organisers' member list.")
        checks = {"name": _name, "phone": _phone}
        return change(request, member, {field: check(body[field])
                                        for field, check in checks.items() if field in body})

    def deactivate(request, member):
        """Log them out, kill their links and let the rest of the service react."""
        db = request.db
        _keep_an_organiser(db, member)
        _update(db, member["id"], {"active": 0})
        auth.end_all_sessions(db, member["id"])
        _cancel_login_links(db, member["id"])
        for hook in app.on_switched_off:
            hook(db, member["id"], request.now)

    def switch_off(request):
        member = _find(request.db, request.params["id"])
        if member["active"]:
            deactivate(request, member)
            actionlog.record(request.db, request.now, request.member["id"], "member_switched_off", member["id"])
        return {}

    def erase(request):
        db = request.db
        member = _find(db, request.params["id"])
        if _is_erased(member):
            return {}
        if member["active"]:
            deactivate(request, member)
        db.execute("DELETE FROM link_requests WHERE email_hash = ?", (auth.token_hash(member["email_key"]),))
        mail.discard(db, member["email"])
        _update(db, member["id"], {"name": actionlog.ERASED, "email": None, "email_key": None,
                                   "phone": "", "organiser": 0})
        actionlog.record(db, request.now, request.member["id"], "member_erased", member["id"])
        return {}

    router = app.router
    router.add("POST", "/members", add, ORGANISER)
    router.add("GET", "/members", list_all, ORGANISER)
    router.add("GET", "/members/me", lambda request: _own_details(request.member), MEMBER)
    router.add("PATCH", "/members/me", edit_own, MEMBER)
    router.add("PATCH", "/members/{id}", edit, ORGANISER)
    router.add("DELETE", "/members/{id}", switch_off, ORGANISER)
    router.add("POST", "/members/{id}/erase", erase, ORGANISER)
