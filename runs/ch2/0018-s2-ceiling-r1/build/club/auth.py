"""Who is calling. Two ways, chosen by the AUTH setting.

`LinkAuth` (the default) emails a login link and then issues a session.
`HeaderAuth` trusts an X-Member-Email header set by a single sign-on service in
front of us, so it must only be used where nothing else can reach this server.
Both offer identify / request_link / login, so nothing else needs to know which
is in use.
"""

import hashlib
import secrets
from datetime import timedelta

from . import clock, mail, people
from .errors import Refusal, StartupError

LINK_LIFETIME = timedelta(days=7)
SESSION_LIFETIME = timedelta(days=90)
LINKS_PER_HOUR = 3

LINK_REPLY = {"message": "If that address belongs to a member, we have sent it a login link."}


def _digest(secret):
    # Only hashes are stored, so the data file holds nothing that logs anyone in.
    return hashlib.sha256(secret.encode("utf-8", "replace")).hexdigest()


def _live(entries, now):
    return {k: v for k, v in entries.items() if clock.parse(v["expires_at"]) > now}


def _issue(state, table, member, now, lifetime):
    secret = secrets.token_urlsafe(32)
    state[table] = _live(state[table], now)
    state[table][_digest(secret)] = {"member_id": member["id"],
                                     "expires_at": clock.stamp(now + lifetime)}
    return secret


def _holder(state, table, secret, now):
    entry = state[table].get(_digest(secret))
    if entry is None or clock.parse(entry["expires_at"]) <= now:
        return None
    member = state["members"].get(str(entry["member_id"]))
    return member if member and member["active"] else None


def forget(state, member_id):
    """End every link and session belonging to a member."""
    for table in ("login_tokens", "sessions"):
        state[table] = {k: v for k, v in state[table].items() if v["member_id"] != member_id}


class LinkAuth:
    def identify(self, state, now, headers):
        scheme, _, session = headers.get("authorization", "").partition(" ")
        member = None
        if scheme.lower() == "bearer":
            member = _holder(state, "sessions", session.strip(), now)
        if member is None:
            raise Refusal(401, "Please log in to carry on.")
        return member

    def request_link(self, app, state, now, body):
        """The reply is the same whoever asks, so it never reveals who is a member."""
        address = body.get("email")
        if not isinstance(address, str) or not address.strip() or len(address) > 254:
            raise Refusal(400, "Please give an email address.")
        key = people.address_key(address)
        hour_ago = now - timedelta(hours=1)
        recent = {k: [t for t in times if clock.parse(t) > hour_ago]
                  for k, times in state["login_requests"].items()}
        state["login_requests"] = {k: v for k, v in recent.items() if v}
        times = state["login_requests"].setdefault(key, [])
        if len(times) < LINKS_PER_HOUR:
            times.append(clock.stamp(now))
            member = people.by_email(state, address)
            if member and member["active"]:
                token = _issue(state, "login_tokens", member, now, LINK_LIFETIME)
                app.postbox.send(state, "login", member, link=mail.LOGIN_LINK + token)
        return 200, LINK_REPLY

    def login(self, state, now, body):
        token = body.get("token")
        member = _holder(state, "login_tokens", token, now) if isinstance(token, str) else None
        if member is None:
            raise Refusal(401, "That login link no longer works. Please ask for a new one.")
        session = _issue(state, "sessions", member, now, SESSION_LIFETIME)
        return 200, {"session": session, "member_id": member["id"],
                     "organiser": member["organiser"]}


class HeaderAuth:
    def identify(self, state, now, headers):
        address = headers.get("x-member-email", "")
        member = people.by_email(state, address) if address.strip() else None
        if member is None or not member["active"]:
            raise Refusal(401, "We do not know you as a member of this club.")
        return member

    def request_link(self, app, state, now, body):
        raise Refusal(403, "Login links are not used here. Please use your usual club login.")

    def login(self, state, now, body):
        raise Refusal(403, "Login links are not used here. Please use your usual club login.")


def choose(setting):
    if setting in ("", "link"):
        return LinkAuth()
    if setting == "header":
        return HeaderAuth()
    raise StartupError(f"Unknown AUTH setting '{setting}'. Use 'header', or leave it unset.")
