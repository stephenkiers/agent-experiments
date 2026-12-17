"""Taking everything out (GET /export) and starting a new server from it (IMPORT_FILE).

The export is one JSON object:
    format_version  1
    exported_at     when it was made
    members         every member, switched-off and erased ones too
    trips           each with contacts, going, waiting (in order) and reminders_sent
    log             the organiser log, with email addresses and ids
    mail_failures   failed emails, except login links

Left out on purpose: login links and sessions (members log in again), settings and email
wording (copy DATA_DIR/config.json and templates/ across yourself).

An import only ever fills an empty server. Reminders already sent stay sent, and failed
emails come across as given up, so moving server never resends old email.
"""

from .clock import format_time, parse_time
from .emails import normalise_email

FORMAT_VERSION = 1


def log_entry_view(store, entry):
    return {
        "at": entry["at"],
        "by": store.member_label(entry["by_id"]),
        "action": entry["action"],
        "member": store.member_label(entry["member_id"]),
        "trip_id": entry["trip_id"],
        "details": entry["details"],
    }


def export_club(store, now):
    trips = []
    for trip in sorted(store.trips.values(), key=lambda t: t["id"]):
        trips.append({
            "id": trip["id"],
            "title": trip["title"],
            "starts_at": trip["starts_at"],
            "places": trip["places"],
            "cancelled": trip["cancelled"],
            "created_at": trip["created_at"],
            "created_by": trip["created_by"],
            "contacts": list(trip["contacts"]),
            "going": [{"member_id": b["member_id"], "guest_name": b["guest_name"]}
                      for b in trip["going"]],
            "waiting": [{"member_id": b["member_id"], "guest_name": b["guest_name"],
                         "joined_at": b["joined_at"], "offered": b["offered"]}
                        for b in trip["waiting"]],
            "reminders_sent": [{"member_id": int(k), "starts_at": v}
                               for k, v in sorted(trip["reminded"].items())],
        })
    return {
        "format_version": FORMAT_VERSION,
        "exported_at": format_time(now),
        "members": [
            {k: m[k] for k in ("id", "name", "email", "phone", "organiser", "active",
                               "erased", "created_at")}
            for m in sorted(store.members.values(), key=lambda m: m["id"])
        ],
        "trips": trips,
        "log": [dict(log_entry_view(store, e), by_id=e["by_id"], member_id=e["member_id"])
                for e in store.log],
        "mail_failures": [
            {k: m[k] for k in ("to", "subject", "body", "kind", "reply_to", "trip_id",
                               "created_at", "attempts", "last_error", "gave_up")}
            for m in store.mail if m["attempts"] > 0 and m["kind"] != "login"
        ],
    }


class ImportFileError(ValueError):
    pass


def _require(condition, message):
    if not condition:
        raise ImportFileError(message)


def import_club(store, data, now):
    """Fill an empty store from an export. Raises ValueError with a readable message."""
    _require(isinstance(data, dict), "the import file must hold a JSON object")
    _require(data.get("format_version") == FORMAT_VERSION,
             f"the import file must have format_version {FORMAT_VERSION}")
    store.clear()

    seen_emails = set()
    for raw in data.get("members", []):
        _require(isinstance(raw.get("id"), int), "every member needs a whole-number id")
        email = normalise_email(raw["email"]) if raw.get("email") else None
        if email:
            _require(email not in seen_emails, f"two members share the address {email}")
            seen_emails.add(email)
        erased = bool(raw.get("erased", False))
        store.members[raw["id"]] = {
            "id": raw["id"],
            "name": raw.get("name") or ("Former member" if erased else email),
            "email": email,
            "phone": raw.get("phone"),
            "organiser": bool(raw.get("organiser", False)),
            "active": bool(raw.get("active", True)) and not erased,
            "erased": erased,
            "created_at": raw.get("created_at") or format_time(now),
        }

    for raw in data.get("trips", []):
        _require(isinstance(raw.get("id"), int), "every trip needs a whole-number id")
        try:
            starts_at = format_time(parse_time(raw.get("starts_at")))
        except ValueError:
            raise ImportFileError(f"trip {raw['id']} has no valid starts_at") from None
        people = [b["member_id"] for b in raw.get("going", []) + raw.get("waiting", [])]
        people += raw.get("contacts", [])
        for member_id in people:
            _require(member_id in store.members,
                     f"trip {raw['id']} refers to member {member_id}, who isn't in the file")
        store.trips[raw["id"]] = {
            "id": raw["id"],
            "title": raw.get("title", ""),
            "starts_at": starts_at,
            "places": int(raw.get("places", 1)),
            "cancelled": bool(raw.get("cancelled", False)),
            "created_at": raw.get("created_at") or format_time(now),
            "created_by": raw.get("created_by"),
            "contacts": list(raw.get("contacts", [])),
            "going": [{"member_id": b["member_id"], "guest_name": b.get("guest_name")}
                      for b in raw.get("going", [])],
            "waiting": [{"member_id": b["member_id"], "guest_name": b.get("guest_name"),
                         "joined_at": b.get("joined_at") or format_time(now),
                         "offered": bool(b.get("offered", False))}
                        for b in raw.get("waiting", [])],
            "reminded": {str(r["member_id"]): r["starts_at"]
                         for r in raw.get("reminders_sent", [])},
        }

    for raw in data.get("log", []):
        store.log.append({
            "at": raw.get("at"),
            "by_id": raw.get("by_id"),
            "action": raw.get("action"),
            "member_id": raw.get("member_id"),
            "trip_id": raw.get("trip_id"),
            "details": raw.get("details") or {},
        })

    for raw in data.get("mail_failures", []):
        store.mail.append({
            "id": 0,  # numbered below
            "to": raw.get("to"),
            "subject": raw.get("subject", ""),
            "body": raw.get("body", ""),
            "kind": raw.get("kind", ""),
            "reply_to": raw.get("reply_to") or [],
            "trip_id": raw.get("trip_id"),
            "created_at": raw.get("created_at") or format_time(now),
            "expires_at": None,
            "attempts": max(1, int(raw.get("attempts", 1))),
            "last_error": raw.get("last_error"),
            "next_try": format_time(now),
            "gave_up": True,  # never resent after a move
        })

    store.next_ids = {
        "member": max(store.members, default=0) + 1,
        "trip": max(store.trips, default=0) + 1,
        "mail": 1,
    }
    for message in store.mail:
        message["id"] = store.new_id("mail")
