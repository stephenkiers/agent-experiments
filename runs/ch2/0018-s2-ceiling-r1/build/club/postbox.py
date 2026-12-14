"""Composing an email to a member: who it is from, and what fills the template."""

from . import clock, mail, people


class Postbox:
    def __init__(self, config, templates, default_contact):
        self.config = config
        self._templates = templates
        self._default_contact = config.club_contact or default_contact

    def contacts(self, state, trip):
        """(reply addresses, names to sign with) for a trip, or for the club."""
        organisers = [state["members"][str(i)] for i in trip["contacts"]] if trip else []
        if organisers:
            return ([m["email"] for m in organisers],
                    " and ".join(m["name"] for m in organisers))
        return [self._default_contact], self.config.club_name

    def send(self, state, kind, member, trip=None, **fields):
        """Queue a mail about a trip to a member. Removed members get nothing."""
        if member["active"]:
            self.send_to_address(state, kind, member["email"],
                                 people.first_name(member["name"]), trip, **fields)

    def send_to_address(self, state, kind, address, name, trip=None, **fields):
        reply_to, signed = self.contacts(state, trip)
        fields.update(club_name=self.config.club_name, name=name, contacts=signed)
        if trip:
            fields.update(trip_title=trip["title"],
                          trip_time=self.config.words(clock.parse(trip["starts_at"])))
        subject, body = self._templates.render(kind, fields)
        mail.enqueue(state, address, kind, subject, body, reply_to)
