# Questions put to the client, and the client's answers

**Q1.** When should rooms be worked out: continuously as people sign up or drop out, once at a set time before the trip (how long before?), or only when you press a button?

**A.** I haven't thought about that. Your call.

**Q2.** Should you be able to check and adjust a draft plan before any member is told, or should members be told as soon as rooms are worked out? If you review it and then do nothing, should it be sent automatically?

**A.** I haven't thought about that. Your call.

**Q3.** Once members have been told their rooms, may the service move them after drop-outs, new sign-ups or new wishes, or should they stay put unless you move them, with gaps simply filled or left empty?

**A.** They stay put. A drop-out or a new sign-up moves nobody already placed, and nobody gets a mail unless their own room changed, because people pack by their room. If someone comes off the waiting list, they go beside their mutual bunkmate if that room has a bed.

**Q4.** Does a bunkmate request count only if both people name each other, or is one person naming the other enough? Might you want to change this later?

**A.** Only if both name each other. One person asking is not a deal, and I don't want the service guessing who likes whom. It's `POST /trips/{id}/bunkmates` with `{"with": [emails]}`.

**Q5.** Are there rules about who may share a room (such as single-sex rooms, adults and children, families or couples)? Which must never be broken, should they be switchable per trip, and how should the service know who is who (what may we record)?

**A.** On couples: if the organiser says two people must stay together, like a couple or someone and their carer, they are never split. If no room has beds for all of them, none of them gets a bed and the organiser sorts it out. Call it `POST /trips/{id}/cabins/together` with `{"member_ids": [...]}`. Single-sex rooms, children and what to record I haven't thought about. Your call.

**Q6.** Do under-18s come on trips, and if so, can they sign up and choose room-mates themselves, or must an organiser or parent control where they sleep?

**A.** I haven't thought about that. Your call.

**Q7.** Are there people who must never share a room? Should members be able to say so privately, or only you record it, and should the sorting treat it as absolute?

**A.** I haven't thought about that. Your call.

**Q8.** If there are more people with a place than beds, should places be limited to the number of beds, or should the extra people still go (e.g. floor or tent) and be flagged to you as without a bed? Will some people not need a bunk at all (camping, van, going home at night)?

**A.** The extra people still go. Nobody comes off the trip; those without a bed are listed to the organiser under `unplaced` and shown no room, and they get a bed when one is added. People not needing a bunk at all I haven't thought about. Your call.

**Q9.** How do you want to step in: move or swap people, pin someone or lock a whole room, leave someone unplaced, ask for a fresh sort, or replace the whole plan by hand?

**A.** Pinning someone to a room. My placement beats every rule and every request. Call it `POST /trips/{id}/cabins/place` with `{"member_id", "room"}`. Ask me about specifics.

**Q10.** When you move or pin someone by hand, should that placement stay fixed through every later automatic re-sort until you release it or they drop out?

**A.** Yes. It holds through every later re-sort until I lift it, which is `room` set to null on `POST /trips/{id}/cabins/place`. I know things the service doesn't.

**Q11.** When moving people by hand, may you break the usual limits or rules (an extra person in a full room, separating a requested pair, a never-share request)? Should some be refused outright and others allowed with a warning?

**A.** Putting someone into a full room is refused with a 409. Separating a requested pair is fine, because my placement beats every request. Never-share I haven't thought about. Your call.

**Q12.** When wishes can't all be met, what matters most: keeping requested pairs together, not leaving anyone alone among strangers, filling as few rooms as possible, or first come, first served?

**A.** Keeping pairs who asked for each other together comes before how the rooms get filled.

**Q13.** If a group who want to share is bigger than any room or can't all fit, is it fine to split them while keeping as many pairs together as possible, and should you be told?

**A.** No, a group I've said must stay together is never split. If no room has beds for all of them, none of them gets a bed and they show as unplaced for me to sort out. Splitting a carer from the person they care for is worse than an empty bed.

**Q14.** Do some people need a particular room or bed (ground floor, bottom bunk, near the toilet, snoring, leader's room), and should they or you be able to record that now?

**A.** Someone who can't manage stairs is the one that matters. They say so with `{"accessible": true}` on `POST /trips/{id}/bunkmates`, and rooms are marked `"accessible": true` in `PUT /trips/{id}/rooms`. They go in an accessible room even if it means moving someone who doesn't need it, and that person is mailed. Nobody is left without a bed to make room. The other needs I haven't thought about. Your call.

**Q15.** Do any people need a room to themselves, or do couples or carers need to be guaranteed the same room rather than it being only a preference?

**A.** Couples and carers I've marked as together are guaranteed the same room, never split. A room to themselves I haven't thought about. Your call.

**Q16.** After the plan has been announced, should later changes, including slotting late sign-ups into free beds, be applied and mailed automatically, or held for your approval?

**A.** I haven't thought about that. Your call.

**Q17.** If someone's room or room-mates change (or the room is taken away) after they have been told, who should get a new mail straight away: only the person moved, their old and new room-mates too, or nobody?

**A.** Only the person whose own room changed gets a `roomchanged` mail. Nobody else is mailed.

**Q18.** Should automatic room changes stop at some point (e.g. a few days before, the night before, or once the trip starts), so that only you can change rooms?

**A.** I haven't thought about that. Your call.

**Q19.** Should only people who currently have a place be given a room, leaving out those on the waiting list, holding an unaccepted offer, dropped out or not signed up (and refusing them sharing preferences and room views)?

**A.** Yes, only people going get a bed. Someone on the waiting list sees no room. The rest I haven't thought about. Your call.

**Q20.** Can members name people who haven't signed up yet or are on the waiting list, with the wish applying if they get a place later?

**A.** Yes. The wish is kept, and if they come off the waiting list they go beside their mutual bunkmate when that room has a bed.

**Q21.** Since members may not know each other's email addresses, should they be able to choose bunkmates by name from the people on the trip, seeing just names?

**A.** No, they name people by their login addresses, as `{"with": [emails]}` on `POST /trips/{id}/bunkmates`.

**Q22.** Can members change or clear their wishes, and until when?

**A.** Yes. A new list replaces the old one and an empty list clears it. Until when I haven't thought about. Your call.

**Q23.** Should a member see only their own room and room-mates, or also the other rooms and the whole plan for the trip?

**A.** Only their own room and who is in it, as first name and initial, nothing else. Phone numbers and the plan must not get around.

**Q24.** Should the room mail name the room-mates, or only the room (with names visible after logging in)?

**A.** Name the room and the room-mates as first name and initial, nothing more.

**Q25.** Should a member ever be told, or be able to see, that someone else has named them as a bunkmate?

**A.** I haven't thought about that. Your call.

**Q26.** If a wish can't be met, should the member be told, or just be given their room and room-mates?

**A.** I haven't thought about that. Your call.

**Q27.** How should you find out about things needing attention (someone without a bed, an unmet wish, a late drop-out changing the plan): by mail, in the plan view or both, and should it go to all organisers?

**A.** People without a bed show in my plan view as `unplaced`. Beyond that I haven't thought about it. Your call.

**Q28.** If you change or remove rooms, beds or places after people have been placed, should the service keep everyone who still fits where they are, and re-place and mail only those affected?

**A.** When beds are added, the people without one get placed. Removing rooms or beds I haven't thought about. Your call.

**Q29.** Should you be able to enter bunkmate wishes or needs on a member's behalf, and how should members who don't use email or the service be told their room?

**A.** I haven't thought about that. Your call.

**Q30.** How many people may one member name, and does sending a new list replace the old one (with an empty list clearing it)?

**A.** Three by default, but as a setting, `max_bunkmates` in `DATA_DIR/config.json`, because the committee will argue about it. More than that is refused. A new list replaces the old one and an empty list clears it.

**Q31.** Should naming an email that isn't a member, or isn't on this trip, be silently accepted so nobody can use it to find out who is a member or who is going?

**A.** Yes. The reply is the same whether or not the address is a member's. Unknown addresses are kept and do nothing, otherwise anyone could find out who is in the club.

**Q32.** Should you, as organiser, be able to see everyone's stated preferences, including any 'don't share with' requests?

**A.** Yes, organisers see everything, phones included.

**Q33.** Should every organiser be able to see and change every trip's room plan, or only the person running that trip?

**A.** Only organisers can change the plan; a member gets refused. Whether it's every organiser or just the one running the trip I haven't thought about. Your call.

**Q34.** Which trips need rooms: only those an organiser has given a room list, with all other trips carrying on as they do today?

**A.** I haven't thought about that. Your call.

**Q35.** Might members bring guests or children who aren't club members but still need a bunk?

**A.** A member with a guest takes two beds in one room, booked as now with `guest_name`. If no room has two free beds they're left unplaced, still going, and nobody is moved to make space. Children I haven't thought about. Your call.

**Q36.** Is it always one room per person for the whole trip, or do people stay different nights or swap rooms mid-trip?

**A.** I haven't thought about that. Your call.

**Q37.** Is a head count per room enough, or are there different beds (doubles, top and bottom bunks) that you may want to assign?

**A.** I haven't thought about that. Your call.

**Q38.** Would you want to vary the room-allocation timing from trip to trip, or change it later without a developer?

**A.** I haven't thought about that. Your call.

**Q39.** Do you use the same huts repeatedly, so that you'd want to save a hut's room layout and reuse it?

**A.** I haven't thought about that. Your call.

**Q40.** Should you be able to edit the wording of the room mails in text files, like the other mails?

**A.** Yes, in files under `templates/` like every other mail, and changing a file changes the mail. I reword them.

**Q41.** If rooms have already been given out and you then mark two people as together, or two members newly name each other, may the service move anyone (including others) to put them in one room and mail whoever moved, or do they stay put until you move them? If it can't fit them together, do they keep the beds they have?

**A.** I haven't thought about that. Your call.

**Q42.** When there aren't enough beds for everyone, who should get them first: whoever signed up earliest, or someone else (for example those with accessibility needs or together groups)?

**A.** The last to sign up are the ones left without a bed, and nobody who already has a bed loses it to make room for someone else. Those without a bed still go and show under `unplaced` for me.

**Q43.** If someone who can't manage stairs can't be given an accessible bed, even by moving others, should they be left unplaced for you to sort out, or put in an ordinary room and flagged to you?

**A.** I haven't thought about that. Your call.

**Q44.** To get someone into an accessible room, may the service split a together group or a mutual pair, move a whole together group, or move someone you placed by hand?

**A.** It may not move someone I placed by hand, and it may never split a together group. A mutual pair ranks below stairs, so that can give way. Moving a whole together group I haven't thought about. Your call.

**Q45.** Are any new rules about who can or can't share likely to be decided later, such as single-sex rooms or family rooms, so that I should leave room for them?

**A.** I haven't thought about that. Your call.

**Q46.** If only some of a together group can be placed (because one is on the waiting list, hasn't signed up, has dropped out or can't be given a bed), should the others get or keep beds, or wait unplaced until everyone can be placed?

**A.** If no one room has beds for all of them, none of them gets a bed. They stay on the trip and I sort it out. The waiting-list and dropped-out cases I haven't thought about. Your call.

**Q47.** If you place or pin one person from a together group in a different room by hand, should the others move with them or stay where they are? If there aren't enough beds there, should your placement be refused, or may it split the group?

**A.** The whole group follows them into that room if it has beds for all of them. If it hasn't, my placement is refused with a 409 and nothing changes. That's `POST /trips/{id}/cabins/place`.

**Q48.** When a drop-out frees a bed and someone already going is still without one, should they get it automatically (and be mailed), ahead of anyone coming off the waiting list, even if the drop-out also triggers a waiting-list offer?

**A.** I haven't thought about that. Your call.

**Q49.** A step-free room request can reveal a health matter. Should anyone besides the member and organisers be able to learn of it, for instance someone who is mailed because they were moved to make way?

**A.** No. A member only sees their own room and who's in it, as first name and initial, and the mails say the room and those names, nothing more. Only organisers see everything.

**Q50.** Should someone who is going but has no bed be sent a mail saying so, including someone who had a room and has lost it?

**A.** I haven't thought about that. Your call.

**Q51.** Which room-sorting rules do you or the committee expect to change within the next year or so (besides the maximum number of bunkmates)?

**A.** How the empty rooms get filled. Some huts want them filled in turn, some want them even, so make it a setting, `cabin_fill` in `DATA_DIR/config.json`: `in_order` or `spread`, with `in_order` as the default.

**Q52.** How should you undo or change a together group, for instance if a couple separates or you marked the wrong people, and does a group hold for one trip only?

**A.** I haven't thought about that. Your call.

**Q53.** When you lift a hand placement, should the person stay in that room until something else requires a move, or be re-sorted (and possibly moved and mailed) straight away?

**A.** I haven't thought about that. Your call.

**Q54.** Should 'can't manage stairs' be remembered for a member on later trips, or must they say it again for each trip?

**A.** I haven't thought about that. Your call.

**Q55.** After a trip has finished or been cancelled, should room plans, sharing wishes, step-free needs and 'keep together' marks be deleted (and after how long), or kept?

**A.** I haven't thought about that. Your call.
