"""Members: adding, changing, switching off and erasing.

Organisers only, except ``/members/me``:

* ``POST /members`` ``{"email", "name", "phone", "organiser"}`` -> 201
  ``{"id"}``. ``email`` and ``name`` are required; ``phone`` may be left out
  or blank; ``organiser`` defaults to false. An address already used by a
  current member is refused (409 ``email_taken``). The address of a
  switched-off member brings their old record back, with the details sent,
  and its old id (plan item 26); their old bookings are not restored.
* ``GET /members`` -> ``{"members": [...]}``, switched-off members included.
* ``PATCH /members/{id}`` any of ``name``, ``phone``, ``email``,
  ``organiser``. Promoting and demoting is ``organiser``. Changing the address
  stops the login links sent to the old one.
* ``DELETE /members/{id}`` switches the member off: they are logged out at
  once, their links stop working, and other features free their places (see
  events.MEMBER_SWITCHED_OFF). They get no email (client answer Q18).
* ``POST /members/{id}/erase`` switches the member off and wipes their name,
  email and phone; history then shows "Former member" (plan item 29).

Demoting or switching off the last organiser is refused (409
``last_organiser``, plan item 25). Every change is written to the organiser
log.

Anyone logged in:

* ``GET /members/me`` -> ``{"id", "name", "email", "phone", "organiser"}``.
* ``PATCH /members/me`` ``name`` and/or ``phone``. Only an organiser can
  change an address (plan item 28), through ``PATCH /members/{id}``.
"""

from .. import actionlog, auth, events, members
from ..errors import conflict, invalid_input, not_allowed, not_found
from ..validate import field_bool, field_email, field_str

NAME_MAX = 100
PHONE_MAX = 40


def read_name(body, required):
    return field_str(body, "name", required=required, max_length=NAME_MAX)


def read_phone(body, default=None):
    return field_str(body, "phone", required=False, allow_blank=True, max_length=PHONE_MAX, default=default)


def find_member(state, member_id):
    member = members.get_member(state, member_id)
    if member is None:
        raise not_found("There is no member with that id.")
    return member


def refuse_if_last_organiser(state, member, doing):
    if members.is_last_organiser(state, member):
        raise conflict("last_organiser", f"The club must always have an organiser, so you cannot {doing} the last one.")


def setup(app):
    router = app.router

    def switch_off(state, member, now):
        member["active"] = False
        auth.revoke_all(state, member["id"])
        app.events.emit(events.MEMBER_SWITCHED_OFF, state, member, now)

    @router.route("POST", "/members")
    def add_member(ctx):
        now = ctx.now()
        with app.store.transaction() as state:
            caller = ctx.organiser(state)
            body = ctx.body
            email = field_email(body)
            name = read_name(body, required=True)
            phone = read_phone(body, default="")
            organiser = field_bool(body, "organiser", required=False, default=False)

            member = members.find_by_email(state, email)
            if member is not None and member["active"]:
                raise conflict("email_taken", "A member with that email address already exists.")
            if member is not None:
                # Re-adding a switched-off address revives the old record and
                # its history; they need a new link to log in.
                member.update(name=name, phone=phone, organiser=organiser, active=True)
            else:
                member = members.add_member(state, email, name, phone, organiser, now)
            actionlog.record(state, now, actionlog.MEMBER_ADDED, by=caller, member=member)
            return 201, {"id": member["id"]}

    @router.route("GET", "/members")
    def list_members(ctx):
        with app.store.read() as state:
            ctx.organiser(state)
            found = sorted(state["members"].values(), key=lambda m: m["id"])
            return {"members": [members.describe(m) for m in found]}

    @router.route("PATCH", "/members/{id}")
    def change_member(ctx, id):
        now = ctx.now()
        with app.store.transaction() as state:
            caller = ctx.organiser(state)
            member = find_member(state, id)
            body = ctx.body
            name = read_name(body, required=False)
            phone = read_phone(body)
            email = field_email(body, required=False)
            organiser = field_bool(body, "organiser", required=False)
            if all(v is None for v in (name, phone, email, organiser)):
                raise invalid_input("Send at least one of 'name', 'phone', 'email' or 'organiser'.")
            if members.is_erased(member):
                raise not_found("That member's details have been erased.")

            if email is not None and email != member["email"]:
                other = members.find_by_email(state, email)
                if other is not None:
                    raise conflict("email_taken", "Another member already has that email address.")
                member["email"] = email
                # Links already sent went to the old address.
                auth.kill_login_links(state, member["id"])
            if name is not None:
                member["name"] = name
            if phone is not None:
                member["phone"] = phone
            if organiser is False and member["organiser"]:
                refuse_if_last_organiser(state, member, "demote")
                member["organiser"] = False
                app.events.emit(events.ORGANISER_DEMOTED, state, member, now)
            elif organiser is True:
                member["organiser"] = True
            actionlog.record(state, now, actionlog.MEMBER_CHANGED, by=caller, member=member)
        return {}

    @router.route("DELETE", "/members/{id}")
    def switch_off_member(ctx, id):
        now = ctx.now()
        with app.store.transaction() as state:
            caller = ctx.organiser(state)
            member = find_member(state, id)
            if not member["active"]:
                return {}  # already switched off: nothing to do
            refuse_if_last_organiser(state, member, "switch off")
            switch_off(state, member, now)
            actionlog.record(state, now, actionlog.MEMBER_SWITCHED_OFF, by=caller, member=member)
        return {}

    @router.route("POST", "/members/{id}/erase")
    def erase_member(ctx, id):
        now = ctx.now()
        with app.store.transaction() as state:
            caller = ctx.organiser(state)
            member = find_member(state, id)
            if members.is_erased(member):
                return {}
            if member["active"]:
                refuse_if_last_organiser(state, member, "erase")
                switch_off(state, member, now)
            members.erase_details(member)
            actionlog.record(state, now, actionlog.MEMBER_ERASED, by=caller, member=member)
        return {}

    @router.route("GET", "/members/me")
    def who_am_i(ctx):
        return members.describe_self(ctx.member())

    @router.route("PATCH", "/members/me")
    def change_myself(ctx):
        now = ctx.now()
        with app.store.transaction() as state:
            caller = ctx.member(state)
            body = ctx.body
            if "email" in body or "organiser" in body:
                raise not_allowed("You can change your own name and phone number. Ask an organiser to change anything else.")
            name = read_name(body, required=False)
            phone = read_phone(body)
            if name is None and phone is None:
                raise invalid_input("Send 'name', 'phone' or both.")
            if name is not None:
                caller["name"] = name
            if phone is not None:
                caller["phone"] = phone
            actionlog.record(state, now, actionlog.MEMBER_CHANGED, by=caller, member=caller)
        return {}
