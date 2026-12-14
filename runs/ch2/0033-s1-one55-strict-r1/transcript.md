# Questions put to the client, and the client's answers

**Q1.** When someone with a place drops out and there is a waiting list, should the first person waiting get the place automatically, or be offered it and have to confirm (and if so, how long do they get)?

**A.** Automatically. The first person waiting gets the place and is emailed. It's fair, and it's no work for the organiser.

**Q2.** Is there a cut-off before a trip after which members can no longer drop out, or after which waiting people are no longer moved up (e.g. the day before)?

**A.** For moving people up, yes: in the last 24 hours a freed place isn't handed out automatically. Everyone waiting is emailed and the first to accept with `POST /trips/{id}/accept` gets it. The hours are `late_window_hours` in the config. I haven't thought about a cut-off for dropping out before the trip. Your call.

**Q3.** Is there a time when sign-ups open or close for a trip, or can members sign up from the moment it is created until it starts?

**A.** They can sign up until it starts, and nobody signs up once it has started. I haven't thought about an opening time. Your call.

**Q4.** How long before a trip should the reminder go out (e.g. 24 or 48 hours, or a set time the day before), and should organisers be able to change it per trip?

**A.** Two days before at 09:00 club time, only to people with a place, and it says how to drop out. Two days leaves time to fill a freed place before the 24-hour rule starts. It's a club setting, `reminder_days` and `reminder_hour` in `config.json`, not something set per trip.

**Q5.** If someone gets a place after the reminder has already gone out (late sign-up or moved off the waiting list), should they get a reminder straight away or none?

**A.** Send it to them straight away, once.

**Q6.** Should people on the waiting list get the reminder too, or any message saying they didn't get a place?

**A.** No, the reminder only goes to people with a place. I haven't thought about a message saying they didn't get one. Your call.

**Q7.** If an organiser reduces the number of places below the number already going, should the change be refused, should the latest sign-ups be moved to the front of the waiting list, or should everyone keep their place?

**A.** Everyone keeps their place. The trip is just over-full, takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q8.** If an organiser increases the places, should waiting members be moved up automatically in order?

**A.** Yes, they move up by the normal rules, in order, and they're emailed.

**Q9.** Which changes to a trip should email people (date/time, title, places), and should the waiting list be told as well as those going?

**A.** I haven't thought about that. Your call.

**Q10.** If a trip's date is moved, should everyone keep their place and waiting position, and should a new reminder be sent for the new time?

**A.** I haven't thought about that. Your call.

**Q11.** When a trip is cancelled, who should be emailed, and should cancelled trips still appear in the trip list (marked as cancelled)?

**A.** Everyone signed up or waiting is emailed. The trip stays in the list marked cancelled, with `"cancelled": true`, because a trip that vanishes makes people phone.

**Q12.** Which events should email the member themselves: signing up, joining the waiting list, dropping out, being moved up, being removed? All of these?

**A.** The one that matters most is being moved up off the waiting list. That person must get an email, or the seat goes empty. Ask me about specifics.

**Q13.** Should organisers be emailed about anything, such as drop-outs (especially late ones) or a trip filling up?

**A.** I haven't thought about that. Your call.

**Q14.** Can a member be signed up to two trips that overlap or are on the same day, and is there any limit on how many trips one person can hold places on?

**A.** I haven't thought about that. Your call.

**Q15.** If someone drops out and later signs up again for the same trip, do they simply join the back of the queue like anyone else?

**A.** Yes, they go to the back like anyone else.

**Q16.** Can organisers add or remove a specific person on a trip themselves (e.g. for someone who phones in), including going over the limit?

**A.** Yes. An organiser can sign someone up or drop them out on their behalf by sending `member_id` (and `guest_name` if wanted), and the member is emailed, because some members phone. I haven't thought about going over the limit. Your call.

**Q17.** Are organisers allowed to sign up for trips as ordinary participants, taking a place like anyone else?

**A.** I haven't thought about that. Your call.

**Q18.** When an organiser removes a member from the club, should they be dropped from all upcoming trips with waiting people moved up, and should that member get an email?

**A.** Yes. Their places on upcoming trips are freed and passed on by the normal rules. The removed member gets no email.

**Q19.** Should a removed member's name stay in records of past trips, or should their personal details be erased?

**A.** Their name stays on past trips. They're switched off, not deleted, because the club wants its trip history.

**Q20.** If a removed person rejoins, is it fine to add them again with the same email address as a fresh member with no old sign-ups?

**A.** I haven't thought about that. Your call.

**Q21.** Can ordinary members see who else is going on a trip (names only, never phone numbers, or nothing beyond the count)?

**A.** A member with a place sees the others going as first name and initial, like "Mary O." A member without a place sees only how many are going. Phone numbers and full names are for organisers only, because phone numbers mustn't get around.

**Q22.** Can a member see their own status and waiting position on each trip when they view it or the list?

**A.** Yes. Reading a trip, a member sees their own state under `me`: going, waiting with their own `position`, offered, or none. They aren't shown how long the waiting list is or who's on it.

**Q23.** Should the trip list show past trips, or only upcoming ones?

**A.** Only upcoming ones, soonest first. Past trips are left out unless asked for.

**Q24.** Once a trip has started, should all sign-ups, drop-outs and edits be blocked, including for organisers?

**A.** Sign-ups and drop-outs are both refused once it has started, with a plain message, and the record still shows them as going. I haven't thought about organisers or edits. Your call.

**Q25.** Do you need to record who actually turned up, or penalise no-shows or late drop-outs?

**A.** I haven't thought about that. Your call.

**Q26.** How should organisers be created beyond the first: can any organiser add more, and do you need a way to promote an existing member or demote one?

**A.** Only organisers can add members, with `POST /members`. Nobody registers themselves. I haven't thought about promoting or demoting. Your call.

**Q27.** How long should an emailed login link stay valid, and should it work only once?

**A.** Seven days, and it can be used more than once. Members open mail days late and click twice, and there's nothing here worth stealing.

**Q28.** How long should someone stay logged in before needing a new link (e.g. 30 days)?

**A.** Ninety days.

**Q29.** If someone asks for a login link with an email that isn't a member, is it right to send nothing and show the same response as for members?

**A.** Yes. Send nothing, and give exactly the same reply, so nobody can find out who's in the club.

**Q30.** Do any members share an email address (such as couples), and if so how should they be handled?

**A.** Every member has their own address, so a second member with the same one is refused. Addresses are compared ignoring case and spaces.

**Q31.** Do you already have a member list you need to import in bulk, or will organisers add people one at a time?

**A.** I haven't thought about that. Your call.

**Q32.** Should members be able to update their own name, phone number or email, or only organisers?

**A.** I haven't thought about that. Your call.

**Q33.** Do trips need any other details such as a description, meeting point, difficulty or cost, which should also appear in emails?

**A.** I haven't thought about that. Your call.

**Q34.** Do trips ever involve payment or a deposit that affects whether a place is confirmed?

**A.** No. Money and reservations are the trip organiser's business, not the tool's.

**Q35.** Can members bring guests who aren't club members, and do guests take up places?

**A.** Yes, one guest per member per trip. The guest is named and takes a place: send `guest_name` with the sign-up. Partners come along, and more than one would crowd members out.

**Q36.** What time zone should times in emails be shown in (e.g. UK time with summer time), and is the club based in one place?

**A.** The club's own time zone, set once as `timezone` in `config.json` (`Europe/London` if it's not set). Everyone is in one place, and "9:00" must mean 9:00.

**Q37.** Should there be a limit on how long the waiting list can be?

**A.** I haven't thought about that. Your call.

**Q38.** When a place frees up very close to the trip (say within a few hours), should the next person still be moved up automatically even though they may not be able to make it?

**A.** No. In the last 24 hours nobody is moved up automatically. Everyone waiting is emailed and the first to accept gets it. Someone moved up an hour before may never see it, and the seat goes empty.

**Q39.** Are there any rules giving some people priority for places, such as newer members, trip leaders or those who missed out before?

**A.** No. First come, first served.

**Q40.** Do organisers need a record of who signed up or dropped out and when, for settling disputes?

**A.** Yes. Anything an organiser does for someone else, or to a trip, is recorded with who and when, and organisers can read it at `GET /log`. When a member says "I never dropped out", someone has to be able to check.

**Q41.** When one member holds two places (themselves and a guest) and only one place is free, what should happen: wait until two are free, give the member the place without the guest, or let the next single person go ahead?

**A.** Let the next single person go ahead. The pair stays first in line and moves up when two places are free, because an empty seat is worse than a skipped turn.

**Q42.** Can a member who already has a place or is waiting add or remove a guest later, without dropping out and losing their own spot?

**A.** I haven't thought about that. Your call.

**Q43.** In the last 24 hours, if nobody has accepted a freed place yet, can a member who isn't on the waiting list sign up and take it, or is it reserved for those waiting until the trip starts?

**A.** The offer stays open to those waiting until the trip starts. I haven't thought about whether someone who isn't waiting can sign up and take it. Your call.

**Q44.** If someone is waiting in the last 24 hours and the freed place arises between, say, midnight and the start, is it enough to email everyone at once and leave the offer open until the trip starts, with no expiry or decline step?

**A.** Yes, the offer just stays open until the trip starts. If the place is still empty a set number of hours before the start, the trip's organisers are emailed; that's `empty_place_alert_hours` in the config, 6 unless changed.

**Q45.** Which of these should email the member who did it themselves, as confirmation: signing up, joining the waiting list, and dropping out?

**A.** I haven't thought about that. Your call.

**Q46.** If an organiser changes a trip's date or time, should everyone going and waiting be emailed, keep their places, and get a fresh reminder for the new date? Or would you want them to have to re-confirm?

**A.** I haven't thought about that. Your call.

**Q47.** Should organisers be emailed when someone drops out within the last 24 hours, and if so, all organisers or only the one who created the trip?

**A.** I haven't thought about that. Your call.

**Q48.** May an organiser deliberately add someone to a full trip (over the limit), or should they have to raise the number of places first?

**A.** I haven't thought about that. Your call.

**Q49.** When an organiser signs up someone for a full trip, or adds them while others are waiting, should that person join the back of the queue like anyone else?

**A.** Yes, they join the back of the waiting list like anyone else. First come, first served, whoever does the signing up.

**Q50.** Should a trip have a meeting point or description that organisers can set and that appears in the reminder email? If so, which details do your reminders usually need?

**A.** I haven't thought about that. Your call.

**Q51.** When a member drops out, should their guest always be dropped too, and can a guest ever go on the trip without the member?

**A.** Yes, the guest always leaves when the member leaves. A guest never goes on the trip or holds a place without the member.

**Q52.** Should organisers count as ordinary participants, able to take a place under the same rules, and should they see the full names and phone numbers even when not on the trip?

**A.** I haven't thought about organisers taking places as participants. Your call. Yes, organisers see full names and phone numbers whether or not they're on the trip; those are for organisers only.

**Q53.** Should the guest's name be shown to other members with a place (e.g. as "Sam T."), or only to organisers?

**A.** I haven't thought about that. Your call.

**Q54.** If the last remaining organiser is removed or removes themselves, should that be refused so the club can't be locked out?

**A.** I haven't thought about that. Your call.

**Q55.** Should the reminder and other emails tell members how to drop out by pointing to a website link? If so, what address should it use?

**A.** The reminder must say how to drop out. I haven't thought about whether that's a website link or what address it uses. Your call.
