"""Members: organisers manage the club's list; everyone manages their own details.

    POST   /members             organiser  {"email", "name", "phone", "organiser"}  201 {"id"}
    GET    /members             organiser  {"members": [...]}, switched-off ones included
    GET    /members/{id}        organiser  one member
    PATCH  /members/{id}        organiser  any of name, phone, email, organiser   {}
    DELETE /members/{id}        organiser  switch off                             {}
    POST   /members/{id}/erase  organiser  switch off and wipe personal details   {}
    GET    /members/me          anyone     {"id", "name", "email", "phone", "organiser"}
    PATCH  /members/me          anyone     any of name, phone                     {}

Every change is written to the action log.  Repeating a switch-off or erase
succeeds without changing anything.  The rules themselves are in members.py.
"""

from . import actionlog, members, validate
from .auth import MEMBER, ORGANISER
from .errors import NOT_FOUND, ApiError

NAME_LENGTH = 200
PHONE_LENGTH = 50


def _name(body, required):
    return validate.text(body, "name", required=required, max_length=NAME_LENGTH)


def _phone(body, default=None):
    return validate.text(body, "phone", required=False, allow_blank=True,
                         max_length=PHONE_LENGTH, default=default)


def _find(state, member_id):
    """The member, or 404.  Erased members can no longer be changed."""
    member = members.get(state, member_id)
    if member is None or member.get("erased"):
        raise ApiError(NOT_FOUND, "There is no such member.")
    return member


def _change_details(state, member, name, phone):
    """Apply a new name and/or phone; True if anything changed."""
    changed = False
    if name is not None and name != member["name"]:
        member["name"] = name
        changed = True
    if phone is not None and phone != member["phone"]:
        member["phone"] = phone
        changed = True
    return changed


def register(router):
    @router.route("POST", "/members", auth=ORGANISER)
    def add_member(app, req):
        body = req.body
        validate.only(body, {"email", "name", "phone", "organiser"})
        email = validate.email(body, "email")
        name = _name(body, required=True)
        phone = _phone(body, default="")
        organiser = validate.boolean(body, "organiser", required=False, default=False)
        with app.store.transaction() as state:
            now = app.clock.now()
            existing = members.find_by_email(state, email)
            if existing is not None and not existing["active"]:
                members.revive(existing, name, phone, organiser)
                member = existing
            else:
                members.check_email_free(state, email)
                member = members.add(state, email, name, phone, organiser, now)
            actionlog.record(state, now, actionlog.MEMBER_ADDED,
                             by=req.member["id"], member=member["id"])
            return 201, {"id": member["id"]}

    @router.route("GET", "/members", auth=ORGANISER)
    def list_members(app, req):
        with app.store.read() as state:
            everyone = sorted(state["members"].values(), key=lambda m: m["id"])
            return {"members": [members.view(m) for m in everyone]}

    @router.route("GET", "/members/me", auth=MEMBER)
    def show_me(app, req):
        with app.store.read() as state:
            return members.own_view(members.get(state, req.member["id"]))

    @router.route("PATCH", "/members/me", auth=MEMBER)
    def change_me(app, req):
        body = req.body
        validate.only(body, {"name", "phone"})
        name = _name(body, required=False)
        phone = _phone(body)
        with app.store.transaction() as state:
            member = members.get(state, req.member["id"])
            if _change_details(state, member, name, phone):
                actionlog.record(state, app.clock.now(), actionlog.MEMBER_CHANGED,
                                 by=member["id"], member=member["id"])
        return {}

    @router.route("GET", "/members/{id}", auth=ORGANISER)
    def show_member(app, req):
        with app.store.read() as state:
            member = members.get(state, req.params["id"])
            if member is None:
                raise ApiError(NOT_FOUND, "There is no such member.")
            return members.view(member)

    @router.route("PATCH", "/members/{id}", auth=ORGANISER)
    def change_member(app, req):
        body = req.body
        validate.only(body, {"email", "name", "phone", "organiser"})
        name = _name(body, required=False)
        phone = _phone(body)
        email = validate.email(body, "email", required=False)
        organiser = validate.boolean(body, "organiser", required=False)
        with app.store.transaction() as state:
            now = app.clock.now()
            member = _find(state, req.params["id"])
            changed = _change_details(state, member, name, phone)
            if email is not None and email != member["email"]:
                members.set_email(state, member, email)
                changed = True
            if organiser is True and not member["organiser"]:
                member["organiser"] = True
                changed = True
            elif organiser is False and member["organiser"]:
                members.demote(state, member, now, app.member_hooks)
                changed = True
            if changed:
                actionlog.record(state, now, actionlog.MEMBER_CHANGED,
                                 by=req.member["id"], member=member["id"])
        return {}

    @router.route("DELETE", "/members/{id}", auth=ORGANISER)
    def switch_off(app, req):
        with app.store.transaction() as state:
            now = app.clock.now()
            member = _find(state, req.params["id"])
            if members.switch_off(state, member, now, app.member_hooks):
                actionlog.record(state, now, actionlog.MEMBER_SWITCHED_OFF,
                                 by=req.member["id"], member=member["id"])
        return {}

    @router.route("POST", "/members/{id}/erase", auth=ORGANISER)
    def erase(app, req):
        with app.store.transaction() as state:
            now = app.clock.now()
            member = members.get(state, req.params["id"])
            if member is None:
                raise ApiError(NOT_FOUND, "There is no such member.")
            if members.erase(state, member, now, app.member_hooks):
                actionlog.record(state, now, actionlog.MEMBER_ERASED,
                                 by=req.member["id"], member=member["id"])
        return {}
