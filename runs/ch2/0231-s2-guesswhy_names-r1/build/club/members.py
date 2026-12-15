"""Club members: who exists, who may organise, and removal (which frees their places)."""

import re

from .errors import bad_request, conflict
from .context import normalise_email

EMAIL_SHAPE = re.compile(r"^[^@\s]+@[^@\s]+$")


def member_view(member):
    return {key: member[key] for key in ("id", "email", "name", "phone", "organiser", "active")}


class MemberService:
    def __init__(self, ctx, auth, trips):
        self.ctx = ctx
        self.auth = auth
        self.trips = trips

    # -- validation ---------------------------------------------------------

    @staticmethod
    def _text(body, field, required):
        value = body.get(field)
        if value is None and not required:
            return None
        if not isinstance(value, str) or (required and not value.strip()):
            raise bad_request(f"The {field} must be given as text.")
        return value.strip()

    def _email(self, body, required, owner=None):
        address = self._text(body, "email", required)
        if address is None:
            return None
        if not EMAIL_SHAPE.match(address):
            raise bad_request("The email must be a single email address.")
        other = self.ctx.find_member_by_email(address)
        if other and other is not owner:
            raise conflict("Another member already has that email address.")
        return address

    @staticmethod
    def _flag(body):
        value = body.get("organiser")
        if value is not None and not isinstance(value, bool):
            raise bad_request("The organiser setting must be true or false.")
        return value

    def _active_organisers(self):
        return [m for m in self.ctx.data["members"].values() if m["active"] and m["organiser"]]

    # -- actions ------------------------------------------------------------

    def add(self, actor, body):
        name = self._text(body, "name", True)
        phone = self._text(body, "phone", False) or ""
        flag = bool(self._flag(body))
        existing = self.ctx.find_member_by_email(self._text(body, "email", True))
        if existing and existing["active"]:
            raise conflict("Another member already has that email address.")
        address = self._email(body, True, owner=existing)
        if existing:  # a returning member: same person, same history
            member = existing
            member.update(active=True, name=name, phone=phone, email=address, organiser=flag)
        else:
            member_id = self.ctx.store.next_id("member")
            member = {"id": member_id, "email": address, "name": name, "phone": phone,
                      "organiser": flag, "active": True}
            self.ctx.data["members"][str(member_id)] = member
        self.ctx.record("member_added", by=actor, member=member)
        return member["id"]

    def list(self):
        return [member_view(m) for m in self.ctx.data["members"].values()]

    def change(self, actor, member_id, body):
        member = self.ctx.member(member_id)
        name = self._text(body, "name", False)
        if name is not None and not name:
            raise bad_request("The name must not be empty.")
        phone = self._text(body, "phone", False)
        address = self._email(body, False, owner=member)
        flag = self._flag(body)
        if flag is False and member["organiser"] and member["active"] and len(self._active_organisers()) <= 1:
            raise conflict("The club must always have at least one organiser.")

        if any(value is not None for value in (name, phone, address)):
            for field, value in (("name", name), ("phone", phone), ("email", address)):
                if value is not None:
                    member[field] = value
            self.ctx.record("member_changed", by=actor, member=member)
        if flag is not None and flag != member["organiser"]:
            member["organiser"] = flag
            self.ctx.record("organiser_changed", by=actor, member=member)
            if not flag:
                self.trips.drop_contact(member["id"])
        return member_view(member)

    def remove(self, actor, member_id):
        member = self.ctx.member(member_id)
        if not member["active"]:
            return
        if member["organiser"] and len(self._active_organisers()) <= 1:
            raise conflict("The club must always have at least one organiser.")
        member["active"] = False
        self.auth.end_member_access(member["id"])
        self.ctx.record("member_removed", by=actor, member=member)
        self.trips.drop_contact(member["id"])
        self.trips.release_member(member)
