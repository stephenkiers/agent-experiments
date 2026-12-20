"""No mail holds another member's email address or phone number.

Mails quote what people typed (titles, names, meal and room names, allergy words), so every letter
is checked as a whole, just before it is sent, and anything of another member's is blanked.
"""

from __future__ import annotations

import re

from .membership import same_address
from .records import ClubRecord

REMOVED = "[removed]"
SHORTEST_PHONE = 5       # fewer digits than this would blank ordinary numbers
_GAP = r"[ .()\-]*"      # how the digits of a phone number may be spaced


def without_others_contacts(record: ClubRecord, letter: dict) -> dict:
    """The letter, with other members' details blanked in its subject and body."""
    reader = same_address(letter["to"])
    own = [m for m in record.members.values() if same_address(m.email) == reader]
    others = [m for m in record.members.values() if same_address(m.email) != reader]
    own_phones = {_phone_pattern(m.phone) for m in own}
    patterns = [_address_pattern(m.email) for m in others]
    patterns += [p for p in (_phone_pattern(m.phone) for m in others) if p and p not in own_phones]
    cleaned = dict(letter)
    for part in ("subject", "body"):
        for pattern in patterns:
            cleaned[part] = re.sub(pattern, REMOVED, cleaned[part], flags=re.IGNORECASE)
    return cleaned


def _address_pattern(email: str) -> str:
    """The whole address only, not the end of a longer one."""
    return rf"(?<![\w.+-]){re.escape(email.strip())}(?![\w-]|\.\w)"


def _phone_pattern(phone: str) -> str | None:
    """The number however it is spaced, and with `0` or `+44` in front alike."""
    digits = re.sub(r"\D", "", phone)
    if len(digits) < SHORTEST_PHONE:
        return None
    prefix = r"\+?"
    national = re.match(r"\s*(?:(?:\+|00)44\s*(?:\(0\))?|0)", phone)
    if national:
        digits = re.sub(r"\D", "", phone[national.end():])
        prefix = rf"(?:(?:\+|00){_GAP}44{_GAP}(?:0{_GAP})?|\(?0{_GAP})"
    return rf"(?<!\w){prefix}{_GAP.join(digits)}(?!\w)"
