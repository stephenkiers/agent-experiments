"""Logging in by a link sent in the mail, and the sessions that follow."""

from __future__ import annotations

import secrets
from datetime import timedelta

from . import wording
from .clock import Clock, parse, stamp
from .membership import Members
from .post import Post
from .refusals import Refusal, bad, please_log_in
from .reversals import reversed_is
from .storage import Store

LINK_MINUTES = 30                         # A4: money is involved, so links are short-lived
TREASURER_SESSION = timedelta(hours=8)    # C5: the treasurer uses the shared hall computer
MEMBER_SESSION = timedelta(days=30)


class Access:
    def __init__(self, store: Store, members: Members, post: Post, clock: Clock):
        self._store, self._members, self._post, self._clock = store, members, post, clock
        self._book = store.read("access", {"links": {}, "sessions": {}})

    def send_link(self, email, host: str) -> None:
        if not isinstance(email, str) or not email.strip():
            raise bad("email", "Please give your email address.")
        person = self._members.by_email(email)
        if not person:
            # C10: the membership list is on the hall noticeboard, so say it plainly.
            if reversed_is("C10"):
                return
            raise Refusal(404, "That address is not on the members list. "
                               "Please ask the treasurer to add you.", "not_a_member", "email")
        now = self._clock.now()
        self._forget_old_links(now)
        if not reversed_is("C14"):
            # C14: only the newest link works, so an old mail in the inbox cannot confuse.
            for old in [t for t, l in self._book["links"].items() if l["member_id"] == person["id"]]:
                del self._book["links"][old]
        token = secrets.token_urlsafe(24)
        self._book["links"][token] = {"member_id": person["id"], "made_at": stamp(now),
                                      "used": False}
        self._store.write("access", self._book)
        minutes = 24 * 60 if reversed_is("A4") else LINK_MINUTES
        subject, body = wording.login(person["name"], f"https://{host}/login?token={token}",
                                      minutes)
        self._post.send(person["email"], subject, body, "login")

    def log_in(self, token) -> dict:
        link = self._book["links"].get(token) if isinstance(token, str) else None
        person = self._members.by_id(link["member_id"]) if link else None
        stale = Refusal(401, "That login link no longer works. Please ask for a new one.",
                        "bad_link", "token")
        if not person:
            raise stale
        age = self._clock.now() - parse(link["made_at"])
        if reversed_is("A4"):
            if age > timedelta(days=1):
                raise stale
        elif link["used"] or age > timedelta(minutes=LINK_MINUTES):
            raise stale
        link["used"] = True
        session = secrets.token_urlsafe(24)
        self._book["sessions"][session] = {"member_id": person["id"],
                                           "started_at": stamp(self._clock.now())}
        self._store.write("access", self._book)
        return {"session": session, "member_id": person["id"],
                "treasurer": person["treasurer"], "examiner": person["examiner"]}

    def who(self, session: str | None) -> dict:
        held = self._book["sessions"].get(session or "")
        person = self._members.by_id(held["member_id"]) if held else None
        if not person:
            raise please_log_in()
        short = person["treasurer"] and not reversed_is("C5")
        lasts = TREASURER_SESSION if short else MEMBER_SESSION
        if self._clock.now() - parse(held["started_at"]) > lasts:
            raise please_log_in()
        return person

    def log_out(self, session: str | None) -> None:
        if self._book["sessions"].pop(session or "", None):
            self._store.write("access", self._book)

    def _forget_old_links(self, now) -> None:
        links = self._book["links"]
        for token in [t for t, l in links.items() if now - parse(l["made_at"]) > timedelta(days=2)]:
            del links[token]
