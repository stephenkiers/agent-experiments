# Contract: cabins

This adds to the sign-up service's `CONTRACT.md`. Every call in that file works as it did. Only
what is new is here. Anything this file does not state is yours to decide, or to ask about.

## Rooms and bunkmates

A "room" is a named space with a number of beds. Names are unique within a trip.

| Call | Who | Body | Reply |
|---|---|---|---|
| `PUT /trips/{id}/rooms` | organiser | `{"rooms": [{"name", "beds"}]}` | 200 |
| `POST /trips/{id}/bunkmates` | member | `{"with": ["email", ...]}` | 200 |
| `GET /trips/{id}/cabins` | anyone logged in | | 200, see below |

- `PUT .../rooms` replaces the trip's rooms with the list sent.
- `GET .../cabins` asked by an organiser: `{"rooms": [{"name", "beds", "occupants":
  [{"member_id", "name"}]}]}`.
- `GET .../cabins` asked by a member: `{"room": "name" or null, "mates": [{"name"}]}`.
- A refusal is a 4xx status with a JSON body, as everywhere else.

## Mail

Mails about rooms are written like any other mail. Their `kind` is for you to choose. A mail about
someone's room is addressed to that person and its body names the room. Mail is sent as soon as the event happens.

Anything else a person would need (fields, settings, other calls) the person will give in passing
when you ask about the decision it belongs to.
