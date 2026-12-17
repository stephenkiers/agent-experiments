"""Adding, changing, switching off and erasing members.

A member is never deleted: the trip history and the log refer to them. An erased
member is a switched-off one with no address (email_key is NULL) or phone.
"""

from . import actionlog, auth
from .clock import iso
from .errors import ApiError
from .members import (FORMER_MEMBER, MAX_EMAIL, MAX_NAME, MAX_PHONE, email_key,
                      looks_like_email)


def _name(value):
    name = " ".join(value.split()) if isinstance(value, str) else ""
    if not name or len(name) > MAX_NAME:
        raise ApiError("invalid_input", f"A name is needed, up to {MAX_NAME} letters.")
    return name


def _email(value):
    address = "".join(value.split()) if isinstance(value, str) else ""
    if not looks_like_email(value) or len(address) > MAX_EMAIL:
        raise ApiError("invalid_input", "A valid email address is needed.")
    return address


def _phone(value):
    if value is None:
        return ""
    if not isinstance(value, str) or len(value.strip()) > MAX_PHONE:
        raise ApiError("invalid_input", "The phone number must be text, or blank.")
    return value.strip()


def _flag(value):
    if not isinstance(value, bool):
        raise ApiError("invalid_input", "'organiser' must be true or false.")
    return value


_FIELDS = {"name": _name, "email": _email, "phone": _phone, "organiser": _flag}


def _row(conn, member_id):
    row = conn.execute("SELECT * FROM members WHERE id = ?", (member_id,)).fetchone()
    if row is None:
        raise ApiError("not_found", "There is no such member.")
    return row


def _by_key(conn, key):
    return conn.execute("SELECT * FROM members WHERE email_key = ?", (key,)).fetchone()


def _update(conn, member_id, values):
    """`values` maps column names (never taken from the request) to new values."""
    columns = ", ".join(f"{column} = ?" for column in values)
    conn.execute(f"UPDATE members SET {columns} WHERE id = ?",
                 (*values.values(), member_id))


def _keep_an_organiser(conn, row):
    """Call before taking away this member's organiser powers."""
    if row["organiser"] and row["active"] and not conn.execute(
            "SELECT 1 FROM members WHERE organiser = 1 AND active = 1 AND id <> ?",
            (row["id"],)).fetchone():
        raise ApiError("last_organiser",
                       "The club must have an organiser. Make someone else one first.")


def _drop_login_links(conn, member_id, address):
    conn.execute("DELETE FROM login_links WHERE member_id = ?", (member_id,))
    conn.execute("DELETE FROM mail WHERE kind = 'login' AND recipient = ?", (address,))


def _shut_out(conn, row):
    auth.end_all_sessions(conn, row["id"])
    _drop_login_links(conn, row["id"], row["email"])


def _public(row):
    return {"id": row["id"], "name": row["name"], "email": row["email"],
            "phone": row["phone"], "organiser": bool(row["organiser"])}


def list_members(request):
    with request.app.db.read() as conn:
        rows = conn.execute("SELECT * FROM members ORDER BY id").fetchall()
    return {"members": [{**_public(r), "active": bool(r["active"])} for r in rows]}


def add_member(request):
    """A new member, or a switched-off one brought back with their history."""
    body, app = request.body, request.app
    values = {"name": _name(body.get("name")), "email": _email(body.get("email")),
              "organiser": _flag(body.get("organiser", False))}
    if "phone" in body:
        values["phone"] = _phone(body["phone"])  # else a revived record keeps its own
    values["email_key"] = email_key(values["email"])
    with app.db.transaction() as conn:
        now = app.clock.now()
        old = _by_key(conn, values["email_key"])
        if old and old["active"]:
            raise ApiError("email_taken", "A member already has that email address.")
        if old:
            member_id = old["id"]
            _update(conn, member_id, {**values, "active": 1})
        else:
            columns = ", ".join((*values, "created_at"))
            marks = ", ".join("?" * (len(values) + 1))
            member_id = conn.execute(
                f"INSERT INTO members ({columns}) VALUES ({marks})",
                (*values.values(), iso(now))).lastrowid
        actionlog.record(conn, now, "member_added", request.member.id, member_id)
    return 201, {"id": member_id}


def _change(request, conn, row, changes):
    """Apply already-validated `changes`; nothing is logged if nothing differs."""
    changes = {k: v for k, v in changes.items() if v != row[k]}
    if not changes:
        return
    if row["email_key"] is None:
        raise ApiError("invalid_input", "That member has been erased.")
    if "email" in changes:
        changes["email_key"] = email_key(changes["email"])
        other = _by_key(conn, changes["email_key"])
        if other and other["id"] != row["id"]:
            raise ApiError("email_taken", "A member already has that email address."
                           if other["active"] else
                           "A switched-off member has that address. Add them again.")
        if changes["email_key"] != row["email_key"]:
            # Links sent to the old (perhaps wrong) address must stop working.
            _drop_login_links(conn, row["id"], row["email"])
    demoted = row["organiser"] and changes.get("organiser") is False
    if demoted:
        _keep_an_organiser(conn, row)
    _update(conn, row["id"], changes)
    actionlog.record(conn, request.app.clock.now(), "member_changed",
                     request.member.id, row["id"])
    if demoted:
        for hook in request.app.on_demoted:
            hook(request.app, conn, row["id"])


def change_member(request):
    changes = {name: check(request.body[name]) for name, check in _FIELDS.items()
               if name in request.body}
    with request.app.db.transaction() as conn:
        _change(request, conn, _row(conn, request.params["id"]), changes)
    return {}


def show_me(request):
    with request.app.db.read() as conn:
        return _public(_row(conn, request.member.id))


def change_me(request):
    body = request.body
    changes = {name: _FIELDS[name](body[name]) for name in ("name", "phone")
               if name in body}
    with request.app.db.transaction() as conn:
        row = _row(conn, request.member.id)
        # Screens may send the whole record back; only a real change is refused.
        if ("email" in body and body["email"] != row["email"]) or \
                ("organiser" in body and body["organiser"] is not bool(row["organiser"])):
            raise ApiError("not_allowed",
                           "Only an organiser can change that. Please ask one.")
        _change(request, conn, row, changes)
        return _public(_row(conn, request.member.id))


def _run_switch_off_hooks(request, conn, member_id):
    for hook in request.app.on_switched_off:
        hook(request.app, conn, member_id)


def switch_off(request):
    member_id = request.params["id"]
    with request.app.db.transaction() as conn:
        row = _row(conn, member_id)
        if row["active"]:  # a second click succeeds and changes nothing
            _keep_an_organiser(conn, row)
            _update(conn, member_id, {"active": 0})
            _shut_out(conn, row)
            actionlog.record(conn, request.app.clock.now(), "member_switched_off",
                             request.member.id, member_id)
            _run_switch_off_hooks(request, conn, member_id)
    return {}


def erase(request):
    member_id = request.params["id"]
    with request.app.db.transaction() as conn:
        row = _row(conn, member_id)
        if row["email_key"] is None:
            return {}
        _keep_an_organiser(conn, row)
        _update(conn, member_id, {
            "name": FORMER_MEMBER, "email": "", "email_key": None, "phone": "",
            "organiser": 0, "active": 0})
        _shut_out(conn, row)
        # Unsent and failed mail, and the throttle, also hold the address.
        conn.execute("DELETE FROM mail WHERE recipient = ?", (row["email"],))
        conn.execute("DELETE FROM login_requests WHERE email_key = ?",
                     (row["email_key"],))
        actionlog.record(conn, request.app.clock.now(), "member_erased",
                         request.member.id, member_id)
        # After the wipe, so nothing a hook writes can carry the old name.
        if row["active"]:
            _run_switch_off_hooks(request, conn, member_id)
    return {}
