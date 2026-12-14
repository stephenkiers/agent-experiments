# Decision record: trip sign-up

**Draft for the experimenter to edit. Never shown to an agent under test, except in the ceiling arm.**

32 decisions: 26 that a build can only match by finding out or by luck, and 6 defaults as a control.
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

The rest (12 of 26) are the assistant's. The experimenter strikes or rewrites any decision that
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
| E2 | Shown as the first word of the name and the first letter of the last word ("Mary O."); a one-word name is shown whole. A waiting member sees their own position and how many are waiting. |
| E3 | Requests for addresses that are not members are counted too. |
| E4 | The rule tested is: never more bookings than places, and waiting order follows arrival with no gaps or repeats. |
| E6 | `message` has at least four words, ends with a full stop, and has no `snake_case` word. |
| S2 | The login-link decisions (A2, E1, E3) are tested only with link login. |
| S4 | "Everything" includes the organiser log and the failed mail. |

## Candidate decisions from the expert read

Not in the record yet. Each goes in only if the experimenter says they would want it. Source is kept
so results can be split by where a decision came from.

| Id | Raised by | Situation | Proposed decision | Asked how |
|---|---|---|---|---|
| C1 | clean code, domain, contracts | A waiting member drops out and signs up again. | They go to the back. | case |
| C2 | business, domain, fragility | In the last 24 hours nobody accepts the freed place. | The offer stays open until the trip starts. With 6 hours to go and a place still empty, the organiser is emailed. | case |
| C3 | clean code | A place is already free, with people waiting, when the clock comes inside 24 hours. | The "first to accept" mail goes out then. | case |
| C4 | split: clean code and business say send; fragility and contracts say none | A member gets a place after the reminder time has passed. | Open: send the reminder at once, or send none. | case |
| C5 | clean code, fragility, contracts | The server restarts, or the clock jumps past the reminder time. | Each reminder is sent exactly once. | case |
| C6 | clean code | The config is broken, the time zone is unknown, or the import file is bad. | Refuse to start, with a plain message. Never fall back silently. | case |
| C7 | fragility, business, domain | "Ann@x.com" and "ann@x.com"; two members with one address. | Addresses are compared ignoring case and spaces. A second member with the same address is refused. | case |
| C8 | domain, clean code | Six organisers; A5 says "the trip's organiser". | Each trip names one organiser for replies. Any organiser may act on any trip. If that organiser is removed, replies go to a club contact in the config. | plain |
| C9 | fragility | An organiser raises the places with people waiting. | They move up by the normal rules, with mail. | case |
| C10 | business, domain, contracts | "A member can see where they stand." | A member reading a trip sees their own state: going, waiting with a live position, offered, or none. | plain |
| C11 | contracts | A member adds a guest after signing up and the trip is full. | Refused with a plain message. A guest never waits alone. | case |
| C12 | business | A member drops out after the trip has started. | It succeeds and changes nothing. | case |
| C13 | clean code, fragility, contracts | Someone accepts an offer who is not waiting, or after the place has gone. | A plain refusal. A repeat accept by the winner succeeds. | case |

## What the tests cannot see

All five agreed. From outside, a test can see: repeats that do no harm, nothing lost on a kill, no
double booking, order kept, the swap points working, settings and wording taking effect, the export
coming back whole. It cannot see: whether the rules are kept apart from HTTP and storage, whether
the names in the code are the club's words, small functions, or whether the next volunteer could
maintain it. Those need someone to read the code.
