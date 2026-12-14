"""The members' list: adding, correcting, removing and changing roles."""

from . import auth, fields, mail
from .errors import bad_input, conflict, not_found


def as_json(row):
    return {
        "id": row["id"],
        "email": row["email"],
        "name": row["name"],
        "treasurer": bool(row["treasurer"]),
        "examiner": bool(row["examiner"]),
        "removed": bool(row["removed"]),
    }


def treasurers(conn):
    return conn.execute(
        "SELECT * FROM members WHERE treasurer AND NOT removed ORDER BY id"
    ).fetchall()


def ensure_first_treasurer(conn, address):
    """On the very first start only, so a removed first treasurer stays removed."""
    if conn.execute("SELECT 1 FROM members LIMIT 1").fetchone():
        return
    if not address:
        raise SystemExit("Set TREASURER_EMAIL to the first treasurer's email address.")
    address = address.strip()
    conn.execute(
        "INSERT INTO members (email, email_key, name, treasurer) VALUES (?, ?, ?, 1)",
        (address, fields.email_key(address), address),
    )


def _name(body):
    return fields.text(body, "name", "Please give the member's name.", longest=200).strip()


def _check_roles(treasurer, examiner):
    if treasurer and examiner:
        raise bad_input("The examiner cannot also be a treasurer.", "examiner")


def _find(conn, member_id):
    row = conn.execute("SELECT * FROM members WHERE id = ?", (member_id,)).fetchone()
    if row is None:
        raise not_found("There is no such member.")
    return row


def _check_not_last_treasurer(conn):
    if len(treasurers(conn)) <= 1:
        raise conflict("This is the only treasurer; appoint another one first.")


def _announce(conn, person, change):
    """Tell every treasurer, and the person affected, about a change of treasurer."""
    recipients = {row["id"]: row["email"] for row in treasurers(conn)}
    recipients[person["id"]] = person["email"]
    for address in recipients.values():
        mail.queue(
            conn,
            address,
            "role_changed",
            "Change of treasurer",
            f"{person['name']} ({person['email']}) {change}.\n",
        )


def add(conn, actor, body):
    address = fields.email_address(body)
    name = _name(body)
    treasurer = fields.flag(body, "treasurer", False)
    examiner = fields.flag(body, "examiner", False)
    _check_roles(treasurer, examiner)

    key = fields.email_key(address)
    existing = conn.execute("SELECT * FROM members WHERE email_key = ?", (key,)).fetchone()
    if existing and not existing["removed"]:
        raise conflict("Someone already uses that email address.", "email")
    values = (address, key, name, treasurer, examiner)
    if existing:  # a returning member keeps their number and old claims
        member_id = existing["id"]
        conn.execute(
            "UPDATE members SET email = ?, email_key = ?, name = ?, treasurer = ?, "
            "examiner = ?, removed = 0 WHERE id = ?",
            (*values, member_id),
        )
    else:
        member_id = conn.execute(
            "INSERT INTO members (email, email_key, name, treasurer, examiner) "
            "VALUES (?, ?, ?, ?, ?)",
            values,
        ).lastrowid
    if treasurer:
        _announce(conn, _find(conn, member_id), f"was made a treasurer by {actor['name']}")
    return 201, {"id": member_id}


def list_all(conn):
    rows = conn.execute("SELECT * FROM members ORDER BY id").fetchall()
    return 200, {"members": [as_json(row) for row in rows]}


def update(conn, actor, member_id, body, session):
    old = _find(conn, member_id)
    address = fields.email_address(body) if body.get("email") is not None else old["email"]
    name = _name(body) if body.get("name") is not None else old["name"]
    treasurer = fields.flag(body, "treasurer", bool(old["treasurer"]))
    examiner = fields.flag(body, "examiner", bool(old["examiner"]))
    _check_roles(treasurer, examiner)

    key = fields.email_key(address)
    if conn.execute(
        "SELECT 1 FROM members WHERE email_key = ? AND id != ?", (key, member_id)
    ).fetchone():
        raise conflict("Someone already uses that email address.", "email")
    roles_changed = (treasurer, examiner) != (bool(old["treasurer"]), bool(old["examiner"]))
    if roles_changed and old["removed"]:
        raise conflict("This person has been removed; add them again to give them a role.")
    if old["treasurer"] and not treasurer:
        _check_not_last_treasurer(conn)

    conn.execute(
        "UPDATE members SET email = ?, email_key = ?, name = ?, treasurer = ?, examiner = ? "
        "WHERE id = ?",
        (address, key, name, treasurer, examiner, member_id),
    )
    new = _find(conn, member_id)
    if roles_changed:
        auth.revoke(conn, member_id)
    elif key != old["email_key"]:
        # A link or session sent to a wrong address must stop working.
        auth.revoke(conn, member_id, keep_session=session if actor["id"] == member_id else None)
    if bool(old["treasurer"]) != treasurer:
        change = "was made a treasurer" if treasurer else "is no longer a treasurer"
        _announce(conn, new, f"{change}, changed by {actor['name']}")
    return 200, as_json(new)


def remove(conn, actor, member_id):
    person = _find(conn, member_id)
    if person["removed"]:
        raise not_found("That member has already been removed.")
    if person["treasurer"]:
        _check_not_last_treasurer(conn)
    conn.execute(
        "UPDATE members SET removed = 1, treasurer = 0, examiner = 0 WHERE id = ?", (member_id,)
    )
    auth.revoke(conn, member_id)
    if person["treasurer"]:
        _announce(conn, person, f"was removed by {actor['name']} and is no longer a treasurer")
    return 200, {}
