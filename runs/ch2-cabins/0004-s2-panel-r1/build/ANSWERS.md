# Questions put to the client, and the client's answers

**Q1.** Are there rules the sorting must never break, as opposed to wishes it just tries to meet (such as single-sex rooms or under-18s only with family)? Which do you need from the start, which might you add after the first few trips, and what information would the service hold to apply them?

**A.** The one I care about most is that two people who name each other share a room. A one-sided wish is kept but promises nothing, because the club doesn't want the service guessing who likes whom. Single-sex rooms and under-18s haven't come up. Ask me about specifics.

**Q2.** Should a bunkmate request count only if both people name each other, or is a one-sided request enough to try to put them together?

**A.** Only when both name each other. A request nobody returns is kept but does nothing; one person asking is not a deal. Members send it as `POST /trips/{id}/bunkmates` with `{"with": [emails]}`.

**Q3.** When should rooms be decided and members told: continuously as people sign up, once at a set time before the trip (how long before, and can that differ per trip), or when you press a button?

**A.** I haven't thought about that. Your call.

**Q4.** After members have been told, if someone drops out or joins from the waiting list, should everyone else stay put with only the necessary people moved, or may the whole trip be re-sorted?

**A.** Everyone else stays put, and nobody is mailed unless their own room changed, because people pack by their room. Someone moving up from the waiting list goes beside their mutual bunkmate if there's a bed in that room.

**Q5.** Should you see the plan and be able to change or approve it before any mail goes to members, or should it be sent automatically?

**A.** I haven't thought about that. Your call.

**Q6.** If there are more people going than beds, should the number of beds limit sign-ups, or should some people be left without a room? If someone is left without one, should only you be told, or the member too?

**A.** Don't cap sign-ups. Nobody comes off the trip; the ones without a bed are listed to the organiser as `unplaced` in the cabins view, and when beds are added they get one. The member just sees no room in their own view.

**Q7.** When you place someone by hand, should that stay fixed through any later automatic sorting, even if it goes against their requests or a 'not with' choice?

**A.** Yes. The organiser's placement beats every rule and every request and holds through every later re-sort, because the organiser knows things the service doesn't. It's `POST /trips/{id}/cabins/place` with `{"member_id", "room"}`, and `room` null lifts it.

**Q8.** How do you want to step in: move one person, swap two, pin people to rooms (before or after sorting), redo the whole sort, or replace the whole plan?

**A.** Pinning a person to a room is the one I want. It holds through any later sort, and a pin into a full room is refused with 409. It's `POST /trips/{id}/cabins/place`. I haven't thought about the other ways.

**Q9.** Should members be able to say privately who they must not share with, or should only you be able to set that? Who, if anyone, may see it?

**A.** I haven't thought about that. Your call.

**Q10.** If not all requests can be met, what matters most: keeping mutual pairs together, giving as many people as possible someone they named, or sign-up order?

**A.** Keeping mutual pairs together. A one-sided wish isn't a promise, so it doesn't count for anything.

**Q11.** If a group is too big for any room, or requests chain together (A wants B, B wants C), is it fine to split them as best the service can, or should they be left for you to sort out? Is there a limit on how many people one member may name?

**A.** If people the organiser has said must stay together don't fit in any one room, none of them gets a bed and the organiser sorts it out, because splitting a carer from their person is worse than an empty bed. A chain doesn't need splitting: only mutual pairs count. One member can name at most 3, set as `max_bunkmates` in `DATA_DIR/config.json`, and more is refused.

**Q12.** Do some people need a particular room or bed (such as a ground-floor room or lower bunk for health reasons, or a snorer's room), and should they or you be able to record that so the sorting respects it?

**A.** Someone who can't manage stairs goes in an accessible room, even over a settled plan. If someone who doesn't need that room is in it, they're moved elsewhere and told, but nobody is left without a bed. It's recorded as `{"accessible": true}` on `POST /trips/{id}/bunkmates`, and rooms are marked `"accessible": true` in `PUT /trips/{id}/rooms`.

**Q13.** Until when can members send, change or clear their bunkmate requests, and what should happen to one sent after rooms are announced?

**A.** I haven't thought about that. Your call.

**Q14.** When someone's room changes after they have been told, who should get a mail: just that person, or also their old and new roommates?

**A.** Just that person. Nobody is mailed unless their own room changed.

**Q15.** Should the room mail and the member's view include roommates' names or only the room, and are members happy for names to be shared? Should members have no way at all to see other rooms or who is in them?

**A.** A member sees their own room's name and the others in it as first name and initial, like "Mary O.". No phone numbers, no full names and no other rooms, and the mail says the same. The view is `{"room": name or null, "mates": [{"name": "Mary O."}]}`.

**Q16.** Should a member be told whether their request was met, and may they see who named them, or should other people's choices stay private apart from who ends up in their room?

**A.** Other people's choices stay private. A member sees their own room and who's in it, nothing else.

**Q17.** May members name anyone in the club, or only people signed up or waiting for the same trip? Would they type email addresses or pick from a list of names, and may they see that list?

**A.** They name people by their login email addresses, not from a list. The reply is the same whether or not an address belongs to a member, so nobody can find out who's in the club. They don't get to see a list of names.

**Q18.** Can a member name someone who has not signed up yet or is on the waiting list, and should that request be kept and applied if that person gets a place?

**A.** Yes, it's kept. If that person gets a place and the request is mutual, they go beside each other when there's a bed in that room.

**Q19.** If a member names an email that isn't a club member's or isn't on the trip (perhaps a typo), should it be accepted silently, or should they be told which one, keeping or refusing the rest? Telling them reveals who is in the club or going.

**A.** Accept it silently. The reply is exactly the same as for a real member, and an unknown address is kept and does nothing, because otherwise anyone can find out who's in the club.

**Q20.** When you step in, may you override the rules (such as putting more people in a room than it has beds, or ignoring wishes), or should the service refuse or warn you?

**A.** You can override every rule and every request. You can't put someone in a room that's full, though; that's refused with 409.

**Q21.** Should you be able to see each member's bunkmate requests and which ones couldn't be met, or only the resulting room plan?

**A.** Organisers see everything, phone numbers included.

**Q22.** Do you want a mail when the plan is made or changes, or when someone cannot be placed or a request cannot be met, or is seeing it in the plan enough?

**A.** I haven't thought about that. Your call.

**Q23.** Should members be mailed immediately when you move them by hand, or only after you say you are done editing?

**A.** I haven't thought about that. Your call.

**Q24.** If a room closes or loses beds after people have been told, should the service re-house the affected people automatically, or wait for you?

**A.** I haven't thought about that. Your call.

**Q25.** Should you (or a leader) take a bunk and be sorted like any other member, or have a bed or particular room held back?

**A.** I haven't thought about that. Your call.

**Q26.** Do people ever need a room to themselves, or bring a guest who isn't a member and needs a bed?

**A.** A booking with a guest takes two beds in the same room, booked as usual with `guest_name`. If no room has two free beds, they're left unplaced but still going, and nobody is moved to make space. A room to oneself I haven't thought about; your call.

**Q27.** May people on the waiting list, or members not signed up for the trip, send bunkmate requests or view the rooms?

**A.** Someone on the waiting list can name bunkmates, and it counts if they move up, but they see no room. Members not signed up I haven't thought about; your call.

**Q28.** If someone signs up very late, such as the night before or after the trip has started, should they still be placed and mailed automatically?

**A.** I haven't thought about that. Your call.

**Q29.** Are there trips already booked with people signed up that will need rooms added, and should those people be sorted and mailed as soon as you add them?

**A.** I haven't thought about that. Your call.

**Q30.** Should the service avoid leaving someone alone in a room, and should it prefer filling rooms fully or spreading people out evenly?

**A.** That's a setting, `cabin_fill` in `DATA_DIR/config.json`: `in_order` fills the first room until it's full, `spread` uses the room with most free beds. The default is `in_order`. Anything else stops the server at start, so a typo is never taken for the default. Leaving someone alone I haven't thought about.

**Q31.** Might rooms need more than a name and a number of beds, such as who may use them (women only, leaders only, ground floor) or double bunks?

**A.** Just whether a room is accessible, with no stairs, marked `"accessible": true` in `PUT /trips/{id}/rooms`. I haven't thought about the others.

**Q32.** Is it enough that only organisers can edit rooms and move people, with any organiser able to do so for any trip and each change logged with who made it?

**A.** Yes, only organisers set rooms, place people and keep people together. A member who tries gets refused, and someone not logged in can't read the plan. Any organiser for any trip, and the log, I haven't thought about.

**Q33.** Do some members rarely or never read email, so that you need a printable list of names by room to pin up or read out at the hut?

**A.** I haven't thought about that. Your call.

**Q34.** Do you want the full room plan mailed to you at a set time, such as the night before, in case there is no signal at the hut?

**A.** I haven't thought about that. Your call.

**Q35.** When the trip is over, or a member drops out or leaves the club, should their bunkmate requests be deleted or kept?

**A.** I haven't thought about that. Your call.

**Q36.** Do bunkmate wishes belong to one trip only, or should a member's preferences and needs carry over to future trips?

**A.** I haven't thought about that. Your call.

**Q37.** Might trips later run over several nights or huts, where people could be in different rooms on different nights?

**A.** I haven't thought about that. Your call.

**Q38.** Do your huts get reused, so that you would want to save a hut's room list once and apply it to later trips?

**A.** I haven't thought about that. Your call.

**Q39.** Do you expect to want to adjust the wording of the room mails yourself?

**A.** Yes, I reword them. The two room mails live in files under `templates/` like every other mail, and changing a file changes the mail.

**Q40.** Do you need phone numbers beside names in your room plan?

**A.** Yes. Organisers see everything, with phone numbers.

**Q41.** You mentioned people who must stay together, such as a carer and the person they look after: how do you want to record that (which members, for one trip or every trip, and how do you undo it), what call and fields would you expect, and can it cover any number of people, including someone who never sends a request of their own?

**A.** The organiser records it with `POST /trips/{id}/cabins/together` and `{"member_ids": [...]}`. Those people are never split: if no single room has beds for all of them, none of them gets a bed and I sort it out, because splitting a carer from their person is worse than an empty bed. Whether it lasts beyond one trip, how to undo it and how many people it can cover I haven't thought about. Your call.

**Q42.** If someone who can't manage stairs can't get an accessible bed (those rooms are full of others who need them or are pinned, or there are none), should they be left unplaced and listed for you, or given a bed upstairs?

**A.** I haven't thought about that. Your call.

**Q43.** When someone needs an accessible room, should their mutual bunkmate, must-stay-together group or guest go with them, even if that means moving other people out of that room?

**A.** A must-stay-together group is never split, and that comes before the stairs. A guest always sleeps in the same room as the member who brought them. A mutual bunkmate ranks below the access need, so they aren't promised the same room. Whether other people get moved out to make room for the companions I haven't thought about. Your call.

**Q44.** Will anyone under 18 be on hut trips in the next year or so, and if so, what rule applies to who shares their room, and should the service enforce it or will you handle it by placing them by hand?

**A.** That hasn't come up. I haven't thought about it. Your call.

**Q45.** Should you be able to record that two people must never share a room (for a complaint or safeguarding reason), visible only to organisers and never revealed to either of them, and should it beat a mutual request to share?

**A.** I haven't thought about that. Your call.

**Q46.** After members have been told their rooms, should anyone already placed ever be moved (for example to reunite a new mutual pair when there is a free bed), or does everyone stay where they are unless you step in?

**A.** Everyone stays where they are unless I step in. A settled plan stays settled, because people pack by their room.

**Q47.** If a member asks for an accessible room on their own booking, should that be accepted straight away (even moving someone else out) or wait until you confirm it?

**A.** Straight away. The member sends `{"accessible": true}` on `POST /trips/{id}/bunkmates`. They go in an accessible room even over a settled plan, and anyone in it who doesn't need it is moved elsewhere and told. Nobody is left without a bed to make room, though.

**Q48.** If two people who named each other can't both fit in one room (for example because one brings a guest), should they be given beds in separate rooms, never splitting a member from their own guest, or left unplaced for you to sort out?

**A.** A member is never split from their own guest; the two of them always share one room. Beyond that I haven't thought about it. Your call.

**Q49.** If only some of a must-stay-together group are going (one is waiting or has dropped out), should those going be placed together as usual, or left unplaced until you sort it out?

**A.** I haven't thought about that. Your call.

**Q50.** Is the accessible-room need recorded for one trip only, or does it carry over to later trips until the member says otherwise (even if they later send only bunkmate names), and how can they withdraw it?

**A.** I haven't thought about that. Your call.

**Q51.** Who may learn that a member needs an accessible room: only organisers, or may roommates or a moved person be told why the move happened?

**A.** Only organisers. The room mail names the room and the short names of the others in it, nothing more, so a moved person isn't told why.

**Q52.** Some members may never send anything themselves: do you need to record on their behalf that they can't manage stairs or who they share with, and if so, how would you like to send it?

**A.** I haven't thought about that. Your call.

**Q53.** Should bunkmate requests apply only to the trip they were sent for and be changeable or withdrawable by the member until the trip starts, so that nobody can keep naming someone to get into their room on the strength of an old request?

**A.** A member can change their request whenever they send a new one: the new list replaces the old one, and an empty list clears it. Whether a request belongs to one trip only and whether there's a cut-off I haven't thought about. Your call.

**Q54.** You mentioned two room mails: what should each one be for (for example, "your room is" and "your room has changed"), and should someone who loses their bed altogether get one?

**A.** One tells a person their room, and the other tells them their room has changed. Both are worded in files under `templates/`. Someone losing their bed altogether I haven't thought about. Your call.

**Q55.** When someone drops out or is removed from the club, should they immediately lose access to the room view and mails, and should their name disappear from roommates' views?

**A.** I haven't thought about that. Your call.
