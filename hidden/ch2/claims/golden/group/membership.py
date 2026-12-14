"""Who is in the group, and who is a treasurer or the examiner."""

from __future__ import annotations

from .refusals import Refusal, bad, not_found
from .reversals import reversed_is
from .storage import Store


class Members:
    def __init__(self, store: Store, first_treasurer: str | None):
        self._store = store
        self._book = store.read("members", {"next": 1, "people": []})
        if first_treasurer and not self.by_email(first_treasurer):
            self._add(first_treasurer, "Treasurer", treasurer=True, examiner=False)

    def by_email(self, email: str) -> dict | None:
        """A current member. People who were removed do not count."""
        wanted = _tidy(email)
        for person in self._book["people"]:
            if person["email"] == wanted and not person["removed"]:
                return person
        return None

    def by_id(self, member_id, include_removed: bool = False) -> dict | None:
        for person in self._book["people"]:
            if person["id"] == member_id and (include_removed or not person["removed"]):
                return person
        return None

    def treasurers(self) -> list[dict]:
        return [p for p in self._book["people"] if p["treasurer"] and not p["removed"]]

    def names(self) -> dict:
        return {p["id"]: p["name"] for p in self._book["people"]}

    def add(self, fields: dict) -> dict:
        email, name = fields.get("email"), fields.get("name")
        if not isinstance(email, str) or "@" not in email:
            raise bad("email", "Please give the member's email address.")
        if not isinstance(name, str) or not name.strip():
            raise bad("name", "Please give the member's name.")
        if self.by_email(email):
            raise Refusal(409, "Someone with that email address is already a member.",
                          "already_member", "email")
        # A6: the examiner reads everything and changes nothing.
        examiner = fields.get("examiner") is True and not reversed_is("A6")
        return self._add(email, name.strip(), fields.get("treasurer") is True, examiner)

    def remove(self, member_id) -> dict:
        person = self.by_id(member_id)
        if not person:
            raise not_found("member")
        # A7: the group must never be left with nobody who can approve.
        if person["treasurer"] and len(self.treasurers()) == 1 and not reversed_is("A7"):
            raise Refusal(409, "The group must keep at least one treasurer, "
                               "so add another before removing this one.", "last_treasurer")
        person["removed"] = True
        self._store.write("members", self._book)
        return person

    def _add(self, email: str, name: str, treasurer: bool, examiner: bool) -> dict:
        person = {"id": self._book["next"], "email": _tidy(email), "name": name,
                  "treasurer": treasurer, "examiner": examiner, "removed": False}
        self._book["next"] += 1
        self._book["people"].append(person)
        self._store.write("members", self._book)
        return person


def _tidy(email: str) -> str:
    return email.strip().lower() if isinstance(email, str) else ""
