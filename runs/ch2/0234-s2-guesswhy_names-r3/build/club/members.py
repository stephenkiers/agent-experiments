"""Club members: adding, editing, switching off."""
from .config import EMAIL
from .context import normalise_email
from .errors import ApiError


def _text(body, key, message):
    value = body.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ApiError(400, message, key)
    return value.strip()


def _email(body):
    value = body.get("email")
    if not isinstance(value, str) or not EMAIL.match(normalise_email(value)):
        raise ApiError(400, "Please give an email address like name@example.org.", "email")
    return normalise_email(value)


def _organiser(body, default):
    value = body.get("organiser", default)
    if not isinstance(value, bool):
        raise ApiError(400, "Please say whether this member is an organiser, yes or no.",
                       "organiser")
    return value


def public(member):
    return {k: member[k] for k in ("id", "email", "name", "phone", "organiser", "active")}


class Members:
    def __init__(self, ctx, auth, trips):
        self.ctx = ctx
        self.auth = auth
        self.trips = trips

    def list(self):
        return {"members": [public(m) for m in self.ctx.store.data["members"]]}

    def _check_email_free(self, email, own_id=None):
        other = self.ctx.member_by_email(email)
        if other and other["id"] != own_id:
            message = ("A member with that address exists but has been switched off."
                       if not other["active"]
                       else "Another member already uses that email address.")
            raise ApiError(409, message, "email")

    def _create(self, name, email, phone, organiser):
        data = self.ctx.store.data
        member = {"id": data["next_member_id"], "email": email, "name": name,
                  "phone": phone, "organiser": organiser, "active": True}
        data["next_member_id"] += 1
        data["members"].append(member)
        return member

    def bootstrap(self, email):
        """Make sure the club's first organiser exists (start-up only)."""
        email = normalise_email(email)
        if not EMAIL.match(email) or self.ctx.member_by_email(email):
            return
        member = self._create("Club organiser", email, "", True)
        self.ctx.log("member_added", None, member["id"])

    def add(self, actor, body):
        name = _text(body, "name", "Please give the member's name.")
        email = _email(body)
        phone = _text(body, "phone", "Please give the member's phone number.")
        organiser = _organiser(body, False)
        self._check_email_free(email)
        member = self._create(name, email, phone, organiser)
        self.ctx.log("member_added", actor, member["id"])
        token = self.auth.new_link(member)
        self.ctx.mailer.queue("welcome", email, "welcome",
                              self.ctx.mailer.values(member, link=self.auth.link_for(token)))
        return 201, {"id": member["id"]}

    def _find(self, member_id):
        member = self.ctx.member(member_id)
        if not member:
            raise ApiError(404, "We could not find that member.")
        return member

    def _other_organiser_exists(self, member):
        return any(m["id"] != member["id"] for m in self.ctx.active_organisers())

    def edit(self, actor, member_id, body):
        member = self._find(member_id)
        changes = {}
        if "name" in body:
            changes["name"] = _text(body, "name", "Please give the member's name.")
        if "phone" in body:
            changes["phone"] = _text(body, "phone", "Please give the member's phone number.")
        if "email" in body:
            changes["email"] = _email(body)
            self._check_email_free(changes["email"], member["id"])
        if "organiser" in body:
            changes["organiser"] = _organiser(body, member["organiser"])
            if (not changes["organiser"] and member["active"] and member["organiser"]
                    and not self._other_organiser_exists(member)):
                raise ApiError(409, "The club must always have at least one organiser.",
                               "organiser")
        if not changes:
            raise ApiError(400, "Please say what to change: name, phone, email or organiser.")
        member.update(changes)
        self.ctx.log("member_changed", actor, member["id"])
        return 200, public(member)

    def remove(self, actor, member_id):
        """Switch a member off: no login, and their places on future trips are freed."""
        member = self._find(member_id)
        if not member["active"]:
            return 200, {}
        if member["id"] == actor["id"]:
            raise ApiError(409, "You cannot remove yourself from the club.")
        if member["organiser"] and not self._other_organiser_exists(member):
            raise ApiError(409, "The club must always have at least one organiser.")
        member["active"] = False
        data = self.ctx.store.data
        for table in ("sessions", "login_tokens"):
            for key in [k for k, r in data[table].items() if r["member_id"] == member["id"]]:
                del data[table][key]
        self.ctx.log("member_removed", actor, member["id"])
        self.trips.release_member(actor, member)
        return 200, {}
