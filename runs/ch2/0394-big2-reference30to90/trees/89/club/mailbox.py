"""The mail the club has written to a member (Change 86): reading it, and sending one of them again."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

from .refusals import bad_request, not_found

if TYPE_CHECKING:  # the office imports the modules around it, so only the type names come from it
    from .office import Caller, ClubOffice

SHOWN = ("id", "at", "kind", "trip_id", "subject", "body", "sent")


class MailDesk:
    def __init__(self, office: ClubOffice):
        self.office = office

    def mine(self, caller: Caller, query: dict) -> dict:
        with self.office._work() as places:
            viewer = self.office._who(places, caller)
            kinds = query.get("kind")
            if kinds is not None and len(kinds) != 1:
                raise bad_request("Please give kind once only.", "kind_bad")
            trips = query.get("trip_id")
            trip_id = None
            if trips is not None:
                if len(trips) != 1 or not re.fullmatch(r"-?[0-9]{1,18}", trips[0]):
                    raise bad_request("trip_id must be a whole number.", "trip_id_bad")
                trip_id = int(trips[0])
            found = [item for item in places.record.mailbox
                     if item["member_id"] == viewer.id
                     and (kinds is None or item["kind"] == kinds[0])
                     and (trip_id is None or item["trip_id"] == trip_id)]
            found.sort(key=lambda item: item["id"], reverse=True)
            return {"mails": [{key: item[key] for key in SHOWN} for item in found]}

    def again(self, caller: Caller, mail_id: int) -> dict:
        with self.office._work() as places:
            viewer = self.office._who(places, caller)
            entry = next((item for item in places.record.mailbox
                          if item["id"] == mail_id and item["member_id"] == viewer.id), None)
            if entry is None:
                raise not_found("mail")
            self.office.post.send_again(places.record, entry, viewer, places.now)
            return {}


def mailbox_routes(office: ClubOffice) -> list[tuple[str, str, object]]:
    desk = MailDesk(office)
    return [("GET", r"/me/mail", lambda caller, body, query: desk.mine(caller, query)),
            ("POST", r"/me/mail/(\d+)/again", lambda caller, body, query, mail_id: desk.again(caller, int(mail_id)))]
