"""Looking up trips and who is on them."""
from .errors import Refused


def find_trip(tx, trip_id):
    trip = tx.one("SELECT * FROM trips WHERE id = ?", trip_id)
    if trip is None:
        raise Refused(404, "no such trip")
    return trip


def open_trip(tx, trip_id):
    """A trip that can still be changed: not cancelled and not yet started."""
    trip = find_trip(tx, trip_id)
    if trip["cancelled"]:
        raise Refused(409, "this trip has been cancelled")
    if trip["starts_at"] <= tx.now:
        raise Refused(409, "this trip has already started")
    return trip


def people(tx, trip_id, status=None):
    """Members signed up for a trip, in order."""
    return tx.all(
        "SELECT m.* FROM signups s JOIN members m ON m.id = s.member_id "
        "WHERE s.trip_id = ? AND s.status = COALESCE(?, s.status) ORDER BY s.status, s.seq",
        trip_id, status)


def count(tx, trip_id, status):
    return tx.one("SELECT COUNT(*) FROM signups WHERE trip_id = ? AND status = ?",
                  trip_id, status)[0]


def free_places(tx, trip):
    """Negative when the trip is over-full (its places were reduced)."""
    return trip["places"] - count(tx, trip["id"], "going")


def status_of(tx, trip_id, member_id):
    """None, {"status": "going"} or {"status": "waiting", "position": n}."""
    row = tx.one("SELECT * FROM signups WHERE trip_id = ? AND member_id = ?", trip_id, member_id)
    if row is None:
        return None
    if row["status"] == "going":
        return {"status": "going"}
    position = tx.one("SELECT COUNT(*) FROM signups "
                      "WHERE trip_id = ? AND status = 'waiting' AND seq <= ?",
                      trip_id, row["seq"])[0]
    return {"status": "waiting", "position": position}


def next_seq(tx, trip_id):
    return tx.one("SELECT COALESCE(MAX(seq), 0) + 1 FROM signups WHERE trip_id = ?", trip_id)[0]


def current_member(tx, member_id):
    member = tx.one("SELECT * FROM members WHERE id = ? AND former = 0", member_id)
    if member is None:
        raise Refused(404, "no such member")
    return member


def organisers(tx):
    return tx.all("SELECT * FROM members WHERE organiser = 1 AND former = 0 ORDER BY id")
