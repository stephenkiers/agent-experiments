"""The wording of every email the service sends."""
from .clock import friendly


def _send(tx, member, kind, subject, *paragraphs):
    text = "\n\n".join(p for p in paragraphs if p)
    tx.mail(member["email"], kind, subject, f"Hello {member['name']},\n\n{text}\n")


def _when(tx, trip):
    return f"{trip['title']} on {friendly(trip['starts_at'], tx.config.zone)}"


def _details(tx, trip):
    lines = [trip["title"], f"When: {friendly(trip['starts_at'], tx.config.zone)}"]
    if trip["meeting_place"]:
        lines.append(f"Meeting place: {trip['meeting_place']}")
    if trip["description"]:
        lines.append(f"\n{trip['description']}")
    return "\n".join(lines)


def _how_to(tx):
    return (f"To see the trip or drop out, go to {tx.config.site_url}, ask for a login link "
            "with this email address, open the link and choose the trip.")


def _note(note):
    return f"Note from the organiser:\n{note}" if note else ""


# --- Accounts ---------------------------------------------------------------

def login(tx, member, token):
    _send(tx, member, "login", "Your login link",
          "Use this link to log in. It works for 7 days.",
          f"{tx.config.site_url}/login?token={token}",
          "If you did not ask for it, you can ignore this email.")


def welcome(tx, member):
    _send(tx, member, "welcome", "Welcome to the walking club",
          "You have been added to the club's trip sign-up.",
          f"To get started, go to {tx.config.site_url} and ask for a login link with this email "
          "address. We will email you the link; open it and you are logged in. You can then "
          "see the trips, sign up and drop out.")


def details_changed(tx, member, what):
    _send(tx, member, "account", "Your club details have changed",
          "An organiser has made these changes:", "\n".join(what),
          f"To log in, go to {tx.config.site_url} and ask for a login link with this email address.")


def removed(tx, member):
    _send(tx, member, "removed", "You have been removed from the trip sign-up",
          "An organiser has removed you, and you are no longer signed up for any coming trips. "
          "If you think this is a mistake, please speak to an organiser.")


# --- Places on trips --------------------------------------------------------

def going(tx, member, trip, by_organiser=False):
    _send(tx, member, "signup", f"You are going: {trip['title']}",
          "An organiser has signed you up." if by_organiser else "",
          "You have a place on this trip.", _details(tx, trip), _how_to(tx))


def waiting(tx, member, trip, position, by_organiser=False):
    _send(tx, member, "signup", f"Waiting list: {trip['title']}",
          "An organiser has signed you up." if by_organiser else "",
          f"You do not have a place yet. You are number {position} on the waiting list.",
          "If a place comes free we will email you. In the last "
          f"{tx.config.late_window_hours} hours before the start, places are not given out "
          "automatically: everyone waiting is emailed, and the first to accept gets it.",
          _details(tx, trip), _how_to(tx))


def offer(tx, member, trip):
    _send(tx, member, "offer", f"A place is free: {trip['title']}",
          "A place has come free. It goes to the first person on the waiting list to accept it.",
          f"To accept, go to {tx.config.site_url}, ask for a login link with this email address, "
          "open the link, choose the trip and accept the place.",
          _details(tx, trip))


def promoted(tx, member, trip):
    _send(tx, member, "promoted", f"You now have a place: {trip['title']}",
          "You have moved off the waiting list and have a place.",
          "If you can no longer come, please drop out so someone else can.",
          _details(tx, trip), _how_to(tx))


def dropped_out(tx, member, trip):
    _send(tx, member, "dropout", f"You have dropped out: {trip['title']}",
          f"You are no longer signed up for {_when(tx, trip)}.")


def taken_off(tx, member, trip):
    _send(tx, member, "dropout", f"You have been taken off: {trip['title']}",
          f"An organiser has taken you off {_when(tx, trip)}.",
          f"If you think this is a mistake, please speak to an organiser, or go to "
          f"{tx.config.site_url} to log in and sign up again.")


# --- Changes to trips -------------------------------------------------------

def changed(tx, member, trip, changes, note):
    """`changes` is a list of lines; it is empty when there is only a note."""
    subject = f"Trip changed: {trip['title']}" if changes else f"About: {trip['title']}"
    _send(tx, member, "changed", subject,
          "A trip you signed up for has changed." if changes
          else "There is news about a trip you signed up for.",
          "\n".join(changes), _note(note), _details(tx, trip), _how_to(tx))


def cancelled(tx, member, trip, note):
    _send(tx, member, "cancelled", f"Cancelled: {trip['title']}",
          f"{_when(tx, trip)} has been cancelled.", _note(note))


def reminder(tx, member, trip):
    _send(tx, member, "reminder", f"Reminder: {trip['title']}",
          "You have a place on this trip.", _details(tx, trip),
          "If you can no longer come, please drop out so someone else can.", _how_to(tx))


# --- To organisers ----------------------------------------------------------

def late_dropout(tx, organiser, trip, leaver, outcome):
    _send(tx, organiser, "late-dropout", f"Late drop-out: {trip['title']}",
          f"{leaver['name']} is no longer going on {_when(tx, trip)}.", outcome)


def late_accept(tx, organiser, trip, member):
    _send(tx, organiser, "late-accept", f"Free place taken: {trip['title']}",
          f"{member['name']} has accepted a free place on {_when(tx, trip)}.")
