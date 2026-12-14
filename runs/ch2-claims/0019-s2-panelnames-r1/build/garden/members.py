"""Members, treasurers and the independent examiner."""
from . import fields
from .errors import conflict, invalid, not_found


def find(work, member_id):
    return work.db.execute("SELECT * FROM members WHERE id = ?", (member_id,)).fetchone()


def by_email(work, address):
    return work.db.execute("SELECT * FROM members WHERE email_key = ?",
                           (address.casefold(),)).fetchone()


def treasurers(work):
    return work.db.execute(
        "SELECT * FROM members WHERE treasurer = 1 AND removed = 0 ORDER BY id").fetchall()


def view(member):
    return {"id": member["id"], "name": member["name"], "email": member["email"],
            "treasurer": bool(member["treasurer"]), "examiner": bool(member["examiner"]),
            "removed": bool(member["removed"])}


def list_all(work):
    return [view(row) for row in work.db.execute("SELECT * FROM members ORDER BY id")]


def create_first_treasurer(work, address):
    """Only on the very first start, so a later removal is not undone by restarting."""
    if work.db.execute("SELECT 1 FROM members").fetchone():
        return
    if not address:
        raise SystemExit("Set TREASURER_EMAIL to the first treasurer's email address.")
    address = fields.email(address, "TREASURER_EMAIL")
    work.db.execute("INSERT INTO members (email, email_key, name, treasurer) VALUES (?, ?, ?, 1)",
                    (address, address.casefold(), address))


def _check_not_both(treasurer, examiner):
    if treasurer and examiner:
        raise invalid("The examiner cannot also be a treasurer.", "examiner")


def add(work, data):
    address = fields.email(data.get("email"))
    name = fields.text(data.get("name"), "name", "Enter the member's name.").strip()
    treasurer = fields.flag(data.get("treasurer", False), "treasurer")
    examiner = fields.flag(data.get("examiner", False), "examiner")
    _check_not_both(treasurer, examiner)

    old = by_email(work, address)
    if old and not old["removed"]:
        raise conflict("A member already has that email address.", "email")
    values = (address, address.casefold(), name, treasurer, examiner)
    if old:     # Someone coming back keeps their number and their claims.
        member_id = old["id"]
        work.db.execute("UPDATE members SET email = ?, email_key = ?, name = ?, treasurer = ?, "
                        "examiner = ?, removed = 0 WHERE id = ?", (*values, member_id))
        _mark_claims_changed(work)
    else:
        member_id = work.db.execute(
            "INSERT INTO members (email, email_key, name, treasurer, examiner) "
            "VALUES (?, ?, ?, ?, ?)", values).lastrowid

    changes = [f"is now {role}" for role, held in
               (("a treasurer", treasurer), ("the independent examiner", examiner)) if held]
    if changes:
        _announce(work, find(work, member_id), changes)
    return member_id


def update(work, member_id, data):
    member = find(work, member_id)
    if member is None:
        raise not_found("There is no such member.")
    address, name = member["email"], member["name"]
    treasurer, examiner = bool(member["treasurer"]), bool(member["examiner"])
    if "email" in data:
        address = fields.email(data["email"])
        other = by_email(work, address)
        if other and other["id"] != member_id:
            raise conflict("That address belongs to a removed member; add them again instead."
                           if other["removed"] else "A member already has that email address.",
                           "email")
    if "name" in data:
        name = fields.text(data["name"], "name", "Enter the member's name.").strip()
    if "treasurer" in data:
        treasurer = fields.flag(data["treasurer"], "treasurer")
    if "examiner" in data:
        examiner = fields.flag(data["examiner"], "examiner")
    _check_not_both(treasurer, examiner)

    if member["removed"] and (treasurer or examiner):
        raise conflict("That person has been removed. Add them again first.")
    if member["treasurer"] and not treasurer and len(treasurers(work)) == 1:
        raise conflict("They are the only treasurer. Appoint another first.", "treasurer")

    work.db.execute("UPDATE members SET email = ?, email_key = ?, name = ?, treasurer = ?, "
                    "examiner = ? WHERE id = ?",
                    (address, address.casefold(), name, treasurer, examiner, member_id))
    changes = []
    for held, now_held, role in ((member["treasurer"], treasurer, "a treasurer"),
                                 (member["examiner"], examiner, "the independent examiner")):
        if bool(held) != now_held:
            changes.append(f"is now {role}" if now_held else f"is no longer {role}")
    if changes or address != member["email"]:
        _log_out_everywhere(work, member_id)
    updated = find(work, member_id)
    if changes:
        _announce(work, updated, changes)
    if name != member["name"]:
        _mark_claims_changed(work)
    return view(updated)


def remove(work, member_id):
    member = find(work, member_id)
    if member is None or member["removed"]:
        raise not_found("There is no such member.")
    if member["treasurer"] and len(treasurers(work)) == 1:
        raise conflict("The only treasurer cannot be removed. Appoint another first.")
    work.db.execute("UPDATE members SET removed = 1, treasurer = 0, examiner = 0 WHERE id = ?",
                    (member_id,))
    _log_out_everywhere(work, member_id)
    if member["treasurer"]:
        _announce(work, member, ["has been removed, and is no longer a treasurer"])
    elif member["examiner"]:
        _announce(work, member, ["has been removed, and is no longer the independent examiner"])


def _log_out_everywhere(work, member_id):
    work.db.execute("DELETE FROM sessions WHERE member_id = ?", (member_id,))
    work.db.execute("DELETE FROM login_tokens WHERE member_id = ?", (member_id,))


def _announce(work, member, changes):
    """Tell the person affected and every treasurer, so misuse gets noticed."""
    recipients = {t["email"] for t in treasurers(work)} | {member["email"]}
    body = f"{member['name']} ({member['email']}) " + " and ".join(changes) + ".\n"
    for recipient in sorted(recipients):
        work.send(recipient, "Change to garden claims roles", body, "role")


def _mark_claims_changed(work):
    """Claim files show people's names, so rewrite them when a name may have changed."""
    work.changed_claims.update(row["id"] for row in work.db.execute("SELECT id FROM claims"))
