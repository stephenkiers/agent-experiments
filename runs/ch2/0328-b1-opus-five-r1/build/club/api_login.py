"""Logging in and out.

    POST /login/request  {"email"}   200 {} whatever the address; a member gets a link
    POST /login          {"token"}   200 {"session", "member_id", "organiser"}
    POST /logout                     200 {}  ends this session
    POST /logout/all                 200 {}  ends every session and kills every login link

With ``AUTH=header`` the national login system identifies members, so no
links are sent: the two login calls are refused with ``not_found`` and the
logout calls do nothing.  See auth.py for the rules about links.
"""

from datetime import timedelta

from . import auth, members, validate
from .auth import MEMBER
from .errors import INVALID_INPUT, INVALID_TOKEN, NOT_FOUND, ApiError

LOGIN_URL = "https://club.example/login?token={token}"


def _links_only(app):
    if app.settings.auth != "link":
        raise ApiError(NOT_FOUND, "Login links are not used here; log in through the "
                                  "club's login system.")


def register(router):
    @router.route("POST", "/login/request")
    def request_link(app, req):
        _links_only(app)
        address = req.body.get("email")
        if not isinstance(address, str) or not address.strip():
            raise ApiError(INVALID_INPUT, "'email' is required.")
        config = app.config
        with app.store.transaction() as state:
            now = app.clock.now()
            if not auth.allow_login_request(state, address, now, config.login_links_per_hour):
                return {}
            member = members.find_by_email(state, address)
            if member is None or not member["active"]:
                return {}
            token = auth.issue_login_link(state, member["id"], now, config.login_link_days)
            app.mailer.queue(state, "login", member["email"],
                             {"name": member["name"], "link": LOGIN_URL.format(token=token)},
                             expires_at=now + timedelta(days=config.login_link_days))
        return {}

    @router.route("POST", "/login")
    def log_in(app, req):
        _links_only(app)
        token = validate.text(req.body, "token", max_length=500)
        with app.store.transaction() as state:
            now = app.clock.now()
            member_id = auth.login_link_member_id(state, token, now)
            member = members.get(state, member_id) if member_id is not None else None
            if member is None or not member["active"]:
                raise ApiError(INVALID_TOKEN, "That login link has expired or is not valid. "
                                              "Please ask for a new one.")
            session = auth.start_session(state, member["id"], now, app.config.session_days)
            return {"session": session, "member_id": member["id"],
                    "organiser": member["organiser"]}

    @router.route("POST", "/logout", auth=MEMBER)
    def log_out(app, req):
        if req.session_token:
            with app.store.transaction() as state:
                auth.end_session(state, req.session_token)
        return {}

    @router.route("POST", "/logout/all", auth=MEMBER)
    def log_out_everywhere(app, req):
        with app.store.transaction() as state:
            auth.log_out_everywhere(state, req.member["id"])
        return {}
