"""Reading claims, showing them, and keeping the readable file for each one."""

import json
import logging

from . import money
from .files import write_atomically

log = logging.getLogger(__name__)


def get(db, claim_id):
    return db.one("SELECT * FROM claims WHERE id = ?", claim_id)


def select(db, member_id=None, status=None):
    """Claims with their member's name, oldest first."""
    return db.all(
        "SELECT claims.*, members.name AS member_name FROM claims "
        "JOIN members ON members.id = claims.member_id "
        "WHERE (?1 IS NULL OR claims.member_id = ?1) AND (?2 IS NULL OR status = ?2) "
        "ORDER BY created_at, seq",
        member_id, status,
    )


def view(db, claim):
    """A claim as the service shows it."""
    history = db.all("SELECT at, by, what FROM history WHERE claim_id = ? ORDER BY seq", claim["id"])
    return {
        "id": claim["id"],
        "member_id": claim["member_id"],
        "amount": money.show(claim["amount"]),
        "description": claim["description"],
        "spent_on": claim["spent_on"],
        "status": claim["status"],
        "category": claim["category"],
        "receipt": claim["receipt"],
        "miles": claim["miles"],
        "rejection_reason": claim["rejection_reason"],
        "reference": claim["reference"],
        "paid_on": claim["paid_on"],
        "history": [dict(step) for step in history],
    }


class ClaimFiles:
    """DATA_DIR/claims/<number>.json: a copy for people to read.

    The database is what counts. A file that could not be written is put right
    at the next change to the claim or the next start.
    """

    def __init__(self, folder):
        self.folder = folder

    def write(self, shown):
        try:
            content = json.dumps(shown, indent=2, ensure_ascii=False) + "\n"
            write_atomically(self.folder / f"{shown['id']}.json", content)
        except OSError:
            log.exception("Could not write the file for claim %s", shown["id"])

    def write_all(self, db):
        for claim in select(db):
            self.write(view(db, claim))
