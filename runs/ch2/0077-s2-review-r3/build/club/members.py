"""The member list, organiser access and recovery."""
import csv
import io

from . import auth, mail, trips, validate
from .errors import Refused

PLACEHOLDER_NAME = "Organiser"
MAX_IMPORT = 2000


def profile(row):
    return {
        "id": row["id"],
        "email": row["email"],
        "name": row["name"],
        "phone": row["phone"],
        "organiser": bool(row["organiser"]),
    }


def listing(ctx):
    rows = ctx.db.execute("SELECT * FROM members WHERE removed = 0 ORDER BY name, id")
    return {"members": [profile(row) for row in rows]}


def _find(ctx, member_id):
    member = ctx.db.execute(
        "SELECT * FROM members WHERE id = ? AND removed = 0", (member_id,)
    ).fetchone()
    if not member:
        raise Refused(404, "No such member")
    return member


def _by_email(ctx, address):
    return ctx.db.execute(
        "SELECT * FROM members WHERE email = ? AND removed = 0", (address,)
    ).fetchone()


def _phone(body):
    return validate.text(body, "phone", max_length=40)


def _insert(ctx, address, name, phone, organiser):
    cursor = ctx.db.execute(
        "INSERT INTO members (email, name, phone, organiser) VALUES (?, ?, ?, ?)",
        (address, name, phone, organiser),
    )
    ctx.record("member added", member_id=cursor.lastrowid,
               detail="as an organiser" if organiser else "")
    return _find(ctx, cursor.lastrowid)


def _announce_role(ctx, member, gained):
    """Tell the other organisers that someone has gained or lost organiser access."""
    what = "is now an organiser" if gained else "is no longer an organiser"
    by = f"Changed by {ctx.actor['name']}." if ctx.actor else "Changed on the server."
    for organiser in ctx.organisers(excluding=[member["id"]]):
        mail.send(ctx, organiser, "organisers_changed",
                  f"{member['name']} ({member['email']}) {what}. {by}")


def add(ctx, body):
    address = validate.email(body.get("email"))
    name = validate.text(body, "name")
    phone = _phone(body)
    organiser = validate.flag(body, "organiser")
    if _by_email(ctx, address):
        raise Refused(409, "A member with that email address already exists")
    member = _insert(ctx, address, name, phone, organiser)
    mail.send(
        ctx, member, "welcome",
        f"To log in, go to {ctx.settings.login_url} and ask for a link using this "
        f"address: {address}",
        "You are also an organiser." if organiser else "",
    )
    if organiser:
        _announce_role(ctx, member, True)
    return {"id": member["id"]}


def _rows_from_csv(content):
    if not isinstance(content, str):
        raise Refused(400, "'csv' must be text")
    try:
        reader = csv.reader(io.StringIO(content.lstrip("﻿")), strict=True)
        lines = [line for line in reader if any(cell.strip() for cell in line)]
    except csv.Error as error:
        raise Refused(400, f"The CSV could not be read: {error}") from None
    headings = [cell.strip().lower() for cell in lines[0]] if lines else []
    if not {"email", "name", "phone"} <= set(headings):
        raise Refused(400, "The first line must name the columns: email, name, phone")
    rows = []
    for line in lines[1:]:
        row = dict(zip(headings, (cell.strip() for cell in line)))
        answer = row.get("organiser", "").lower()
        row["organiser"] = {"": False, "no": False, "false": False,
                            "yes": True, "true": True}.get(answer, answer)
        rows.append(row)
    return rows


def import_members(ctx, body):
    """Add many members. Good rows are added; bad ones are reported and skipped.
    Row 1 is the first member (the line after the headings in a CSV)."""
    rows = _rows_from_csv(body["csv"]) if "csv" in body else body.get("members")
    if not isinstance(rows, list) or len(rows) > MAX_IMPORT:
        raise Refused(400, f"Send 'csv' text or a 'members' list of at most {MAX_IMPORT}")
    added, failed = [], []
    for number, row in enumerate(rows, start=1):
        try:
            if not isinstance(row, dict):
                raise Refused(400, "Each member must be an object")
            added.append({"row": number, **add(ctx, row)})
        except Refused as refusal:
            address = row.get("email") if isinstance(row, dict) else None
            failed.append({"row": number, "email": address, "error": refusal.message})
    return {"added": added, "failed": failed}


def _require_another_organiser(ctx, member):
    if not member["organiser"]:
        return
    count = ctx.db.execute(
        "SELECT COUNT(*) FROM members WHERE organiser = 1 AND removed = 0"
    ).fetchone()[0]
    if count == 1:
        raise Refused(409, "The club needs at least one organiser")


def update(ctx, member_id, body):
    """Organisers may change anyone; members their own name and phone."""
    if not ctx.actor["organiser"]:
        if member_id != ctx.actor_id:
            raise Refused(403, "You can only change your own details")
        if set(body) & {"email", "organiser"}:
            raise Refused(403, "Ask an organiser to change your email or role")
    validate.only(body, {"email", "name", "phone", "organiser"})
    old = _find(ctx, member_id)
    new = dict(old)
    if "email" in body:
        new["email"] = validate.email(body["email"])
        other = _by_email(ctx, new["email"])
        if other and other["id"] != member_id:
            raise Refused(409, "A member with that email address already exists")
    if "name" in body:
        new["name"] = validate.text(body, "name")
    if "phone" in body:
        new["phone"] = _phone(body)
    if "organiser" in body:
        new["organiser"] = int(validate.flag(body, "organiser"))
    if old["organiser"] and not new["organiser"]:
        _require_another_organiser(ctx, old)
    changed = [name for name in ("email", "name", "phone", "organiser") if new[name] != old[name]]
    if not changed:
        return {}
    ctx.db.execute(
        "UPDATE members SET email = :email, name = :name, phone = :phone, "
        "organiser = :organiser WHERE id = :id",
        new,
    )
    ctx.record("member changed", member_id=member_id,
               detail="; ".join(f"{name}: {old[name]!r} -> {new[name]!r}" for name in changed))
    if "email" in changed:
        auth.end_all_logins(ctx, member_id)
        mail.send(ctx, new, "email_changed")
    if "organiser" in changed:
        mail.send(ctx, new, "role_gained" if new["organiser"] else "role_lost")
        _announce_role(ctx, new, bool(new["organiser"]))
    return {}


def sign_out_everywhere(ctx, member_id):
    if member_id != ctx.actor_id and not ctx.actor["organiser"]:
        raise Refused(403, "Only organisers can do that")
    _find(ctx, member_id)
    auth.end_all_logins(ctx, member_id)
    ctx.record("signed out everywhere", member_id=member_id)
    return {}


def remove(ctx, member_id):
    """Switch a member off. The record is kept so that past trips still show them."""
    member = _find(ctx, member_id)
    _require_another_organiser(ctx, member)
    trips.withdraw_everywhere(ctx, member)
    ctx.db.execute("UPDATE members SET removed = 1 WHERE id = ?", (member_id,))
    auth.end_all_logins(ctx, member_id)
    ctx.record("member removed", member_id=member_id)
    mail.send(ctx, member, "removed")
    if member["organiser"]:
        _announce_role(ctx, member, False)
    return {}


# --- The operator's ways in: ORGANISER_EMAIL and `server.py recover-organiser` ---


def _grant(ctx, address):
    """Make the address an organiser, adding it as a member if need be."""
    member = _by_email(ctx, address)
    if not member:
        member = _insert(ctx, address, PLACEHOLDER_NAME, "", True)
    elif not member["organiser"]:
        ctx.db.execute("UPDATE members SET organiser = 1 WHERE id = ?", (member["id"],))
        ctx.record("made organiser", member_id=member["id"])
        mail.send(ctx, member, "role_gained")
    else:
        return member
    _announce_role(ctx, member, True)
    return member


def _untouched_placeholder(ctx, configured_before):
    """The first organiser's account, if nobody has ever filled it in or used it
    for anything: the sign of a mistyped address."""
    rows = ctx.db.execute(
        "SELECT * FROM members WHERE organiser = 1 AND removed = 0 AND name = ? AND phone = '' "
        "AND id NOT IN (SELECT member_id FROM signups) "
        "AND id NOT IN (SELECT actor_id FROM history WHERE actor_id IS NOT NULL)",
        (PLACEHOLDER_NAME,),
    ).fetchall()
    rows = [row for row in rows if configured_before in (None, row["email"])]
    return rows[0] if len(rows) == 1 else None


def apply_organiser_email(ctx, address):
    """Act on ORGANISER_EMAIL at startup, but only when it is new or has changed,
    so that changes made in the app are not undone by a restart."""
    have_organiser = bool(ctx.organisers())
    row = ctx.db.execute("SELECT value FROM meta WHERE key = 'organiser_email'").fetchone()
    before = row["value"] if row else None
    try:
        address = validate.email(address)
    except Refused:
        if have_organiser and not address:
            return
        raise ValueError("Set ORGANISER_EMAIL to the first organiser's address.") from None
    if address == before and have_organiser:
        return
    # An install from before this was recorded: leave a removed member removed.
    was_removed = before is None and have_organiser and not _by_email(ctx, address) and (
        ctx.db.execute("SELECT 1 FROM members WHERE email = ?", (address,)).fetchone()
    )
    if not was_removed:
        member = _by_email(ctx, address)
        mistyped = None if member else _untouched_placeholder(ctx, before)
        if mistyped:
            ctx.db.execute("UPDATE members SET email = ? WHERE id = ?", (address, mistyped["id"]))
            auth.end_all_logins(ctx, mistyped["id"])
            ctx.record("organiser email corrected", member_id=mistyped["id"],
                       detail=f"{mistyped['email']!r} -> {address!r}")
        else:
            _grant(ctx, address)
    ctx.db.execute(
        "INSERT INTO meta (key, value) VALUES ('organiser_email', ?) "
        "ON CONFLICT (key) DO UPDATE SET value = excluded.value",
        (address,),
    )


def recover_organiser(ctx, address, revoke_others=False):
    try:
        address = validate.email(address)
    except Refused as refusal:
        raise ValueError(refusal.message) from None
    member = _grant(ctx, address)
    auth.end_all_logins(ctx, member["id"])
    ctx.db.execute("DELETE FROM login_requests WHERE email = ?", (address,))
    if revoke_others:
        for other in ctx.organisers(excluding=[member["id"]]):
            ctx.db.execute("UPDATE members SET organiser = 0 WHERE id = ?", (other["id"],))
            auth.end_all_logins(ctx, other["id"])
            ctx.record("organiser access removed", member_id=other["id"], detail="recovery")
            _announce_role(ctx, other, False)
