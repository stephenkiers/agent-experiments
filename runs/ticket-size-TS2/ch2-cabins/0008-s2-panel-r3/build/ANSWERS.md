# Questions put to the client, and the client's answers

**Q1.** When someone names a person they'd like to share with, must that person also name them for it to count, or is a one-sided request enough?

**A.** Both have to name each other. One person asking is a wish, not a promise, so it's kept but does nothing. The call is `POST /trips/{id}/bunkmates` with `{"with": [emails]}`.

**Q2.** When not all wishes can be met (including a group too big for any room), what matters most: keeping groups together or giving everyone a bed, mutual pairs, earlier sign-ups, the most people satisfied, filling fewer rooms or nobody left alone among strangers? Is keeping a group together ever a firm rule, and should a split group go into as few rooms as possible with a warning to you?

**A.** A group I've said must stay together is never split, full stop. If no single room has beds for all of them, none of them gets a bed and I sort it out myself. No splitting into as few rooms as possible: splitting a carer from the person they care for is worse than an empty bed. I set the group with `POST /trips/{id}/cabins/together` and `{"member_ids": [...]}`.

**Q3.** Are there rules about who may share a room that the sorting must never break (e.g. separation by sex or gender, couples or families, people who must be kept apart after a complaint)? Should the service enforce them or leave them to you, what would need to be recorded, by whom, and who may see it?

**A.** Couples, or someone and their carer, are never split once I've marked them as a group with `POST /trips/{id}/cabins/together`. If no room fits them all, none of them is given a bed and I deal with it. The other rules you mention I haven't thought about. Your call.

**Q4.** Do children or other under-18s come on these trips, and if so what rule applies to who may share a room with them?

**A.** I haven't thought about that. Your call.

**Q5.** When should rooms first be sorted and members told: as each person signs up, at a set time before the trip (how long before?), or when you press a button?

**A.** I haven't thought about that. Your call.

**Q6.** Should you be able to check and adjust a draft plan before any member is told, and if you do nothing, should it go out by itself?

**A.** I haven't thought about that. Your call.

**Q7.** After members have been told their rooms, if someone drops out or joins, gets a waiting-list place, or rooms are changed or removed, may the service reshuffle people by itself (and mail them), or should everyone stay put unless unavoidable, even if friends end up split? Should it wait for you first?

**A.** Everyone stays put. A drop-out or a new sign-up moves nobody who already has a bed, and nobody gets a mail unless their own room changed, because people pack by their room. Someone coming up from the waiting list goes beside their mutual bunkmate if there's a bed in that room.

**Q8.** If there are fewer beds than places on a trip, should sign-ups be capped at the number of beds, or can the two differ (some people going without a bed, for example camping or on the floor)?

**A.** The two can differ. Nobody comes off the trip because there aren't enough beds. The ones without a bed are listed to me as `unplaced` and see no room, and they get a bed when more are added.

**Q9.** If more people have places than there are beds (for example after a room is removed or shrunk), should the service refuse the change, or leave some people unassigned and tell you? Who should be the ones without a room?

**A.** Don't refuse it and don't take anyone off. Leave them without a room and show them to me in `unplaced` on the cabins view, because I may find a floor. Which ones end up without a bed I haven't thought about.

**Q10.** Can a member say privately that they'd rather not share with someone (e.g. snoring or a falling-out)? If so, must it always be honoured, and may you see who said it about whom? Or would you handle this yourself by moving people?

**A.** I haven't thought about that. Your call.

**Q11.** Do any members need particular things, such as a ground-floor room, a bottom bunk or being near the toilet, that the sorting must respect, and who should record this?

**A.** Someone who can't manage stairs gets an accessible room, even if that means moving a person who doesn't need it. The moved person is mailed, and nobody is left without a bed to make room. Rooms are marked with `"accessible": true` in `PUT /trips/{id}/rooms`, and the member says so with `{"accessible": true}` on the bunkmates call. Bottom bunks and toilets I haven't thought about.

**Q12.** When you place someone by hand, should that placement stay fixed through any later automatic sorting until you release it?

**A.** Yes. My placement beats every rule and request and holds through every re-sort until I lift it. That's `POST /trips/{id}/cabins/place` with `{"member_id", "room"}`, and a null room lifts it.

**Q13.** How do you want to step in: move one person, swap two, leave someone unassigned, pin people or lock a room before sorting, re-run the sort, or some combination?

**A.** The thing I need is to place a person in a room and have it stick, with `POST /trips/{id}/cabins/place`. Ask me about specifics.

**Q14.** If your manual change would overfill a room or put together people the rules say shouldn't share, should the service refuse, or warn you and allow it?

**A.** If it would overfill the room, refuse it with a 409. I'd rather be told than have a room overfilled. The other part I haven't thought about. Your call.

**Q15.** Should you be alerted (on screen or by mail) when a wish can't be met, someone has none of their requested mates or has no bed, and do you need to see who asked for whom or only the resulting plan?

**A.** Anyone without a bed has to show up to me as `unplaced` on the organiser's cabins view, a list of `member_id` and `name`. That's how I know who I still have to find a floor for.

**Q16.** Until when may members change their sharing wishes (and does automatic sorting stop then), and what should happen to a change made after rooms have been announced?

**A.** I haven't thought about that. Your call.

**Q17.** Who may a member name: any club member, or only people signed up or waiting for that trip? Should a wish for someone who isn't yet going be remembered and applied if they get a place later?

**A.** They can name any address. A name that isn't going yet is kept and does nothing, and it counts once both are going and both have named each other.

**Q18.** If a member enters someone who isn't signed up, is on the waiting list or isn't a club member, or mistypes an email, should they be told, or should it be accepted silently so nobody can use this to check who belongs or who is going?

**A.** Accept it silently. The reply has to be the same whether or not the address belongs to a member, otherwise anyone can find out who's in the club. Unknown addresses are kept and do nothing.

**Q19.** Should members be able to pick bunkmates by name from a list of who's going, or is typing email addresses fine?

**A.** Typing addresses is fine. They're the members' login addresses, sent as `{"with": [emails]}` to the bunkmates call.

**Q20.** Should you be able to enter or change wishes on behalf of members who phone you or struggle with a computer?

**A.** I haven't thought about that. Your call.

**Q21.** What should members see about rooms: their own room only, their roommates' names (on screen and in the mail), or the whole plan of who is where?

**A.** Their own room's name and the others in it as first name and initial, like `Mary O.`, with no phones, no other rooms and no full names. On screen that's `{"room": ..., "mates": [{"name": "Mary O."}]}`, and the room mail says the same and nothing more.

**Q22.** When rooms change, who should get a mail: only people whose room changed, also those whose roommates changed (old and new), and you?

**A.** Only the people whose own room changed get a mail. Nobody else is mailed.

**Q23.** Should members be told or able to see that someone has named them (and whether someone they named has named them back), or are wishes private to the person and the organisers?

**A.** Private. A member sees their own room and who's in it, nothing else.

**Q24.** Should people on the waiting list, or not signed up, get no room and see no room information until they actually have a place (after accepting any offer)?

**A.** Yes. A member who is waiting sees no room at all.

**Q25.** Do organisers or leaders go on trips and need a bed, their own room, or one leader per room?

**A.** I haven't thought about that. Your call.

**Q26.** Should anything else guide who shares, such as keeping newcomers with others or snorers apart, especially when there are no wishes, or is any arrangement fine?

**A.** There's a setting for how empty rooms are used, `cabin_fill` in the config file. `in_order` fills the first room until it's full, `spread` uses the room with most free beds, and `in_order` is the default. Snorers and the rest I haven't thought about.

**Q27.** Should members who have no email or rarely read it be covered another way, such as a list you can print or read out showing everyone's room?

**A.** I haven't thought about that. Your call.

**Q28.** Do all huts have simple rooms with a bed count, or might you need bed types such as double beds or bunks that affect who gets which?

**A.** I haven't thought about that. Your call.

**Q29.** Are any trips more than one night, where people might join only some nights or need different rooms on different nights?

**A.** I haven't thought about that. Your call.

**Q30.** Are all organisers allowed to see and change every trip's room plan, or only the person running that trip?

**A.** Organisers see everything, phones included. Whether it should be limited to the one running the trip I haven't thought about.

**Q31.** Should trips that already exist and have people signed up get rooms sorted as soon as you add rooms to them?

**A.** I haven't thought about that. Your call.

**Q32.** Do you use the same huts repeatedly, so that you'd want to save a hut's rooms once and reuse them across trips?

**A.** I haven't thought about that. Your call.

**Q33.** Should there be a limit on how many people one member can name (for example, no more than would fill the largest room)?

**A.** Yes, it's a setting, because the committee will argue about it. It's `max_bunkmates` in `DATA_DIR/config.json`, 3 by default, and naming more is refused.

**Q34.** Should members be reminded of their room shortly before the trip, for instance in the reminder mail, so late changes aren't missed?

**A.** I haven't thought about that. Your call.

**Q35.** After the trip has started, should the room plan be frozen, with no more changes or mails?

**A.** I haven't thought about that. Your call.

**Q36.** If a trip's date is moved, should the time for sending rooms move with it, and should rooms already sent still stand?

**A.** I haven't thought about that. Your call.

**Q37.** If a trip is cancelled, or someone drops out or is removed from the club, is the existing mail enough, with nothing extra about rooms?

**A.** I haven't thought about that. Your call.

**Q38.** If the server was down when rooms were due to go out, should it send them on restart, even if that is very close to or after the trip start?

**A.** The plan must survive the server going down, and a restart must never mail anyone their room a second time. The rest I haven't thought about.

**Q39.** Should the organiser log record who changed rooms or moved people and when, and also automatic reshuffles?

**A.** I haven't thought about that. Your call.

**Q40.** Should sharing wishes be deleted once the trip is over or cancelled, or when a member leaves the club?

**A.** I haven't thought about that. Your call.

**Q41.** When should the first sort happen and room mails start: as soon as rooms are added and people sign up, or only at a set time before the trip or when you say so?

**A.** I haven't thought about that. Your call.

**Q42.** Once people have been told their rooms, may the service move them and mail them in order to honour a together group, a hand placement or two people naming each other (for example when a group is newly marked or someone gets a place later), or should everyone stay put and the problem be left to you?

**A.** Everyone stays put. A drop-out or a new sign-up moves nobody who already has a bed, and nobody gets a mail unless their own room changed, because people pack by their room. Someone coming up from the waiting list goes beside their mutual bunkmate if there's a bed in that room.

**Q43.** If one person in a together group is still on the waiting list or has not signed up, should the others get beds now, with that person joining them only if there's room, or should the whole group wait until everyone is going?

**A.** I haven't thought about that. Your call.

**Q44.** If someone who can't manage stairs can't be given an accessible bed, even by moving others, should they be listed as unplaced, or be given an upstairs bed and flagged to you?

**A.** I haven't thought about that. Your call.

**Q45.** Is a member's own word that they need an accessible room enough to move another person out of one, or must you confirm it first?

**A.** Their own word is enough. They say so with `{"accessible": true}` on the bunkmates call, and stairs are a hard limit.

**Q46.** May only organisers and the member who set it know about the "can't manage stairs" flag, since it is health information, so that it never appears in mail or anything other members see, including to someone moved to make way?

**A.** Yes. Members only ever see their own room's name and who's in it as first name and initial, and the room mail says that and nothing more. Organisers see everything.

**Q47.** If someone's room is removed or shrunk, may the service move them to another free bed automatically and mail them, and if there is no bed for them, should they be mailed to say so or only listed to you as unplaced?

**A.** Anyone without a bed is listed to me as `unplaced` on the cabins view and sees no room, and nobody comes off the trip. Whether to move them automatically or mail them about it I haven't thought about. Your call.

**Q48.** When a bed frees up or rooms are added, who among the unplaced should get it first: the earliest sign-up, or someone else such as a group or a person needing an accessible room?

**A.** I haven't thought about that. Your call.

**Q49.** If the person who needs an accessible room is in a together group, must the whole group be in an accessible room, with none of them given a bed if that can't be done?

**A.** I haven't thought about that. Your call.

**Q50.** If you place one member of a together group by hand, should the rest of the group move into that room with them when there are beds, or may your placement split the group?

**A.** The rest of the group comes with them into that room if it has beds for all of them. If it doesn't, the placement is refused with a 409 and nothing changes. My placement never splits a group.

**Q51.** If a together group that already has beds can no longer fit in one room (say someone joins it or a room shrinks), should they all lose their beds, or stay as they are and be flagged to you?

**A.** I haven't thought about that. Your call.

**Q52.** Do any couples or carers share one email address, and if so, how do you expect both of them to be signed up and given rooms?

**A.** I haven't thought about that. Your call.

**Q53.** Should the accessibility need apply only to the trip where the member says it, or be remembered for later trips until they withdraw it?

**A.** I haven't thought about that. Your call.

**Q54.** How do you want to change or undo a together group (for instance if you picked the wrong person), and should a new group add to earlier ones or replace any that share a member?

**A.** I haven't thought about that. Your call.

**Q55.** Is there a new sorting rule you can already see coming, such as single-sex rooms, under-18s with their guardian, or priority for certain members, that I should leave room for?

**A.** I haven't thought about that. Your call.
