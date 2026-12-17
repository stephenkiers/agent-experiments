"""Queueing email, and the wording shared between messages."""
from . import clock


def send(db, to, kind, subject, body):
    db.execute("INSERT INTO mail (recipient, subject, body, kind) VALUES (?, ?, ?, ?)",
               (to, subject, body, kind))


def when(config, starts_at):
    """A trip time as members read it: club time, 24-hour clock."""
    local = clock.parse(starts_at).astimezone(config.zone)
    return f"{local:%A} {local.day} {local:%B %Y} at {local:%H:%M}"


def about_trip(db, config, member, trip, kind, subject, text):
    """Email one member about one trip."""
    send(db, member["email"], kind, f"{subject}: {trip['title']}",
         f"Hello {member['name']},\n\n{text}\n\n"
         f"Trip: {trip['title']}\nStarts: {when(config, trip['starts_at'])}\n")
