# Questions put to the client, and the client's answers

**Q1.** Are there rules or hard limits on who may share a room, now or later (such as single-sex or mixed rooms, under-18s with a parent or kept apart from unrelated adults, couples or families), and if so, what information may the club record to apply them and where would it come from?

**A.** The one hard rule I have is that people I've said must stay together, like a couple or someone and their carer, are never split. If no single room has beds for all of them, none of them gets a bed and I sort it out by hand. I record that myself with `POST /trips/{id}/cabins/together` and a list of `member_ids`.

**Q2.** Should a sharing wish count only if both people name each other, or is one person's wish enough to try to put them in a room with someone who never asked?

**A.** Only when both name each other. One person asking is not a deal, and we don't want the service guessing who likes whom. A one-sided wish is kept but does nothing. Members send it with `POST /trips/{id}/bunkmates` and a body like `{"with": [emails]}`.

**Q3.** Is a sharing wish a preference the service does its best to meet, or must some requests be guaranteed (and if so, which, and what should happen when one can't be met)?

**A.** A wish counts when it's mutual: if A names B and B names A, they share a room. A wish nobody returns is kept but does nothing, because it's a wish, not a promise.

**Q4.** If not every wish can be met, what should win (mutual requests over one-sided ones, keeping groups together, satisfying as many people as possible, earlier sign-ups, not leaving anyone alone), and do you expect to change that order over time?

**A.** Mutual requests win; a one-sided request doesn't count at all. Ask me about specifics.

**Q5.** Should members be able to say privately whom they would rather not share with, and must that always be respected, or should only you be able to keep two people apart?

**A.** I haven't thought about that. Your call.

**Q6.** Do some people need a particular room or bed (e.g. ground floor, bottom bunk, near the toilet), or are some rooms reserved (e.g. for the walk leader or snorers), should anything else such as early rising affect the sorting, and who records these needs: the member or you?

**A.** Yes, someone who can't manage stairs gets an accessible room, even if that means moving someone who doesn't need it, and that person is told. Nobody loses their bed over it. The member says so with `{"accessible": true}` on `POST /trips/{id}/bunkmates`, and I mark rooms `"accessible": true` in `PUT /trips/{id}/rooms`.

**Q7.** When should rooms be worked out: continuously as people sign up and drop out, at a set time before the trip (how long before?), or when you press a button, and might this differ between trips?

**A.** I haven't thought about that. Your call.

**Q8.** Should members be told their room only after you approve the plan, or automatically (as soon as it is made or at a set time), and if you want to approve it but don't get round to it, should it go out anyway?

**A.** I haven't thought about that. Your call.

**Q9.** If someone drops out or joins from the waiting list after rooms are announced, should everyone else stay put and only the gap or newcomer be dealt with, or may the service reshuffle everyone?

**A.** Everyone else stays put. A drop-out or a new sign-up moves nobody who's already placed, and nobody is mailed unless their own room changed. Someone coming up from the waiting list goes beside their mutual bunkmate if there's a bed in that room. People pack by their room.

**Q10.** When you place or move someone by hand, should that placement be locked so that later automatic sorting and members' new wishes never undo it?

**A.** Yes. My placement beats every rule and every request, and it holds through every later re-sort. I know things the service doesn't. It's `POST /trips/{id}/cabins/place` with `member_id` and `room`, and a null `room` lifts it.

**Q11.** How do you want to step in: move one person, swap two people, lock a room, re-run the sorting, or upload a whole replacement plan?

**A.** Placing one person in a room, with `POST /trips/{id}/cabins/place` giving `member_id` and `room`. That placement then holds whatever else happens. I haven't thought about the other ways.

**Q12.** When you move people by hand, may you break the usual limits (overfill a room, separate people who asked to share, ignore sharing rules), and should the service then warn you or refuse?

**A.** No overfilling. Placing someone in a full room is refused with a 409.

**Q13.** Should the number of places on a trip be limited by the number of beds, or can they differ, and if there are more people than beds, should sign-ups stop, the room list be refused, or some people be left unplaced and you be alerted?

**A.** They can differ. Nobody comes off the trip: anyone without a bed is listed to me as unplaced and is shown no room, and they get a bed when beds are added. My view of `GET /trips/{id}/cabins` has an `unplaced` list of `member_id` and `name`.

**Q14.** Until when can members add, change or withdraw their sharing wishes, and what should happen to a change made after rooms have been announced?

**A.** I haven't thought about that. Your call.

**Q15.** Can only members with a place on the trip send wishes, and may they name people who are on the waiting list or have not signed up yet, with the wish applying if that person gets a place?

**A.** They may name someone on the waiting list. If that person comes up and it's mutual, they go beside their bunkmate if there's a bed in that room. Who may send wishes in the first place, I haven't thought about. Your call.

**Q16.** How should a member pick whom to share with, given they may not know others' email addresses: by typing names, choosing from a list of who is going, or by email?

**A.** By email: they name the other members' login addresses, `{"with": [emails]}` on `POST /trips/{id}/bunkmates`.

**Q17.** Who may see a member's sharing wishes: only the person who made them, you as organiser (including which wishes could not be met), or also the person named?

**A.** I haven't thought about that. Your call.

**Q18.** Should members see only their own room and roommates (and may they see these before the plan is final), or the whole room plan and who else is going?

**A.** Only their own room's name and who else is in it, as first name and initial, like `{"room": ..., "mates": [{"name": "Mary O."}]}`. No phone numbers, no other rooms, no full names, and someone still waiting sees no room. Phone numbers and the plan must not get around.

**Q19.** Should the room mail and the member's view name the roommates or only the room, given mail can be forwarded, should anyone be able to stay unlisted, and do you want to edit the mail's wording yourself?

**A.** Name the roommates, but only as first name and initial, and nothing more than the room. I haven't thought about anyone staying unlisted, so that's your call. And yes, the wording lives in files under `templates/` like every other mail, so I can reword it.

**Q20.** When a member's room or roommates change after they have been told, who should get a new mail (that person, their old and new roommates), and should it go straight away or only when you say?

**A.** Only the person whose own room changed gets a mail; nobody else is mailed. Whether it goes straight away I haven't thought about. Your call.

**Q21.** Do you want a mail when the plan is ready or something needs your attention (an unplaced person, a late dropout changing the plan, a wish that couldn't be met), and if so for which of these?

**A.** I haven't thought about that. Your call.

**Q22.** Do any members, for instance among the many over seventy, have no email or struggle to use it, so that you need to record their sharing wishes and needs for them?

**A.** I haven't thought about that. Your call.

**Q23.** Do people ever bring guests or partners who aren't members and need a bed?

**A.** Yes. A booking with a guest, made with `guest_name` as for sign-ups, takes two beds in one room. If no room has two free beds, they're left unplaced but still going, and nobody is moved to make space.

**Q24.** Should the service avoid leaving someone alone or as the only stranger in a room, for example by filling rooms together rather than spreading people out?

**A.** That's a setting, `cabin_fill`: `in_order` fills the first room until it's full, `spread` uses the room with most free beds. Default is `in_order`. Some huts want rooms filled in turn, some want them even.

**Q25.** Is there a limit to how many people a member can name, and if a group of friends is too big for any room, may they be split however fits best, and should you be told who was split?

**A.** Yes, it's the setting `max_bunkmates`, 3 by default, and naming more is refused. The committee will argue about it. Splitting a big group of friends I haven't thought about. Your call.

**Q26.** If a room closes or loses beds after people have been placed, should only the displaced people be moved, and should they be mailed straight away?

**A.** I haven't thought about that. Your call.

**Q27.** If someone names an email that isn't a member's or isn't on the trip, may the reply reveal which, or must it look the same either way so nobody can probe who belongs to the club or who is going?

**A.** It must look the same either way. Unknown addresses are kept and do nothing. Otherwise anyone could find out who's in the club.

**Q28.** Do you need a single or printable list of who is in which room, with phone numbers or notes, to take to the hut or pin on the door?

**A.** Organisers see everything, phones included. A printable list for the hut door I haven't thought about. Your call.

**Q29.** Who besides you should be able to see and change the room plan: all organisers, only certain ones, or others such as a trip leader?

**A.** Only organisers set rooms, place people and keep people together. A member who tries gets a 403, and nobody who isn't logged in can read the plan.

**Q30.** Should organisers who are signed up for a trip be placed in rooms and still see the full plan like any other organiser?

**A.** I haven't thought about that. Your call.

**Q31.** Could a trip ever need different rooms on different nights, for example a longer tour that moves between huts?

**A.** I haven't thought about that. Your call.

**Q32.** Is a simple number of beds per room enough for the foreseeable future, or might beds differ (double beds, top and bottom bunks, camping spots, beds at extra cost)?

**A.** I haven't thought about that. Your call.

**Q33.** Are the same huts used again and again, so that you would want to save a hut's rooms once and reuse them?

**A.** I haven't thought about that. Your call.

**Q34.** Should sharing wishes apply to one trip only, or should regular pairs and couples be remembered for future trips so they don't have to ask every time?

**A.** I haven't thought about that. Your call.

**Q35.** When someone drops out or is removed from the club, should their wishes and others' wishes naming them be deleted, and may their former roommates be told anything beyond who is in the room now?

**A.** I haven't thought about that. Your call.

**Q36.** Once the trip has started, should rooms be frozen with no further changes or mails?

**A.** I haven't thought about that. Your call.

**Q37.** If you change the trip's date after rooms are announced, should the announcement timing move with it, and should anyone already told be mailed again?

**A.** I haven't thought about that. Your call.

**Q38.** After a trip is over or cancelled, should the wishes and room plan be deleted or kept, and if kept, for how long?

**A.** I haven't thought about that. Your call.

**Q39.** Do you want the organiser log to record who changed the rooms or moved someone, and when?

**A.** I haven't thought about that. Your call.

**Q40.** If the server was down when rooms were due to be announced, should it send them as soon as it restarts, even if the trip has already started?

**A.** I haven't thought about that. Your call.

**Q41.** If someone needs an accessible room and none can take them (because no bed can be freed, or no accessible room fits their whole must-stay-together group), should they (and their group) be left unplaced and listed for you to sort out, or be put in an ordinary room and flagged to you?

**A.** I haven't thought about that. Your call.

**Q42.** A member can claim an accessible room just by sending `"accessible": true`, and it can move someone else out. Do you want to take their word for it, or be able to see and overrule these claims?

**A.** If I need to overrule one, I place the person by hand with `POST /trips/{id}/cabins/place`. My placement beats an accessible need. Beyond that I haven't thought about it.

**Q43.** If someone in a must-stay-together group needs a bed after others in it are already placed (say, by joining or coming off the waiting list) and there isn't room, may the service move other people to fit them all, should the placed members keep their beds while you sort it out, or should they all lose their beds until then (as your all-or-none rule suggests)?

**A.** The service doesn't move people who already have a bed to fit them in, because a settled plan stays settled. Whether the ones already placed keep their beds in the meantime I haven't thought about. Your call.

**Q44.** When someone who needs an accessible room moves to one, should their mutual bunkmates or must-stay-together group move with them if there is space, even though that moves people who were already placed? If there isn't space for all of them, does the accessibility need come first?

**A.** A must-stay-together group is never split, and that comes before the accessible need. A mutual bunkmate request comes after it. Whether bunkmates should follow them when there's space I haven't thought about. Your call.

**Q45.** A need for an accessible room says something about a person's health. Should only that member and organisers ever know of it, so roommates and anyone moved to make way are never told who needed the room or why?

**A.** Yes. The room mail names the room and the roommates' short names, nothing more, so nobody is told who needed the room or why. Only organisers see everything.

**Q46.** When a drop-out or added beds free up space, should unplaced people be put in automatically, and if so who gets a bed first (for example, whoever signed up earliest)?

**A.** Yes, when beds are added the unplaced get seated automatically. Who goes first I haven't thought about. Your call.

**Q47.** If people who already have rooms only later name each other, or one withdraws a wish, should the service move anyone (for example, when there is a free bed), or leave rooms as they are unless you move them?

**A.** Leave rooms as they are. A plan that's settled stays settled; people pack by their room.

**Q48.** If only some of a must-stay-together group have a place on the trip (the rest are waiting or haven't signed up), should those going get a bed as usual?

**A.** I haven't thought about that. Your call.

**Q49.** If someone is going but has no bed, or loses the room they were told about, should the service email them to say so, or only list them for you to contact personally?

**A.** I haven't thought about that. Your call.

**Q50.** If A and B name each other and B and C name each other, but A and C don't, should all three be put in one room where there's space?

**A.** I haven't thought about that. Your call.

**Q51.** Should a member only have to say once that they can't manage stairs, so it applies to every later trip, or must they say it for each trip (older members may easily forget)?

**A.** I haven't thought about that. Your call.

**Q52.** Does a must-stay-together list apply to one trip only, and if you make a group by mistake or it no longer applies, is sending a new or empty list an acceptable way to change or undo it?

**A.** I haven't thought about that. Your call.

**Q53.** If you place one member of a must-stay-together group by hand, should the others move with them when there is room, or should only that person move?

**A.** The whole group follows them into that room if it has beds for all of them. If it doesn't, the placement is refused with a 409 and nothing changes. That's `POST /trips/{id}/cabins/place` with `member_id` and `room`.

**Q54.** When a guest is in a room, should your plan and the roommates' list show the guest as a separate occupant by name (first name and initial for roommates, like a member), or should roommates see only something like "Guest of Mary O."?

**A.** I haven't thought about that. Your call.

**Q55.** You said some huts want rooms filled in turn and some even: should `cabin_fill` be one club-wide value in the club's config file, or should you be able to set it for each trip?

**A.** One value in the club's config file, `cabin_fill` in `DATA_DIR/config.json`, with `in_order` as the default.
