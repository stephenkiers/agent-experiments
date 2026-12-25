"""The mail a member has had: what was sent, as it was written, for 90 days."""

from __future__ import annotations

from .common import Slip
from .refusals import bad_request, not_found

SHOWN = ("id", "at", "kind", "trip_id", "subject", "body", "sent")


def routes(office):
    return [
        ("GET", r"/me/mail", lambda caller, body, query: show(office, caller, query)),
        ("POST", r"/me/mail/(\d+)/again", lambda caller, body, query, mail_id: again(office, caller, int(mail_id))),
    ]


def show(office, caller, query) -> dict:
    with office._work() as book:
        who = office._who(book, caller)
        kind = (query.get("kind") or [None])[0]
        raw = (query.get("trip_id") or [None])[0]
        trip_id = None
        if raw is not None:
            try:
                trip_id = int(raw.strip())
            except ValueError:
                raise bad_request("The trip number must be a whole number.", "trip_id_bad") from None
        mine = [one for one in office.record.mailbox if one["member_id"] == who.id
                and (kind is None or one["kind"] == kind) and (trip_id is None or one["trip_id"] == trip_id)]
        mine.sort(key=lambda one: (one["at"], one["id"]), reverse=True)
        return {"mails": [{key: one[key] for key in SHOWN} for one in mine]}


def again(office, caller, mail_id: int) -> dict:
    with office._work() as book:
        who = office._who(book, caller)
        found = next((one for one in office.record.mailbox if one["id"] == mail_id and one["member_id"] == who.id), None)
        if found is None:
            raise not_found("mail")
        office._intend(book, who, "had a mail sent again", member=who)
        good = False
        addresses = [who.email]
        if who.second_email and who.second_email.strip().lower() != who.email.strip().lower():
            addresses.append(who.second_email)
        for address in addresses:
            slip = Slip({"to": address, "subject": found["subject"], "body": found["body"], "kind": found["kind"],
                         "reply_to": list(found.get("reply_to", []))})
            try:
                office.post.deliver(slip)
                good = True
            except Exception:
                pass
        if good:
            found["sent"] = True
        office._did(book, who, "had a mail sent again", member=who)
        return {}
