# Questions put to the client, and the client's answers

**Q1.** Are there hard rules on who may share a room that the service must enforce (such as men and women apart, under-18s with a named parent or guardian and apart from unrelated adults, families, or couples only), and if so what information should it hold to apply them?

**A.** I haven't thought about that. Your call.

**Q2.** Should a sharing wish count only if both people name each other, or is one person naming the other enough, even if the other never asked?

**A.** Only when both name each other. One person asking is not a deal, and the club doesn't want the service guessing who likes whom. A one-sided request is kept but does nothing. Members send it as `POST /trips/{id}/bunkmates` with `{"with": [emails]}`.

**Q3.** Should members be able to say privately that they must not share with someone, or should only organisers record that? Must it always be respected, and who may see it?

**A.** I haven't thought about that. Your call.

**Q4.** If there are more people with a place than beds (or no rooms entered yet), should sign-ups be limited to the number of beds, or should the extra people be left without a room and you be told?

**A.** Don't limit sign-ups. Nobody comes off the trip. The people without a bed are listed to the organiser as `unplaced` in the cabins view and shown no room. When beds are added, they get seated.

**Q5.** When should the service first sort people into rooms and tell them: a set time before the trip (how long, and adjustable per trip?), when you press a button, or continuously as people sign up?

**A.** I haven't thought about that. Your call.

**Q6.** Do you want to check, adjust and approve the plan before any member is told their room, or should mails go out automatically as soon as it is sorted?

**A.** I haven't thought about that. Your call.

**Q7.** After members have been told their room, if someone drops out or joins from the waiting list (including close to the trip), should others stay put and only the newcomer be placed, or may everyone be re-sorted?

**A.** Everyone already placed stays put, and nobody gets a mail unless their own room changed. People pack by their room. Someone moving up from the waiting list goes beside their mutual bunkmate if there's a bed in that room.

**Q8.** Should people you have placed by hand stay locked where you put them, so that later requests or automatic re-sorting never move them?

**A.** Yes. My placement beats every rule and every request, and it holds through every later re-sort, because I know things the service doesn't. It's `POST /trips/{id}/cabins/place` with `member_id` and `room`. A null room lifts it.

**Q9.** When preferences can't all be met, what matters most, and might you or a future organiser want to change that order?

**A.** Two people who asked for each other sleep in the same room. A one-sided wish isn't a promise. Ask me about specifics. As for changing the order later, I haven't thought about that. Your call.

**Q10.** If a group who want to share can't all fit in one room, or wishes clash, is it fine to split them across as few rooms as possible while keeping as many requested pairs together as you can?

**A.** I haven't thought about that. Your call.

**Q11.** Do some members need a particular room or bed (ground floor, bottom bunk, near the toilet, a separate room for snorers or the trip leader), and should you be able to reserve or restrict rooms and should members or you record these needs?

**A.** For stairs, yes. Someone who needs an accessible room goes in one, even if that means moving someone who doesn't need it. That person is mailed, and nobody is left without a bed to make room. Members say so with `{"accessible": true}` on `POST /trips/{id}/bunkmates`, and I mark rooms `"accessible": true` in `PUT /trips/{id}/rooms`. The other needs I haven't thought about. Your call.

**Q12.** Should you be able to force people to be together, or give couples and others who must share a stronger guarantee than an ordinary wish?

**A.** Yes. People I say must stay together, a couple or someone and their carer, are never split. If no one room has beds for all of them, none of them gets a bed and I sort it out, because splitting a carer off is worse than an empty bed. It's `POST /trips/{id}/cabins/together` with `member_ids`.

**Q13.** When you step in, do you want to move one person, swap two people, or replace the whole plan?

**A.** Move one person: I place them in a room with `POST /trips/{id}/cabins/place`. Swapping and replacing the whole plan I haven't thought about. Your call.

**Q14.** If you move someone against a rule or wish, or into a full room, should the service refuse or allow it with a warning (and can a room ever go over its bed count)?

**A.** Against a rule or a wish, allow it, because my placement beats them all. Into a full room, refuse it with a 409. A room never goes over its bed count.

**Q15.** Until when can members add, change or withdraw their sharing wishes, including after rooms have been told, and should such a change move anyone?

**A.** I haven't thought about that. Your call.

**Q16.** Is there a time after which the whole plan freezes and nothing changes without your say, such as the night before or once the trip has started?

**A.** I haven't thought about that. Your call.

**Q17.** Whom can a member name (by email or otherwise): anyone in the club, only people signed up for that trip, people on the waiting list, or non-members? Should a wish for someone not yet going be kept for later or refused, and who may submit wishes or use the rooms view?

**A.** They name login addresses. An address that isn't a member, or isn't going, is kept and simply does nothing unless it's returned. Wishes are sent with `POST /trips/{id}/bunkmates`. In the rooms view a member sees only their own room, and organisers see everything.

**Q18.** If someone names an email that isn't a member or isn't on the trip, should the service respond exactly as for a valid one, so it can't be used to discover who is a member or who is going?

**A.** Yes, exactly the same reply either way. Otherwise anyone could find out who's in the club.

**Q19.** Are members' wishes private to them (and possibly organisers), or should a person be told or able to see who has named them, whether someone they named has named them back, or whether that person is coming?

**A.** I haven't thought about that. Your call.

**Q20.** Should members see only the names of their own roommates, or the whole room plan, including who is in other rooms?

**A.** Only their own room's name and who's in it, as first name and initial, like "Mary O.". No phone numbers, no other rooms, no full names. Their `GET /trips/{id}/cabins` is `{"room": ..., "mates": [{"name": ...}]}`.

**Q21.** Should the plan view show you each member's wishes and needs, and flag unmet wishes and anyone without a room?

**A.** Organisers see everything, phones included, and anyone without a bed is listed under `unplaced`. Flagging unmet wishes I haven't thought about. Your call.

**Q22.** Should a member who is still on the waiting list get no room until they have a confirmed place?

**A.** Yes. Someone waiting sees no room.

**Q23.** If someone's room or roommates change after they have been told, should they get a new mail straight away, including when only a roommate changes?

**A.** Only if their own room changed. If it's just a roommate coming or going, no mail. A plan that keeps pinging people can't be trusted.

**Q24.** Should the room mail include the names of the people the member is sharing with, or only the room?

**A.** The room and the short names of the people sharing it, first name and initial, and nothing more.

**Q25.** Do you want a mail yourself when the plan is made, or when something needs your attention, such as someone without a bed or a wish that can no longer be met?

**A.** I haven't thought about that. Your call.

**Q26.** Is it better to fill as few rooms as possible, or to spread people out so nobody is crammed in or left alone in a room with strangers?

**A.** It's a setting, because huts differ. `cabin_fill` is either `in_order` (first room until it's full) or `spread` (the room with most free beds), and the default is `in_order`. Any other value stops the server at start.

**Q27.** If you remove a room or reduce its beds after people have been placed, should only the displaced people be moved, or everyone re-sorted?

**A.** I haven't thought about that. Your call.

**Q28.** Do trips ever last several nights where the rooms, the people staying or the arrangement differ from night to night?

**A.** I haven't thought about that. Your call.

**Q29.** Do you expect other sleeping arrangements later, such as tent pitches, dorms plus double rooms, or single beds in a shared hut, that this should cope with?

**A.** I haven't thought about that. Your call.

**Q30.** Many members may not use the app confidently: should you be able to enter or change sharing wishes on their behalf?

**A.** I haven't thought about that. Your call.

**Q31.** Should members without a working email, or whom you sign up or phone yourself, be handled specially, for example with a printable plan listing everyone by room with phone numbers for you?

**A.** I haven't thought about that. Your call.

**Q32.** When someone drops out or is removed from the club, should their wishes and room place be deleted (including from other people's requests), or kept in case they sign up again or move up from the waiting list?

**A.** I haven't thought about that. Your call.

**Q33.** For trips already open with sign-ups when you add rooms, should those people be placed the same way as new sign-ups?

**A.** Yes. Anyone going without a bed gets seated when beds are added. Nobody comes off the trip in the meantime.

**Q34.** Do you expect anyone besides organisers, such as a trip leader, to view or adjust the room plan?

**A.** No, only organisers. A member who tries gets a 403.

**Q35.** Is there a limit on how many people one member can name, and might you want to change it?

**A.** Yes, three by default, and it's a setting because the committee will argue about it: `max_bunkmates` in `config.json`. Naming more than that is refused.

**Q36.** If a trip is cancelled or its date moves, does anything about rooms need to be sent or recalculated beyond the existing trip mails?

**A.** I haven't thought about that. Your call.

**Q37.** Should the existing pre-trip reminder mail also say which room the member is in?

**A.** I haven't thought about that. Your call.

**Q38.** Do you reuse the same huts often enough that you would want to save a hut's rooms once and apply them to new trips?

**A.** I haven't thought about that. Your call.

**Q39.** Should a record be kept of which organiser changed rooms or moved people, as the existing organiser log does for other actions?

**A.** I haven't thought about that. Your call.

**Q40.** Should sharing wishes and room plans be deleted some time after the trip, or is it fine to keep them indefinitely?

**A.** I haven't thought about that. Your call.

**Q41.** Do under-18s ever come on hut weekends, and if so, is there anything the service must never do with them, such as putting a child in a room with adults other than those you have chosen?

**A.** I haven't thought about that. Your call.

**Q42.** Has anything happened on past trips, such as one member not wanting another to learn they are coming or where they sleep, that means someone should be hidden from roommate lists or mails beyond the first name and initial rule?

**A.** I haven't thought about that. Your call.

**Q43.** If someone who needs an accessible room cannot get one (none marked or free, or all taken by others who need them or by your hand placements), should they get an ordinary bed, or be left with no bed and listed under `unplaced` for you to sort out?

**A.** I haven't thought about that. Your call.

**Q44.** If one person in a must-stay-together group has no confirmed place (still on the waiting list, not signed up or dropped out), should the others be given beds now, or wait until the whole group is going?

**A.** I haven't thought about that. Your call.

**Q45.** If a must-stay-together group can only share a room by moving people, including ones already told their room (for example when you create the group, or its last member signs up or moves up from the waiting list), may the service move them, or should it leave the group for you to sort out, and do its members keep any beds they already have meanwhile?

**A.** Don't move anyone already placed to make room for them. A settled plan stays settled, because people pack by their room. A group is never split, so if no one room has beds for all of them, none of them gets a bed and I sort it out. Groups are set with `POST /trips/{id}/cabins/together`.

**Q46.** When making way for someone who needs an accessible room, may the service split a must-stay-together group or two people who asked for each other, or should it move them together if they fit elsewhere and otherwise leave them alone?

**A.** A must-stay-together group is never split, and that beats an accessible need. Two people who only asked for each other come after the accessible need. Stairs are a hard limit.

**Q47.** If two or more people who asked for each other (not a must-stay-together group) can't all fit in one room, should the service still give everyone a bed by splitting them, keeping as many together as it can?

**A.** I haven't thought about that. Your call.

**Q48.** If someone who has been told their room is later left with no bed (say a room is removed or shrunk, or their group no longer fits), should they get a mail saying so, or should only you be told so you can contact them?

**A.** I haven't thought about that. Your call.

**Q49.** Since ticking "accessible" can move someone else out of their room, is it fine to take every member's word for it, or should it only count once you have approved it?

**A.** I haven't thought about that. Your call.

**Q50.** How should you undo or change a must-stay-together group (if a couple or carer arrangement changes, or you made a mistake), and should a group apply only to that trip or be remembered for later trips?

**A.** I haven't thought about that. Your call.

**Q51.** When a bed comes free and there are more unplaced people than beds, who should get it first (for example whoever got their place on the trip earliest)?

**A.** I haven't thought about that. Your call.

**Q52.** If your new room list removes or shrinks a room holding people you placed by hand, should the service refuse the change, or accept it and unplace them for you to sort?

**A.** I haven't thought about that. Your call.

**Q53.** Should a member's need for an accessible room be remembered for later trips, or stated afresh for each one?

**A.** I haven't thought about that. Your call.

**Q54.** Do any members share one email address, for example a married couple, and if so how do they sign up today?

**A.** I haven't thought about that. Your call.

**Q55.** Is there anything about rooms you already expect to ask for next, such as charging by room type, night-by-night stays or members choosing their own bed?

**A.** Nothing comes to mind. Ask me about anything specific.
