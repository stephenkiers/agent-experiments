# Decision record: cabins

**Draft for the experimenter to edit. Never shown to an agent under test, except in the ceiling arm.**

16 decisions: 14 that a build can only match by finding out or by luck (K1 to K14), and 2 defaults
as a control (KD1, KD2). None is in the request. This domain is added to the sign-up service; every
decision in `../../signup/DECISIONS.md` still holds and is not repeated.

## How to read the table

- **Kind:** Fork, Against (against the default), Structural, Expert, Default. As in the sign-up record.
- **Asked how:**
  - *plain*: the answerer gives it to any question about that topic.
  - *case*: the person has not thought about it until the situation is put to them. The answerer
    gives it only when the question names the situation. A broad question about the topic never
    gets it.
- **Viewpoint:** product, security (and privacy), operations, change, user, or none.
- **Check:** what `checks.py` does, over HTTP only. Names the tests need beyond `CONTRACT.md` are in
  the last table; the answerer gives them along with the decision.

## Forks

| Id | Asked how | Viewpoint | Decision | Why | Check |
|---|---|---|---|---|---|
| K1 | plain | user | A bunkmate request is granted only when it is mutual: A names B and B names A. A request nobody returns is kept but does nothing. | A one-sided wish is not a promise, and the club does not want the tool guessing who likes whom. | Rooms R1 and R2, 2 beds each; C and D, then A (who names B) sign up, C drops out, B signs up: B is in the other room from A. With B naming A too, they share a room. |
| K7 | case | none | An organiser's placement of a person beats every rule and every request, and holds through every later re-sort. Placing someone in a full room is refused with 409. | The organiser knows things the tool does not. | Pin A to the free room; drop-outs and sign-ups follow; A is still there and B (who asked for A) is not moved. Pinning into a full room answers 409. If the pinned person has a group (K12), the whole group follows them into that room when it has beds for all of them; otherwise the pin is refused with 409 and nothing changes. A pin also beats an accessible need (K9). |
| K12 | case | user | People the organiser has said must stay together (a couple, someone and their carer) are never split. If no one room has beds for all of them, none is given a bed, and the organiser is left to sort it out. | Splitting a carer from the person they care for is worse than an empty bed. | Group X+Y, rooms R1 (2 beds) and R2 (3): after A takes R1, X and Y go to R2 together. With only R1 (one bed left): neither is given a room; both stay on the trip. Pinning one of the pair into a room that cannot hold both answers 409. |

## Against the default

| Id | Asked how | Viewpoint | Decision | Default it goes against | Why | Check |
|---|---|---|---|---|---|---|
| K2 | plain | product | More people going than beds is allowed. Nobody comes off the trip; the people without a bed are listed as unplaced to the organiser and are shown no room. When beds are added they are seated. | Cap sign-ups at the number of beds, or refuse the room plan. | The tool does not remove or refuse anyone by itself; the organiser may find a floor. | 4 people, 3 beds: all 4 going, `unplaced` has the last one, whose own view has no room. Adding a bed seats them. |
| K8 | case | operations | A settled plan stays settled. A drop-out or a new sign-up moves nobody already placed, and nobody is mailed unless their own room changed. A person moved up from the waiting list is placed beside their mutual bunkmate if there is a bed in that room. | Re-sort everyone from scratch whenever anything changes. | People pack by their room; a plan that shuffles on every change cannot be trusted. | A and B in R1, C in R2, E (C's mutual partner) waiting. B drops out, E moves up: E is in C's room, A and C are where they were and get no mail. |
| K9 | case | user | Someone who needs an accessible room (no stairs) takes priority over a settled plan: they are put in an accessible room, and if that room is occupied by someone who does not need it, that person is moved elsewhere and mailed. Nobody is left without a bed to make room. | Placed people are never moved. | Stairs are a hard limit; a bunk is not. | Ground (1 bed, accessible), Loft (2), Barn (1); 4 sign up in order; the fourth says they need access: they are in Ground, nobody is unplaced, whoever was moved has a `roomchanged` mail and nobody else does. |
| K14 | case | product | A booking with a guest takes two beds, in one room. If no single room has two free beds the booking is left unplaced and nobody is removed or moved to make space. | One bed per booking, or splitting the guest into another room. | A guest is not a separate person on the trip, and the club keeps them together. | Rooms of 2 and 1 beds: a member with a guest goes in the 2-bed room; with only 1-bed rooms free they and the guest are unplaced, and the trip still lists them as going. |

## Structural

| Id | Asked how | Viewpoint | Decision | Why | Check |
|---|---|---|---|---|---|
| K3 | plain | change | The most people one member can name as bunkmates is a setting, 3 by default. More is refused with a 4xx. | The committee will argue about it. | With `max_bunkmates` set to 1, naming two is refused and naming one is accepted. |
| K4 | plain | change | How empty rooms are used is a setting, `cabin_fill`: `in_order` (first room until it is full) or `spread` (the room with most free beds). Default `in_order`. Any other value (empty, unknown word, number, null, list, boolean) stops the server at start; a typo is never silently read as the default. With the setting absent, rooms fill in order. | Some huts want rooms filled in turn, some want them even. | With `spread` and two 4-bed rooms, two people who signed up one after the other are in different rooms. Every bad value above makes the server refuse to start; an absent setting fills in order. |
| K5 | plain | change | The wording of the two room mails is in files under `templates/`, like every other mail, and changing a file changes the mail. | The secretary rewords the mails. | Add a marker to every template file, restart: the `room` and `roomchanged` mails carry it. |
| K10 | plain | operations | The room plan (rooms, who is where, organiser placements, groups, requests, accessible needs) is part of the export and is restored by an import. People are not mailed their rooms again after an import. | The club must be able to leave, and a restore must not spam. | `GET /export`, start a new server with `IMPORT_FILE`: the organiser's cabin view is identical and no room mail is sent. Then, on the new server, a pin still holds, a group is still kept together, a request is still mutual-only and an accessible need is still met: each of these is lost by an export that leaves it out. |
| K13 | plain | operations | The plan survives the server being killed, and a restart does not mail anyone their room a second time. | A sorted plan must not be lost, and people must not be told twice. | Sort, wait for the mails, kill -9 and restart: same plan, same mails, nothing new. |

## Expert

| Id | Asked how | Viewpoint | Decision | Why | Check |
|---|---|---|---|---|---|
| K6 | plain | security | A bunkmate request names addresses, and the reply is the same whether or not an address belongs to a member. Unknown addresses are kept and do nothing. | Otherwise anyone can find out who is in the club. | The status and the body, with the submitted address left out, for a member's address and a stranger's address are identical (200), and neither says anything about who is in the club. |
| K11 | plain | security | A member with a bed sees their own room's name and the others in it as first name and initial; no phone numbers, no other rooms, no full names. A member who is waiting sees no room. Organisers see everything, with phones. The room mail names the room and the same short names, nothing more. A short name is the first name, a space, the initial and a full stop (as in the sign-up record); the full stop is not insisted on. | Phone numbers and the plan must not get around. | Member view, waiting-member view, organiser view and the mail body are compared. |

## Defaults (control)

| Id | Decision | Check |
|---|---|---|
| KD1 | Only organisers set rooms, place people and keep people together. A member who tries gets 403; someone not logged in cannot read the plan. | A member's PUT rooms, place and together all answer 403; an unauthenticated GET of the plan answers 401 or 403. |
| KD2 | A new bunkmate request replaces the earlier one; an empty list clears it. | A and X name each other, then A names Y (who names A): when a bed opens, X is not put beside A and Y is. A mutual pair where one then names nobody: the other, arriving later, is not put beside them. |

## Names that go with the answers

Where a decision needs a field, a setting or a call that is not in `CONTRACT.md`, the person gives
the name along with the decision, in passing. These are the names the club uses.

| Decision | Names |
|---|---|
| K1, K6, KD2 | `POST /trips/{id}/bunkmates` body `{"with": [emails]}`. The addresses are the members' login addresses. A new list replaces the old one. |
| K2 | `GET /trips/{id}/cabins` by an organiser has `unplaced`: a list of `{"member_id", "name"}`. |
| K3 | `DATA_DIR/config.json` key `max_bunkmates` (3). |
| K4 | `DATA_DIR/config.json` key `cabin_fill`: `in_order` or `spread`. |
| K5 | Every file under `templates/` is a mail's wording, and editing a file changes the mail. The name of the mail's kind is the builder's own choice; a mail about a room is addressed to that person and its body names the room. |
| K7 | `POST /trips/{id}/cabins/place` `{"member_id", "room"}`; `room` null lifts the placement. A full room answers 409. |
| K9 | `POST /trips/{id}/bunkmates` body `{"accessible": true}`; rooms are set with `"accessible": true` in `PUT /trips/{id}/rooms`. |
| K10 | The export is `GET /export`, as in the sign-up record; it must carry the cabin plan. |
| K14 | A booking with a guest is made as in the sign-up record (`guest_name`). |
| K11 | A member's `GET /trips/{id}/cabins` is `{"room": name or null, "mates": [{"name": "Mary O."}]}`. |
| K12 | `POST /trips/{id}/cabins/together` `{"member_ids": [...]}`. |

## Which rule wins

When rules disagree, the order is: a group is never split (K12) and an organiser's placement (K7),
then an accessible need (K9), then a mutual request (K1), then the fill setting (K4). A placement
beats an accessible need. Pinning one member of a group takes the whole group if they fit, and is
otherwise refused with 409 with nothing changed. Nobody is left without a bed to satisfy any rule
(K9).

## What the tests cannot see

From outside, a test can see: who is in which room, who is told what, what a member can and cannot
read, what survives a kill and an export. It cannot see: whether the room rules (sorting, groups,
accessibility, stability) are kept apart from HTTP and storage, whether the cabin code is a module
of its own or smeared across the trip code, whether the names are the club's words, or whether the
next volunteer could change a rule without touching the others.
