"""What the foundation needs to know about members."""

from dataclasses import dataclass

from .clock import iso

MAX_NAME, MAX_EMAIL, MAX_PHONE = 200, 254, 50
FORMER_MEMBER = "Former member"  # the name an erased member is left with


@dataclass(frozen=True)
class Member:
    id: int
    name: str
    email: str
    phone: str
    organiser: bool

    @classmethod
    def from_row(cls, row):
        return cls(row["id"], row["name"], row["email"], row["phone"],
                   bool(row["organiser"]))


def email_key(email):
    """Addresses are the same if they match ignoring case and spaces."""
    return "".join(email.split()).lower()


def looks_like_email(value):
    """A loose check: one '@' with something either side, and no list separators."""
    if not isinstance(value, str):
        return False
    local, at, domain = email_key(value).partition("@")
    return bool(local and at and domain) and "@" not in domain and \
        not any(c in value for c in ",;<>\r\n")


def find_by_email(conn, email):
    """The active member with this address, or None."""
    row = conn.execute("SELECT * FROM members WHERE email_key = ? AND active = 1",
                       (email_key(email),)).fetchone()
    return Member.from_row(row) if row else None


def ensure_first_organiser(conn, email, now):
    """On an empty database, create the organiser named by ORGANISER_EMAIL.

    Returns False if there is nobody at all and no address was given.
    """
    if conn.execute("SELECT 1 FROM members LIMIT 1").fetchone():
        return True
    if not email:
        return False
    address = "".join(email.split())
    conn.execute(
        "INSERT INTO members (name, email, email_key, organiser, created_at)"
        " VALUES (?, ?, ?, 1, ?)",
        ("Organiser", address, email_key(address), iso(now)))
    return True


def club_contact(conn, config):
    """Where replies go when a trip has no contacts of its own.

    The configured address, else the first organiser's (or, if they have since
    been switched off, the longest-standing organiser's).
    """
    if config.club_contact:
        return config.club_contact
    row = conn.execute(
        "SELECT email FROM members WHERE organiser = 1 AND active = 1"
        " ORDER BY id LIMIT 1").fetchone()
    return row["email"] if row else None
