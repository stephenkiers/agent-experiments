"""Logging in and out.

* ``POST /login/request`` ``{"email"}`` -> 200 ``{}`` whatever the address.
  If it belongs to a current member and is under the hourly limit, a login
  link is emailed (kind ``login``). Unknown, switched-off and throttled
  addresses get exactly the same reply and no mail (client answers Q23, Q37).
* ``POST /login`` ``{"token"}`` -> ``{"session", "member_id", "organiser"}``.
  The link keeps working until it expires, so a second click (or a mail
  scanner opening it first) does no harm.
* ``POST /logout`` -> ``{}``: ends the session used for this call.
* ``POST /logout/all`` -> ``{}``: ends every session of the caller.

With ``AUTH=header`` the national login system identifies members, so the two
login calls answer 404 and send nothing; the logout calls answer ``{}``.
"""

from .. import auth, members
from ..errors import not_found
from ..validate import field_email, field_str

LOGIN_URL = "https://club.example/login?token="


def setup(app):
    router = app.router
    settings = app.settings

    def refuse_in_header_mode():
        if settings.auth == "header":
            raise not_found("Logging in is handled by the national login system, not by email links.")

    @router.route("POST", "/login/request")
    def request_link(ctx):
        refuse_in_header_mode()
        email = field_email(ctx.body)
        now = ctx.now()
        with app.store.transaction() as state:
            auth.prune(state, now)
            if not auth.take_link_allowance(state, email, now, settings.login_links_per_hour):
                return {}
            member = members.find_by_email(state, email)
            if member is None or not member["active"]:
                return {}
            token = auth.create_login_link(state, member["id"], now, settings.login_link_days)
            app.mailer.queue(
                state, "login", to=member["email"], now=now,
                values={"name": member["name"], "link": LOGIN_URL + token},
            )
        return {}

    @router.route("POST", "/login")
    def log_in(ctx):
        refuse_in_header_mode()
        token = field_str(ctx.body, "token", max_length=500)
        now = ctx.now()
        with app.store.transaction() as state:
            member = auth.use_login_link(state, token, now)
            session = auth.create_session(state, member["id"], now, settings.session_days)
        return {"session": session, "member_id": member["id"], "organiser": member["organiser"]}

    @router.route("POST", "/logout")
    def log_out(ctx):
        ctx.member()
        token = ctx.session_token()
        if settings.auth == "link" and token:
            with app.store.transaction() as state:
                auth.end_session(state, token)
        return {}

    @router.route("POST", "/logout/all")
    def log_out_everywhere(ctx):
        caller = ctx.member()
        if settings.auth == "link":
            with app.store.transaction() as state:
                auth.end_all_sessions(state, caller["id"])
        return {}
