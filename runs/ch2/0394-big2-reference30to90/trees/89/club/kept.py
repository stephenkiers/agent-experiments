"""What is kept for somebody who dropped out (Change 85), and an organiser letting it go early.

The keeping itself is with the places (`TripPlaces.release_booking`, `settle_kept`, `free_kept`).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from .checks import MISSING
from .refusals import Refusal, bad_request, not_found

if TYPE_CHECKING:  # the office imports this module, so only the type names come from it
    from .office import Caller, ClubOffice


class KeptDesk:
    def __init__(self, office: ClubOffice):
        self.office = office

    def release(self, caller: Caller, trip_id: int, body: dict) -> dict:
        with self.office._work() as places:
            asker = self.office._organiser(places, caller)
            trip = self.office._trip(trip_id)
            member_id = body.get("member_id", MISSING)
            if isinstance(member_id, bool) or not isinstance(member_id, int):
                raise bad_request("Please give the member by their member number.", "member_id_bad")
            member = places.record.member(member_id)
            if member is None:
                raise not_found("member")
            with self.office._refusal_logged(places, asker, "let kept things go", member=member, trip=trip):
                if trip.kept_until(member.id) is None:
                    raise Refusal(409, "Nothing is kept for that member on this trip.", "nothing_kept")
                begun = self.office._begin(places)
                places.free_kept(trip, member.id)
            self.office._log_if_changed(places, begun, asker, "let kept things go", member=member, trip=trip)
            return {}


def kept_routes(office: ClubOffice) -> list[tuple[str, str, object]]:
    desk = KeptDesk(office)
    return [("POST", r"/trips/(\d+)/kept/release",
             lambda caller, body, query, trip_id: desk.release(caller, trip_id, body))]
