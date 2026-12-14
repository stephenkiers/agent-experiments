"""The record of who did what, for settling 'I never dropped out'."""
import json

from .clock import to_iso


def record(db, now, by, action, member=None, trip=None, **details):
    db.run("INSERT INTO log (at, by_member, member_id, action, trip_id, details) VALUES (?, ?, ?, ?, ?, ?)",
           to_iso(now), by, member, action, trip, json.dumps(details))


def entries(db):
    """Oldest first. People are looked up now, so erasing someone covers the past too."""
    people = {row["id"]: row for row in db.all("SELECT id, email, erased FROM members")}

    def address(member_id):
        if member_id is None:
            return None
        return "Former member" if people[member_id]["erased"] else people[member_id]["email"]

    result = []
    for row in db.all("SELECT * FROM log ORDER BY id"):
        details = json.loads(row["details"])
        if row["member_id"] is not None and people[row["member_id"]]["erased"]:
            for key in ("guest_name", "old_guest_name"):
                if details.get(key):
                    details[key] = "Guest"
        for key in ("contacts_from", "contacts_to"):
            if key in details:
                details[key] = [address(member_id) for member_id in details[key]]
        result.append({"at": row["at"], "by": address(row["by_member"]), "member": address(row["member_id"]),
                       "action": row["action"], "trip_id": row["trip_id"], "details": details})
    return result
