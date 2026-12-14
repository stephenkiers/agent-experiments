"""The wording of every email, and writing queued mail to DATA_DIR/outbox."""

import json
import os

from .clock import parse_time

LOGIN_URL = "https://club.example/login?token="


def queue(ctx, recipient, kind, subject, body):
    ctx.db.execute(
        "INSERT INTO mail_queue (recipient, subject, body, kind) VALUES (?, ?, ?, ?)",
        (recipient, subject, body, kind),
    )


def flush(conn, outbox):
    """Write each queued email as one file. Safe to repeat after a crash."""
    for row in conn.execute("SELECT * FROM mail_queue ORDER BY id").fetchall():
        message = {
            "to": row["recipient"],
            "subject": row["subject"],
            "body": row["body"],
            "kind": row["kind"],
        }
        # Written elsewhere first, so nobody reading the outbox sees half a file.
        partial = outbox.parent / f"mail-{os.getpid()}.partial"
        partial.write_text(json.dumps(message, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(partial, outbox / f"{row['id']:010d}.json")
        with conn:
            conn.execute("DELETE FROM mail_queue WHERE id = ?", (row["id"],))


def when(ctx, starts_at):
    """A trip's start in club time, e.g. 'Saturday 1 May 2027 at 09:00'."""
    local = parse_time(starts_at).astimezone(ctx.config.zone)
    return f"{local:%A} {local.day} {local:%B %Y} at {local:%H:%M}"


def login_link(ctx, member, token, days):
    queue(
        ctx, member["email"], "login", "Your login link",
        f"Hello {member['name']},\n\nUse this link to log in. It works for {days} days.\n\n"
        f"{LOGIN_URL}{token}\n",
    )


def about_trip(ctx, member, trip, kind, subject, message):
    """An email to a member about one trip."""
    queue(
        ctx, member["email"], kind, f"{subject}: {trip['title']}",
        f"Hello {member['name']},\n\n{message}\n\n"
        f"Trip: {trip['title']}\nStarts: {when(ctx, trip['starts_at'])}\n",
    )


def empty_places(ctx, recipient, trip, free, waiting):
    noun = "place is" if free == 1 else "places are"
    queue(
        ctx, recipient, "empty_place", f"Unfilled: {trip['title']}",
        f"{free} {noun} still empty.\nOn the waiting list: {waiting}\n\n"
        f"Trip: {trip['title']}\nStarts: {when(ctx, trip['starts_at'])}\n",
    )
