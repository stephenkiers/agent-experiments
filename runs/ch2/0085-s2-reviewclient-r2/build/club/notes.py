"""Sentences dropped into email templates."""

from __future__ import annotations

from typing import Sequence

from .models import MailKind


def guest_note(kind: MailKind, names: Sequence[str]) -> str:
    """The line about a member's guest, or nothing."""
    if not names:
        return ""
    joined = ", ".join(names)
    if kind == MailKind.REMINDER:
        return f"Your guest {joined} has a place too."
    return f"Your booking includes your guest: {joined}."


def on_behalf_note(on_behalf: bool) -> str:
    """The line saying an organiser acted, or nothing."""
    return "An organiser made this change for you." if on_behalf else ""
