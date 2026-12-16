"""Who is calling. Two ways, chosen by the AUTH setting:

  link    (default) a login link by email, then a session token.
  header  trust the X-Member-Email header, set by a login service in front.
"""

import hashlib
import secrets

from . import members, notify
from .clock import HOUR
from .errors import Refused, SetupError
from .fields import clean_email, email_key

LINK_LASTS = 7 * 24 * HOUR
SESSION_LASTS = 90 * 24 * HOUR
LINKS_PER_HOUR = 3
_LOG_IN = "Please log in to carry on."


def _digest(token):
    return hashlib.sha256(token.encode("utf-8", "replace")).hexdigest()


def _issue(app, member_id, kind, expires):
    token = secrets.token_urlsafe(32)
    app.store.run(
        "INSERT INTO tokens VALUES (?, ?, ?, ?)", _digest(token), member_id, kind, expires
    )
    return token


def _lookup(app, now, token, kind):
    return app.store.one(
        "SELECT m.* FROM tokens t JOIN members m ON m.id = t.member_id"
        " WHERE t.hash = ? AND t.kind = ? AND t.expires > ? AND m.active",
        _digest(token), kind, now,
    )


class LinkAuth:
    def request_link(self, app, now, body):
        """The reply is the same whether or not the address is a member's."""
        address = clean_email(body.get("email"))
        key = email_key(address)
        recent = app.store.one(
            "SELECT COUNT(*) AS n FROM login_requests WHERE email_key = ? AND at > ? AND at <= ?",
            key, now - HOUR, now,
        )
        if recent["n"] < LINKS_PER_HOUR:
            app.store.run("INSERT INTO login_requests VALUES (?, ?)", key, now)
            member = members.by_email(app, address)
            if member:
                token = _issue(app, member["id"], "login", now + LINK_LASTS)
                notify.send_login_link(app, member, token, now)
        return {"message": "If that address belongs to a member, a login link is on its way."}

    def login(self, app, now, body):
        token = body.get("token")
        member = _lookup(app, now, token, "login") if isinstance(token, str) else None
        if member is None:
            raise Refused(401, "That login link does not work any more, so please ask for a new one.")
        session = _issue(app, member["id"], "session", now + SESSION_LASTS)
        return {"session": session, "member_id": member["id"],
                "organiser": bool(member["organiser"])}

    def caller(self, app, now, headers):
        scheme, _, token = (headers.get("authorization") or "").partition(" ")
        member = None
        if scheme.lower() == "bearer" and token.strip():
            member = _lookup(app, now, token.strip(), "session")
        if member is None:
            raise Refused(401, _LOG_IN)
        return member


class HeaderAuth:
    def request_link(self, app, now, body):
        raise Refused(403, "Login links are not used here, so please log in the usual way.")

    login = request_link

    def caller(self, app, now, headers):
        member = members.by_email(app, headers.get("x-member-email") or "")
        if member is None:
            raise Refused(401, _LOG_IN)
        return member


def choose(name):
    methods = {"": LinkAuth, "link": LinkAuth, "header": HeaderAuth}
    if name not in methods:
        raise SetupError(f"AUTH must be 'link' or 'header', not {name!r}.")
    return methods[name]()
