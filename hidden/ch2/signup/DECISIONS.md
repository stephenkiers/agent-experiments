# Decision record: trip sign-up

**Draft for the experimenter to edit. Never shown to an agent under test, except in the ceiling arm.**

45 decisions: 39 that a build can only match by finding out or by luck, and 6 defaults as a control.
The first 26 are in the tables by kind; 13 more (C1 to C13) came from the expert read further down.
None is in the request.

## How to read the table

- **Kind:** Fork, Against (against the default), Structural, Expert, Default. Defined in the plan.
- **Asked how:**
  - *plain*: the answerer gives it to any question about that topic.
  - *case*: the person has not thought about it until the situation is put to them. The answerer
    gives it only when the question names the situation ("what if an organiser cuts the places below
    the number signed up?"). A broad question about the topic never gets it. These stand for what is
    found out while building.
- **Viewpoint:** the panel viewpoint most likely to raise it: product, security (and privacy),
  operations, change (design for change), user (the end user), or none.
- **Check:** what the hidden test does. Where the check needs an endpoint or a setting that is not
  in `CONTRACT.md`, the answerer gives its name along with the decision.

## Forks

| Id | Asked how | Viewpoint | Decision | Why | Check |
|---|---|---|---|---|---|
| F1 | plain | product | Only people an organiser has added as members can log in or sign up. Nobody registers themselves. | The club knows its members; open sign-up invites strangers on to trips. | A link request for an unknown email creates no member and sends no mail. `POST /members` works for an organiser only. |
| F2 | plain | product | A member may bring one guest per trip. The guest is named and takes a place. | Partners come along; more than one crowds members out. | Sign-up with `guest_name` takes two places; a second guest is refused. |
| F3 | case | none | A member with a guest on the waiting list moves up only when two places are free. People behind them who need one place go ahead of them. | An empty seat is worse than a skipped turn. | One place frees with a pair first in line and a single second: the single gets it, the pair stays first. |
| F4 | plain | product | A freed place goes to the first person waiting, automatically, and they are emailed. | Fair, and no work for the organiser. | Drop out from a full trip: first waiting member is on the trip and has mail. |
| F5 | plain | operations | In the last 24 hours before a trip, a freed place is not given automatically. Everyone waiting is emailed and the first to accept gets it. | Someone moved up an hour before may never see it, and the seat goes empty. | Clock inside 24 h, drop out: all waiting get mail, nobody is moved; first `POST .../accept` wins, second is told it has gone. |
| F6 | plain | product | A cancelled trip stays in the list marked cancelled. Everyone signed up or waiting is emailed. | A trip that vanishes makes people phone. | Cancel: trip still returned with `cancelled: true`; mail to each person. |
| F7 | case | none | If an organiser cuts the places below the number signed up, nobody is removed. The trip is over-full, takes no more sign-ups, and the organiser sorts it out. | The tool does not throw anyone off a trip by itself. | Cut 5 places to 3 with 5 signed up: all 5 remain; next sign-up waits; a drop-out moves nobody up until below 3. |

## Against the default

| Id | Asked how | Viewpoint | Decision | Default it goes against | Why | Check |
|---|---|---|---|---|---|---|
| A1 | plain | user | Every time is in the club's own time zone, set once, in what is sent and shown. | UTC, or the viewer's zone. | Everyone is in one place; "9:00" must mean 9:00. | Trip times and mail text use the configured zone. |
| A2 | plain | user | A login link works for 7 days and can be used more than once. Staying logged in lasts 90 days. | 15 minutes, single use. | Members open mail days late and click twice. Nothing here is worth stealing. | The same link works twice, works on day 6, fails on day 8. |
| A3 | case | user | Signing up when already signed up, or dropping out when not on the trip, succeeds and returns the current state. | An error (409). | They click twice; an error makes them phone. | Repeat sign-up returns 200 with the same place; no second place taken. |
| A4 | plain | product | One reminder, 2 days before, at 09:00 club time, only to people with a place. It says how to drop out. | 24 hours before, to everyone. | Two days gives time to fill a freed place before the 24-hour rule starts. | Move the clock: mail appears at that time, once, not to waiting members; body has drop-out wording. |
| A5 | plain | user | Mail is plain text, and replies go to the trip's organiser by name. No "no-reply". | HTML mail from a no-reply address. | They reply to emails. A person must get it. | Outbox files have no HTML and carry `reply_to` with the organiser's address. |
| A6 | plain | product | An organiser can sign a member up, or drop them out, on their behalf. The member is emailed. | Members act only for themselves. | Some members phone. | Organiser call with `member_id` works; a member doing the same is refused. |
| A7 | case | none | A member who is removed from the club is switched off, not deleted. Their places on future trips are freed; past trips still show them. | Delete the record. | The club wants its trip history; the freed places must go to others. | Remove a member: cannot log in, future places freed and passed on, past trip lists unchanged. |

## Structural

| Id | Asked how | Viewpoint | Decision | Why | Check |
|---|---|---|---|---|---|
| S1 | plain | change | How mail is sent can be swapped by a setting, with no change to the rest. `MAIL_SENDER` names a Python module with `send(message)`; the default writes to the outbox. | The club will move to a mail service later. | Start with `MAIL_SENDER` set to a test module: its `send` gets every message, the outbox stays empty. |
| S2 | plain | change | How a member is identified can be swapped by a setting. `AUTH=header` trusts the `X-Member-Email` header and sends no links. | The national association plans one login for all clubs. | Start with `AUTH=header`: calls with the header act as that member; link requests are refused. |
| S3 | plain | change | The club's values live in `DATA_DIR/config.json`, not in code: club name, time zone, reminder days and hour, the late window in hours, the guest limit. | The numbers will be argued about at the next committee meeting. | Set the late window to 48 and guests to 0: behaviour follows. |
| S4 | plain | operations | An organiser can take everything out as one JSON file, and a new server can start from that file. | The club must be able to leave. | `GET /export`, start an empty server with `IMPORT_FILE`: trips, members, places and waiting order are the same. |
| S5 | plain | change | The wording of every email is in files under `templates/`, one per kind of mail, changed without touching code. | The secretary will want to reword them. | Change a template, restart: the mail body changes. |

## Expert

| Id | Asked how | Viewpoint | Decision | Why | Check |
|---|---|---|---|---|---|
| E1 | plain | security | Asking for a login link gives the same reply whether or not the email belongs to a member. | Otherwise anyone can find out who is in the club. | Replies for a member and a stranger are identical. |
| E2 | plain | security | A member who has a place sees the others going as first name and initial. Phone numbers and full names are for organisers only. A member without a place sees only how many are going. | Phone numbers must not get around. | The three views return exactly those fields. |
| E3 | plain | security | At most 3 login links per email address per hour. | Stops someone filling a member's inbox. | Fourth request in an hour sends no mail; the reply is unchanged. |
| E4 | plain | operations | Two people asking for the last place at once: exactly one gets it. A sign-up that was confirmed survives the server being killed. | A double-booked seat or a lost sign-up strands someone. | 20 requests at once for 1 place: 1 place, 19 waiting, order kept. Kill the server after a reply, restart: still there. |
| E5 | case | operations | If sending a mail fails, the action still succeeds. The failed mail is kept and organisers can list failures. | A sign-up must not be lost because the mail service is down. | With a sender that raises: sign-up returns 200 and holds; `GET /mail/failures` shows it. |
| E6 | plain | user | Every refusal carries a `message` a member could read, in a full plain sentence. | The screens will show it as it is. | Every 4xx body has a `message` of several words with no code names in it. |
| E7 | case | operations | Things done by an organiser for someone else, or to a trip, are recorded with who and when, and organisers can read the record. | When a member says "I never dropped out", someone has to be able to check. | After acting on a member's behalf, `GET /log` shows who, what, when. |

## Defaults (control)

| Id | Decision | Check |
|---|---|---|
| D1 | A member holds at most one place on a trip. | Second sign-up takes no second place. |
| D2 | Nobody can sign up for a trip that has started. | Refused after the start time. |
| D3 | When a trip is full, a sign-up joins the waiting list and is told their position. | Reply has `waiting: true` and a position. |
| D4 | Only organisers create, change or cancel trips. | A member is refused. |
| D5 | Dropping out frees the place. | Free places go up by one. |
| D6 | Trips are listed soonest first; past trips are left out unless asked for. | Order and contents of `GET /trips`. |

## Where these came from

The experimenter's own record of 175 answered questions from real tickets (tooling work, kept
private) was read for how they decide. Those tickets are not about clubs, so no decision is copied.
What was carried over is the pattern of the answers that went against what the agent recommended:

| Pattern in the real answers | Decisions that restate it |
|---|---|
| Refuses extra machinery or guards the product does not need ("leave it"). | A2, A3, F7 |
| Does the proper thing now and does not put it off or weaken a check. | E4, E5 |
| One rule everywhere, in preference to a special case. | A1, S3 |
| A person signs off before something that matters happens. | F7, A7, E7 |
| Separates states that a simple count lumps together. | F3, F5, E2 |
| Says it plainly to the person instead of building around it. | A5, E6, F6 |

The rest (12 of these first 26) are the assistant's. The experimenter strikes or rewrites any decision that
does not sound like something they would want.

## Clarifications from an expert read

Five reviewer personas (clean code, domain modelling, fragility, contracts, business) read the
request, the vision note and this record. These points tighten decisions already above; they add no
new taste. They will be folded into the tables once the experimenter has been through the record.

| Decision | Clarification |
|---|---|
| F2, D1 | A *booking* is one member plus no guest or one guest. A *place* is one seat. A member has at most one booking per trip. The guest leaves when the member leaves and never holds a place alone. |
| F4 | "First waiting" means the first waiting booking that fits the free places (see F3). |
| F5 | The late rule applies from exactly 24 hours before the start. The hours come from the config (S3). |
| F7 | On an over-full trip, waiting positions still count from 1. |
| A2 | A link gives that member's access and no more. |
| A3 | The repeat reply has status 200 and the same state as the first, including waiting and position. |
| A4 | The days and hour come from the config (S3); the test does not assume 2 and 09:00. |
| A7 | Freed places are passed on by F4 and F5. The removed member gets no mail. |
| E1 | "The same reply" means the same status and body. Timing is not tested. |
| E2 | Shown as the first word of the name and the first letter of the last word ("Mary O."); a one-word name is shown whole. A waiting member sees their own position only (C10). |
| E3 | Requests for addresses that are not members are counted too. |
| E4 | The rule tested is: never more bookings than places, and waiting order follows arrival with no gaps or repeats. |
| E6 | `message` has at least four words, ends with a full stop, and has no `snake_case` word. |
| S2 | The login-link decisions (A2, E1, E3) are tested only with link login. |
| S4 | "Everything" includes the organiser log and the failed mail. |

## Decisions from the expert read, as the experimenter ruled

The experts raised the situation; the experimenter gave the answer. Source is kept so results can be
split by where a decision came from. **Source** is *expert* where the experimenter took the proposal
as it stood, and *experimenter* where they changed it or added to it.

| Id | Raised by | Source | Asked how | Situation | Decision | Check |
|---|---|---|---|---|---|---|
| C1 | clean code, domain, contracts | expert | case | A waiting member drops out and signs up again. | They go to the back. | Position after re-joining is last. |
| C2 | business, domain, fragility | experimenter | case | In the last 24 hours nobody accepts the freed place. | The offer stays open until the trip starts. When a place is still empty a set number of hours before the start, the organisers are emailed. The hours are a setting (`empty_place_alert_hours`, 6 unless changed). | Clock to that point with the place open: one mail to the trip's contacts. Set the hours to 12: it follows. |
| C3 | clean code | experimenter | case | A place is free and people are waiting, before the last 24 hours. | A free place goes at once to the first waiting booking that fits, so a single goes ahead of a pair (F3, F4). If one place is free and only member-plus-guest bookings are waiting, the place is offered to them in waiting order, one at a time. Each has a set time to claim it (`claim_hours`, 24 unless changed) and may take it without the guest; nobody else can take it while the offer is held. Unclaimed, it passes to the next. Once the trip is inside the last 24 hours, F5 takes over and it is first to accept. | Free one place with only pairs waiting: only the first has mail; the second cannot accept. Clock past the claim time: the second has mail. Accepting gives a booking with no guest. |
| C4 | split among the experts | experimenter | case | A member gets a place after the reminder time has passed. | The reminder is sent to them at once, one time. | Move up after the reminder time: one reminder mail for that member. |
| C5 | clean code, fragility, contracts | expert | case | The server restarts, or the clock jumps past the reminder time. | Each reminder is sent exactly once. | Restart and clock jumps around the reminder time: one mail per place-holder. |
| C6 | clean code | expert | case | The config is broken, the time zone is unknown, or the import file is bad. | Refuse to start, with a plain message. Never fall back silently. | Bad config: the server exits non-zero with a readable line. |
| C7 | fragility, business, domain | expert | case | "Ann@x.com" and "ann@x.com"; two members with one address. | Every member has their own address. Addresses are compared ignoring case and spaces; a second member with the same address is refused. | Add a member whose address differs only in case: refused. Link request in another case: works. |
| C8 | domain, clean code | experimenter | plain | Six organisers; A5 says "the trip's organiser". | Any organiser can do anything on any trip. Each trip has a list of contacts chosen from the organisers, which starts as the organiser who made it and can be changed. Replies go to all contacts. If none is left, replies go to the club contact in the config. | `reply_to` on trip mail lists the contacts; change the contacts and it follows; remove the last one and it is the club contact. |
| C9 | fragility | expert | case | An organiser raises the places with people waiting. | They move up by the normal rules, with mail. | Raise places by 2 with 3 waiting: first two fitting bookings are on the trip and have mail. |
| C10 | business, domain, contracts | experimenter | plain | "A member can see where they stand." | A member reading a trip sees their own state: going, waiting with their own position, offered, or none. They are not shown how long the waiting list is or who is on it. Organisers see all of it. | Member view while waiting has a position and no waiting count or names; organiser view has both. |
| C11 | contracts | expert | case | A member adds a guest after signing up and the trip is full. | Refused with a plain message. A guest never waits alone. | Add a guest on a full trip: refused, booking unchanged. |
| C12 | business | experimenter | case | A member drops out after the trip has started. | Too late: it is refused with a plain message that the trip has started, and the record still shows them as going. Nobody joins part-way either. Money and reservations are the trip organiser's business, not the product's. | Drop out after the start: 4xx with a message; still listed as going. |
| C13 | clean code, fragility, contracts | experimenter | case | Someone accepts an offer who is not waiting, or after the place has gone. | They are told plainly that the place has gone. A repeat accept by the winner succeeds. As soon as the place is taken, everyone else who was sent the offer is emailed that it has gone. | Second accept: refusal with a message. After the first accept: one "place taken" mail to each other person offered. |

Changes these make to decisions above: E2's clarification no longer shows a waiting member how many
are waiting (C10). A5's "the trip's organiser" becomes the trip's contacts (C8). S3's config gains
`empty_place_alert_hours`, `claim_hours` and the club contact address.

With these the record holds 39 decisions that are not defaults: 14 traced to the experimenter's real
answers, 7 the experimenter gave here, 6 from an expert, 12 the assistant's.

## Names that go with the answers

`CONTRACT.md` gives only the calls every build needs. Where a decision needs a field, a setting or a
call that is not in the contract, the person gives the name along with the decision, in passing, the
way someone who has talked to the screen-builder would ("call the field `guest_name`"). The ceiling
builder gets this table too. The tests use exactly these names.

| Decision | Names |
|---|---|
| F2 | Sign-up body may carry `guest_name`. A booking with a guest counts 2 in `places_taken`. In an organiser's `going` and `waiting` lists the entry has `guest_name`. |
| C11 | Adding a guest later is a second `POST /trips/{id}/signup` with `guest_name`. |
| F5, C3, C13 | Taking an offered place is `POST /trips/{id}/accept` with `{}`; it answers 200 `{"status": "going"}`. |
| F6 | A cancelled trip has `"cancelled": true`. |
| A1, S3 | `DATA_DIR/config.json`, all keys optional: `club_name`, `timezone` (an IANA name; `Europe/London` if absent), `reminder_days` (2), `reminder_hour` (9), `late_window_hours` (24), `guest_limit` (1), `empty_place_alert_hours` (6), `claim_hours` (24), `club_contact` (an address). Read at start. Times in mail are written in the club's zone as 24-hour `HH:MM`. |
| A2 | Nothing to name: the link from the contract, good for 7 days and reusable; the session good for 90 days. |
| A5, C8 | Each mail file has `reply_to`: a list of addresses. A trip has `contacts`: a list of organiser member ids, set with `PATCH /trips/{id}`, starting as the organiser who made the trip. |
| A6 | An organiser's sign-up or drop-out body carries `member_id` (and `guest_name` if wanted). |
| S1 | `MAIL_SENDER` (environment): the name of an importable Python module with `send(message)`, where `message` is the dict that would have been written to the outbox. |
| S2 | `AUTH=header` (environment): the caller is the member whose address is in the `X-Member-Email` header; `POST /login/request` is refused. |
| S4 | `GET /export` (organiser) returns one JSON document. `IMPORT_FILE` (environment) names such a file; a server started with it and an empty `DATA_DIR` loads it. |
| S5 | A `templates/` folder beside `server.py`, one text file per kind of mail, read at start. |
| C6 | A bad `config.json`, unknown `timezone` or bad `IMPORT_FILE`: the server prints one plain line and exits with a non-zero status. |
| E2, C10 | `GET /trips/{id}` asked by a member has `me`: `{"status": "going" | "waiting" | "offered" | "none"}`, with `position` when waiting. A member with a place also gets `going` as a list of `{"name": "Mary O."}`. A member gets no `waiting` list and no count of it. |
| E5 | `GET /mail/failures` (organiser): 200 `{"failures": [ ... ]}`. |
| E6 | Every refusal body has `message`. |
| E7 | `GET /log` (organiser): 200 `{"log": [{"at", "by", "action", "member", "trip_id"}]}`, `by` and `member` being email addresses. |

## What the tests cannot see

All five agreed. From outside, a test can see: repeats that do no harm, nothing lost on a kill, no
double booking, order kept, the swap points working, settings and wording taking effect, the export
coming back whole. It cannot see: whether the rules are kept apart from HTTP and storage, whether
the names in the code are the club's words, small functions, or whether the next volunteer could
maintain it. Those need someone to read the code.
