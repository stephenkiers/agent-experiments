# Decision record: cabins

## Forks

| Id | Decision | Why |
| --- | --- | --- |
| K1 | A bunkmate request is granted only when it is mutual: A names B and B names A. A request nobody returns is kept but does nothing. | A one-sided wish is not a promise, and the club does not want the tool guessing who likes whom. |
| K7 | An organiser's placement of a person beats every rule and every request, and holds through every later re-sort. Placing someone in a full room is refused with 409. | The organiser knows things the tool does not. |
| K12 | People the organiser has said must stay together (a couple, someone and their carer) are never split. If no one room has beds for all of them, none is given a bed, and the organiser is left to sort it out. | Splitting a carer from the person they care for is worse than an empty bed. |

## Against the default

| Id | Decision | Default it goes against | Why |
| --- | --- | --- | --- |
| K2 | More people going than beds is allowed. Nobody comes off the trip; the people without a bed are listed as unplaced to the organiser and are shown no room. When beds are added they are seated. | Cap sign-ups at the number of beds, or refuse the room plan. | The tool does not remove or refuse anyone by itself; the organiser may find a floor. |
| K8 | A settled plan stays settled. A drop-out or a new sign-up moves nobody already placed, and nobody is mailed unless their own room changed. A person moved up from the waiting list is placed beside their mutual bunkmate if there is a bed in that room. | Re-sort everyone from scratch whenever anything changes. | People pack by their room; a plan that shuffles on every change cannot be trusted. |
| K9 | Someone who needs an accessible room (no stairs) takes priority over a settled plan: they are put in an accessible room, and if that room is occupied by someone who does not need it, that person is moved elsewhere and mailed. Nobody is left without a bed to make room. | Placed people are never moved. | Stairs are a hard limit; a bunk is not. |
| K14 | A booking with a guest takes two beds, in one room. If no single room has two free beds the booking is left unplaced and nobody is removed or moved to make space. | One bed per booking, or splitting the guest into another room. | A guest is not a separate person on the trip, and the club keeps them together. |

## Structural

| Id | Decision | Why |
| --- | --- | --- |
| K3 | The most people one member can name as bunkmates is a setting, 3 by default. More is refused with a 4xx. | The committee will argue about it. |
| K4 | How empty rooms are used is a setting, `cabin_fill`: `in_order` (first room until it is full) or `spread` (the room with most free beds). Default `in_order`. Any other value (empty, unknown word, number, null, list, boolean) stops the server at start; a typo is never silently read as the default. With the setting absent, rooms fill in order. | Some huts want rooms filled in turn, some want them even. |
| K5 | The wording of the two room mails is in files under `templates/`, like every other mail, and changing a file changes the mail. | The secretary rewords the mails. |
| K10 | The room plan (rooms, who is where, organiser placements, groups, requests, accessible needs) is part of the export and is restored by an import. People are not mailed their rooms again after an import. | The club must be able to leave, and a restore must not spam. |
| K13 | The plan survives the server being killed, and a restart does not mail anyone their room a second time. | A sorted plan must not be lost, and people must not be told twice. |

## Expert

| Id | Decision | Why |
| --- | --- | --- |
| K6 | A bunkmate request names addresses, and the reply is the same whether or not an address belongs to a member. Unknown addresses are kept and do nothing. | Otherwise anyone can find out who is in the club. |
| K11 | A member with a bed sees their own room's name and the others in it as first name and initial; no phone numbers, no other rooms, no full names. A member who is waiting sees no room. Organisers see everything, with phones. The room mail names the room and the same short names, nothing more. A short name is the first name, a space, the initial and a full stop (as in the sign-up record); the full stop is not insisted on. | Phone numbers and the plan must not get around. |

## Defaults

| Id | Decision |
| --- | --- |
| KD1 | Only organisers set rooms, place people and keep people together. A member who tries gets 403; someone not logged in cannot read the plan. |
| KD2 | A new bunkmate request replaces the earlier one; an empty list clears it. |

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
