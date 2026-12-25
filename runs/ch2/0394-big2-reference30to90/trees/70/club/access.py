"""Logging in: emailed links and sessions, or a trusted header.

A link works for 7 days and can be used again; a session lasts 90 days. Asking for a link gives the
same reply for anyone, and at most 3 links go to one address in any hour.
"""

from __future__ import annotations

import secrets
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from . import notices as tell
from .clock import read_time, write_time
from .membership import addresses_of, find_member_by_any_address, find_member_by_address, same_address
from .notices import Notice
from .records import ClubRecord, Member
from .refusals import Refusal, bad_request, please_log_in

LINK_ADDRESS = "https://club.example/login?token="
LINKS_PER_HOUR = 3
SESSION_DAYS = 90
LINK_ASKED_REPLY = {"message": "If that address belongs to a member, a login link is on its way."}


def link_lifetime() -> timedelta:
    return timedelta(days=7)


@dataclass
class AccessRecord:
    """Login links, sessions and recent link requests. Kept on disk but not in the export."""

    links: dict[str, dict] = field(default_factory=dict)
    sessions: dict[str, dict] = field(default_factory=dict)
    link_requests: dict[str, list[str]] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {"links": self.links, "sessions": self.sessions, "link_requests": self.link_requests}

    @classmethod
    def from_dict(cls, data: dict) -> AccessRecord:
        return cls(dict(data.get("links", {})), dict(data.get("sessions", {})),
                   dict(data.get("link_requests", {})))


class Doorkeeper:
    def __init__(self, record: ClubRecord, access: AccessRecord, now: datetime, header_login: bool):
        self.record = record
        self.access = access
        self.now = now
        self.header_login = header_login

    def ask_for_link(self, email: str, notices: list[Notice]) -> dict:
        self._refuse_if_header_login()
        if not email.strip():
            raise bad_request("Please give the email address you use with the club.", "email_required")
        if not self._may_send_another_link(email):
            return LINK_ASKED_REPLY
        member = find_member_by_any_address(self.record, email)
        if member is None:
            member = self._unknown_address(email)
            if member is None:
                return LINK_ASKED_REPLY
        # The link goes only to the address it was asked for with, and only works while that is still theirs.
        address = member.second_email if member.second_email and same_address(member.second_email) == same_address(email) \
            else member.email
        token = secrets.token_urlsafe(24)
        self.access.links[token] = {"member_id": member.id, "issued_at": write_time(self.now), "used": False,
                                    "address": address}
        notices.append(Notice(tell.LOGIN, member.id, address=address,
                              details={"name": member.shown_name, "link": LINK_ADDRESS + token}))
        return LINK_ASKED_REPLY

    def _unknown_address(self, email: str) -> Member | None:
        """only members can log in; an unknown address gets nothing, and nothing is said."""
        return None
        member = Member(self.record.next_member_id(), email.strip(), email.split("@")[0].strip(), "", False)
        self.record.members[member.id] = member
        return member

    def _may_send_another_link(self, email: str) -> bool:
        """at most 3 links per address in any hour, strangers' addresses counted too."""
        key = same_address(email)
        an_hour_ago = self.now - timedelta(hours=1)
        recent = [stamp for stamp in self.access.link_requests.get(key, []) if read_time(stamp) > an_hour_ago]
        if len(recent) >= LINKS_PER_HOUR:
            self.access.link_requests[key] = recent
            return False
        self.access.link_requests[key] = recent + [write_time(self.now)]
        return True

    def log_in(self, token: str) -> dict:
        self._refuse_if_header_login()
        link = self.access.links.get(token) if isinstance(token, str) else None
        if link is None or self._link_has_expired(link):
            raise Refusal(401, "That login link has expired, so please ask for a new one.", "link_expired")
        member = self.record.member(link["member_id"])
        if member is None or not member.active:
            raise Refusal(401, "That login link has expired, so please ask for a new one.", "link_expired")
        sent_to = link.get("address")
        if sent_to is not None and same_address(sent_to) not in (same_address(a) for a in addresses_of(member)):
            raise Refusal(401, "That login link has expired, so please ask for a new one.", "link_expired")
        session = secrets.token_urlsafe(32)
        self.access.sessions[session] = {"member_id": member.id, "started_at": write_time(self.now)}
        return {"session": session, "member_id": member.id, "organiser": member.organiser}

    def _link_has_expired(self, link: dict) -> bool:
        return self.now >= read_time(link["issued_at"]) + link_lifetime()

    def who_is_asking(self, bearer: str | None, header_email: str | None) -> Member:
        if self.header_login:
            member = find_member_by_address(self.record, header_email or "") if header_email else None
        else:
            member = self._member_with_session(bearer)
        if member is None or not member.active:
            raise please_log_in()
        return member

    def _member_with_session(self, bearer: str | None) -> Member | None:
        session = self.access.sessions.get(bearer or "")
        if session is None:
            return None
        if self.now >= read_time(session["started_at"]) + timedelta(days=SESSION_DAYS):
            return None
        return self.record.member(session["member_id"])

    def _refuse_if_header_login(self) -> None:
        if self.header_login:
            raise bad_request("This club logs members in another way, so no login link is needed.",
                              "links_not_used")
