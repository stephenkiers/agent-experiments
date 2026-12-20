# Questions put to the client, and the client's answers

**Q1.** Are there rules the sorting must never break (e.g. single-sex rooms, under-18s with a parent, couples or families together), what do we need to record about members to apply them, who enters it, and are further rules likely later (e.g. snorers, a leader's own room)?

**A.** The one that must never break is keeping people I've said belong together, like a couple or someone and their carer, in the same room. If no room has beds for all of them, none of them gets a bed and the organiser sorts it out. Only the organiser sets that, with `POST /trips/{id}/cabins/together` and `{"member_ids": [...]}`. Ask me about specifics.

**Q2.** Do any under-18s come on these trips, and if so what must always hold for their rooms, including who may name them as a bunkmate and who receives their room mail?

**A.** I haven't thought about that. Your call.

**Q3.** Should a bunkmate wish count only if both people name each other, or is one person naming the other enough (bearing in mind that one-sided wishes let someone place themselves with a person who doesn't want that)?

**A.** Only when both name each other. A one-sided wish isn't a promise, and the club doesn't want the tool guessing who likes whom. The request is kept but does nothing on its own. It's `POST /trips/{id}/bunkmates` with `{"with": [emails]}`.

**Q4.** Should there be a private way to record who must never share a room, and who may set it: members themselves, or only you, unseen by members?

**A.** I haven't thought about that. Your call.

**Q5.** When should rooms be worked out: continuously after every sign-up or change, at a set time before the trip (how long before?), or only when you ask?

**A.** I haven't thought about that. Your call.

**Q6.** Should you review and release the plan before members see or are told their rooms, or should they be told automatically (and if you don't act, should it send anyway by some deadline)?

**A.** I haven't thought about that. Your call.

**Q7.** Once members have been told their rooms, if someone drops out, joins, gets a waiting-list place or changes a preference, should the plan adjust automatically with others staying put unless a move is unavoidable, or may everyone be reshuffled?

**A.** A settled plan stays settled. A drop-out or a new sign-up moves nobody who's already placed, and nobody gets a mail unless their own room changed. Someone coming up from the waiting list goes beside their mutual bunkmate if that room has a bed. People pack by their room.

**Q8.** When you move or pin someone by hand, should that stick, so that later automatic sorting never moves them, even if preferences or sign-ups change?

**A.** Yes, it sticks. The organiser's placement beats every rule and every request, and it holds through every later re-sort, because the organiser knows things the tool doesn't. It's `POST /trips/{id}/cabins/place` with `{"member_id", "room"}`, and `room` null lifts it.

**Q9.** How do you need to step in: move one person, swap two, lock someone into a room, leave someone unassigned, rerun the sorting, or several of these?

**A.** Locking a person into a room is the one I need. It's `POST /trips/{id}/cabins/place` with `{"member_id", "room"}`, and null for the room lifts it. It beats every rule and request and holds through any re-sort. The others I haven't thought about.

**Q10.** If you move someone into a full room, or against a room rule or a wish (including a must-not-share one), should the service refuse, warn you, or simply allow it?

**A.** A full room is refused with a 409. Against a wish, it simply goes through: the organiser's placement beats every rule and request. A must-not-share list isn't something I've thought about.

**Q11.** If there are fewer beds than people going (or rooms aren't entered yet), should the service refuse the setup, cap the places or waiting-list the extra people, or leave them without a bed and flag them to you, and if some may camp or sleep elsewhere, who gets the bunks?

**A.** Leave them without a bed and flag them to me. Nobody comes off the trip because of beds; the organiser may find a floor. They show in `unplaced` on the organiser's `GET /trips/{id}/cabins`, they see no room themselves, and they're given a bed as soon as beds are added.

**Q12.** When not all wishes can be met, what matters most: keeping requested groups together, satisfying as many people as possible, not leaving anyone alone among strangers, favouring earlier sign-ups, or filling as few rooms as possible?

**A.** Two people who both asked for each other share a room; that's the wish that counts. Beyond that I haven't thought about it. Your call.

**Q13.** How large can a group asking to share be, and if it won't fit in one room, how should it be split (e.g. into the fewest, largest parts, or into pairs so nobody is on their own)?

**A.** One member can name at most 3 people, and that's a setting, `max_bunkmates` in `DATA_DIR/config.json`, because the committee will argue about it. Naming more is refused. How to split a group that doesn't fit, I haven't thought about. Your call.

**Q14.** Do couples, people with carers or anyone else need a guaranteed room together or a particular room, which you can fix as a firm rule before the sorting runs?

**A.** Yes. People the organiser has said must stay together, like a couple or someone and their carer, are never split. If no one room has beds for all of them, none is given a bed and the organiser sorts it out; splitting a carer off is worse than an empty bed. Set it with `POST /trips/{id}/cabins/together` and `{"member_ids": [...]}`.

**Q15.** Do some members need a particular kind of bed or room (e.g. ground floor, bottom bunk, near the toilet), and who records it: the member or you?

**A.** Someone who can't manage stairs goes in an accessible room ahead of a settled plan. If someone who doesn't need it is in there, they're moved elsewhere and told, but nobody is left without a bed to make room. The member says so with `{"accessible": true}` on `POST /trips/{id}/bunkmates`, and rooms are marked `"accessible": true` in `PUT /trips/{id}/rooms`. Bottom bunks and the like I haven't thought about.

**Q16.** Might members record sensitive reasons for rooming needs, such as health or gender, and if so should we avoid free text and show such details to organisers only?

**A.** I haven't thought about that. Your call.

**Q17.** Is there a point before departure after which the plan is frozen and late changes are left to you, or should the service keep reassigning and mailing automatically, even at the last minute or overnight?

**A.** I haven't thought about that. Your call.

**Q18.** Until when may members change or withdraw their bunkmate wishes, and may a change made after rooms are announced move anyone?

**A.** I haven't thought about that. Your call.

**Q19.** Can members name people who haven't yet signed up or joined the waiting list (the wish taking effect if they join later), should those people be told or asked to agree, and must the requester be signed up or waiting for that trip?

**A.** Yes, the name is kept. If that person joins later and names them back, they share. Whether the person named is told or asked, or whether the requester has to be on the trip, I haven't thought about. Your call.

**Q20.** If a member types an email that isn't a club member's or isn't signed up, may we accept it silently so the form can't be used to find out who belongs to the club or is going?

**A.** Yes. The reply is the same whether or not the address belongs to a member, and unknown addresses are kept and do nothing. Otherwise anyone could find out who's in the club.

**Q21.** Should a member be told whether someone has named them or named them back, or whether their own wish couldn't be met, or should they simply be given their room without comment?

**A.** Just give them their room. The room mail names the room and who's in it, by short name, and nothing more.

**Q22.** Who may see the bunkmates a member asked for: only the member, organisers too (alongside the plan), or also the people named?

**A.** The member and the organisers; organisers see everything. The people named don't see it, since a member sees only their own room and who's in it.

**Q23.** Should members see only their own room, with roommates listed by name only (no email or phone) on their page and in the room mail?

**A.** Yes, their own room only. Roommates go as first name and initial, like "Mary O.", with no phones, no email and no full names, and the room mail is the same. The member's `GET /trips/{id}/cabins` is `{"room": name or null, "mates": [{"name": "Mary O."}]}`. Someone still waiting sees no room.

**Q24.** When a room changes after members were told, who should get a mail straight away: only the person moved, or also their old and new roommates?

**A.** Only the person whose own room changed gets a mail, the `roomchanged` one. Nobody else is mailed.

**Q25.** What do you want to be told or shown, and by mail or not (e.g. plan first made, dropouts and adjustments, someone who can't be placed or is left alone, unmet wishes)?

**A.** I need to see who can't be placed. They're listed in `unplaced` on my `GET /trips/{id}/cabins`. Ask me about specifics.

**Q26.** If you remove a room or reduce its beds after people have been placed, should everyone be re-sorted or only those affected?

**A.** I haven't thought about that. Your call.

**Q27.** When someone drops out or is removed from the club, should the remaining roommates be sent only the new room list, with no reason given?

**A.** No, they aren't sent anything. When someone drops out, the others stay where they are and nobody gets a mail unless their own room changed.

**Q28.** Do places that have been offered but not yet accepted need a bed held for them in the plan?

**A.** I haven't thought about that. Your call.

**Q29.** Should all organisers be able to see and change every trip's rooms and requests, or only the trip's leader, and might a non-organiser such as a trip leader need access?

**A.** Only organisers set rooms, place people and keep people together. A member who tries gets a 403, and someone not logged in can't read the plan. Whether a trip leader who isn't an organiser needs access, I haven't thought about.

**Q30.** Do some people stay only some nights, or not overnight at all, and could someone be in a different room each night? If so, how should they say so?

**A.** I haven't thought about that. Your call.

**Q31.** Will people without their own account, such as guests or members' children, ever need a bunk?

**A.** A booking with a guest, made with `guest_name` as for sign-ups, takes two beds in one room. If no single room has two free beds, they're left unplaced but still going, and nobody is moved to make space. Members' children I haven't thought about.

**Q32.** Should you be able to enter bunkmate wishes and needs for members who don't use a computer or email well?

**A.** I haven't thought about that. Your call.

**Q33.** Do you need a printable room list, or a note of who hasn't been told or whose mail failed?

**A.** I haven't thought about that. Your call.

**Q34.** Do rooms have only single bunks, or also double beds or other spaces that only certain people can share?

**A.** I haven't thought about that. Your call.

**Q35.** Where rooms have top and bottom bunks, should the plan assign the actual bunk, or is the room enough?

**A.** I haven't thought about that. Your call.

**Q36.** Do you reuse the same few huts, so that you'd want to save a hut's rooms once and apply them to new trips?

**A.** I haven't thought about that. Your call.

**Q37.** If a trip is moved to a new date or cancelled, should the room plan be kept, and do members need any room mail about it?

**A.** I haven't thought about that. Your call.

**Q38.** Should the reminder mail before the trip also include the person's room?

**A.** I haven't thought about that. Your call.

**Q39.** Do you want to change the wording of room mails yourself, as with the other mails?

**A.** Yes. The wording of both room mails lives in files under `templates/`, like every other mail, and changing a file changes the mail. I reword them.

**Q40.** If someone needs an accessible room and no accessible bed can be freed for them, should they be left unplaced for you, or given a bed in an ordinary room?

**A.** I haven't thought about that. Your call.

**Q41.** To make way for someone who can't manage stairs, may the service split a mutual pair, separate a keep-together set, or move someone you placed by hand?

**A.** A keep-together set is never split for it, and someone I've placed by hand stays put; my placement beats an accessible need. A mutual pair can be split, though, because stairs come before a bunkmate wish.

**Q42.** If only some of a keep-together set are going (the others are on the waiting list or haven't signed up), should those going get beds now, or wait unplaced until all can share?

**A.** I haven't thought about that. Your call.

**Q43.** When do you consider a plan settled and first tell members their rooms: as soon as you've entered the rooms, or from some later point (such as a set number of days before the trip), so wishes and keep-together lists can be collected first?

**A.** I haven't thought about that. Your call.

**Q44.** If keeping a set together is only possible by moving people who already have rooms (you've just set it, someone joins it later, or someone in it needs an accessible room), may the service move them and mail them, or should it flag this to you and move nobody?

**A.** I haven't thought about that. Your call.

**Q45.** What new "never break" rooming rules do you realistically expect within the next year or two (for example under-18s, single-sex rooms or a leader's own room), if any?

**A.** I haven't thought about that. Your call.

**Q46.** If someone who had a room ends up without one (say a room is removed, or they are bumped and there is no other bed), should they be mailed, or should only you see it in `unplaced`?

**A.** I haven't thought about that. Your call.

**Q47.** Which events should send the two room mails (I assume first being told a room, and `roomchanged`), what `kind` and template file name do you expect for the first one, and do you expect to want more kinds later?

**A.** One mail when someone is first told their room, and the `roomchanged` one when their own room changes. Both are worded in files under `templates/` like every other mail, and what you call the first kind is up to you. More kinds later, I haven't thought about.

**Q48.** A member ticking `accessible` can get someone else moved out of an accessible room. Should it take effect straight away on the member's word, or only after you have confirmed it?

**A.** I haven't thought about that. Your call.

**Q49.** Should an accessibility need, which says something about a member's health, apply only to the trip it was given for, or be remembered for future trips until they change it?

**A.** I haven't thought about that. Your call.

**Q50.** How do you expect to undo or correct a keep-together set (for example, you picked the wrong person or a couple split up), and does each `together` call add a separate set or replace earlier ones?

**A.** I haven't thought about that. Your call.

**Q51.** If two people name each other only after both already have rooms, should the service bring them together when there's a free bed (mailing whoever moves), or leave them where they are?

**A.** Leave them where they are. A plan that's settled stays settled, because people pack by their room.

**Q52.** If you cut beds or remove a room where you had locked people in by hand, should the service refuse the change, or accept it, drop those locks and re-place those people?

**A.** I haven't thought about that. Your call.

**Q53.** If someone you locked into a room drops out and later signs up again for the same trip, should the lock still apply?

**A.** I haven't thought about that. Your call.

**Q54.** When someone is removed from the club, should their bunkmate wishes and accessibility need be erased, or kept on record?

**A.** I haven't thought about that. Your call.
