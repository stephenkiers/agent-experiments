# Questions put to the client, and the client's answers

**Q1.** When a place frees up on a full trip, should the first person waiting get it automatically, or be offered it and have to confirm (and if so, how long do they have)?

**A.** Automatically. The first person waiting gets the place and is emailed. It's fair, and it's no work for the organiser.

**Q2.** If places are offered or filled from the waiting list close to the trip, is there a cut-off time before the start after which nobody is moved up automatically?

**A.** Yes. In the last 24 hours nobody is moved up automatically, because someone moved up an hour before may never see it and the seat goes empty. Everyone waiting is emailed, and the first to accept with `POST /trips/{id}/accept` gets it.

**Q3.** Is there a deadline for dropping out, and if someone tries after it, should they be refused, or allowed but flagged to the organisers?

**A.** I haven't thought about that. Your call.

**Q4.** Is there a deadline or opening time for signing up, or can members sign up any time until the trip starts?

**A.** Any time until the trip starts. After that, sign-up is refused.

**Q5.** How long before a trip should the reminder be sent (for example 24 hours, 48 hours, or a week), and should there be more than one?

**A.** One reminder, two days before, at 9:00 club time. Two days leaves time to fill a freed place before the last 24 hours start.

**Q6.** Should people on the waiting list get a reminder or any other message before the trip, or only those with a place?

**A.** Only people with a place get the reminder.

**Q7.** If someone gets a place after the reminder has already gone out, should they get the reminder immediately?

**A.** Yes. Send it to them at once, one time.

**Q8.** If a trip's date or time is changed, who should be emailed (going, waiting, or both), and should a new reminder be sent for the new time even if one already went?

**A.** I haven't thought about that. Your call.

**Q9.** Which other changes to a trip, such as the title or number of places, should email the people signed up?

**A.** I haven't thought about that. Your call.

**Q10.** If an organiser reduces the places below the number already going, should the last to sign up be moved to the front of the waiting list, or should everyone keep their place, or should the change be refused?

**A.** Everyone keeps their place, and nobody is removed. The trip is over-full, takes no more sign-ups, and the organiser sorts it out, because the tool doesn't throw anyone off a trip by itself.

**Q11.** If an organiser increases the places, should waiting people be moved up automatically in order, with an email to each?

**A.** Yes. They move up by the normal rules, and each one gets an email.

**Q12.** When a trip is cancelled, who gets an email, and should cancelled trips still appear in the trip list (marked as cancelled) or be hidden?

**A.** Everyone signed up or waiting gets an email. The trip stays in the list marked cancelled, with `"cancelled": true`, because a trip that vanishes makes people phone.

**Q13.** Should members get a confirmation email for their own actions (signing up, joining the waiting list, dropping out), or only for things done by others or automatically?

**A.** I haven't thought about that. Your call.

**Q14.** Should organisers be emailed about anything, such as a late dropout, a trip filling up, or a free place with nobody waiting?

**A.** I haven't thought about that. Your call.

**Q15.** Can organisers add or remove a particular member on a trip themselves, for example when someone phones in, and can they exceed the places limit when doing so?

**A.** Yes. Some members phone, so an organiser can sign a member up or drop them out by sending `member_id`, and the member is emailed. As for going over the places limit, I haven't thought about that. Your call.

**Q16.** Can members be on overlapping trips or any number of upcoming trips, or is there a limit?

**A.** I haven't thought about that. Your call.

**Q17.** If someone drops out and then signs up again, do they go to the back of the queue as normal?

**A.** Yes, they go to the back.

**Q18.** When a member is deleted, should they be taken off all upcoming trips (letting waiting people move up), and should their name stay in the records of past trips?

**A.** They're not deleted, they're switched off, because the club wants its trip history. Their places on future trips are freed and passed on to people waiting, and past trips still show them.

**Q19.** When a member is removed, should they get an email about it?

**A.** No. The removed member gets no email.

**Q20.** Should organisers be able to see the list of all members, and edit a member's name, phone or email?

**A.** I haven't thought about that. Your call.

**Q21.** Can organisers make other members organisers or remove that role, and should the last organiser be protected from being removed?

**A.** I haven't thought about that. Your call.

**Q22.** Should members see who else is going on a trip (names only, say), or only the number of places taken?

**A.** A member who has a place sees the others going as first name and initial, like "Mary O.", in a `going` list. A member without a place sees only how many are going. Phone numbers and full names are for organisers only, so they don't get around.

**Q23.** Should members be able to see their own status on each trip (going, waiting and position, or not signed up) and a list of their own trips?

**A.** Yes, a member sees their own state on a trip in `me`: going, waiting with their position, offered, or none. They aren't shown how long the waiting list is or who's on it. As for a list of their own trips, I haven't thought about that. Your call.

**Q24.** Should past trips still appear in the trip list, or only upcoming ones?

**A.** Only upcoming ones, soonest first. Past trips are left out unless someone asks for them.

**Q25.** Once a trip has started, should all changes to sign-ups and trip details be locked, even for organisers?

**A.** For members, yes. Nobody can sign up or drop out once a trip has started, and they're told plainly that it has started. For organisers, I haven't thought about that. Your call.

**Q26.** Can organisers create a trip with a start time in the past, for example to record it?

**A.** I haven't thought about that. Your call.

**Q27.** Do trips need any more details than title, start time and places, such as meeting point, description, difficulty or leader?

**A.** I haven't thought about that. Your call.

**Q28.** Should the leader or organiser of a trip count towards the limited places?

**A.** I haven't thought about that. Your call.

**Q29.** Can members bring guests or non-members, and if so, do guests take up places?

**A.** Yes. A member can bring one named guest per trip, sent as `guest_name`, and the guest takes a place. Partners come along, and more than one guest would crowd members out.

**Q30.** How long should a login link stay valid, and should it work only once?

**A.** Seven days, and it can be used more than once. Members open mail days late and click twice, and nothing here is worth stealing.

**Q31.** Once logged in, how long should a member stay logged in before needing a new link?

**A.** Ninety days.

**Q32.** If someone asks for a login link with an email that isn't a member's, should the service silently say OK without sending anything (recommended for privacy)?

**A.** Yes. The reply should be exactly the same whether or not the address belongs to a member. Otherwise anyone can find out who's in the club.

**Q33.** The club is in which time zone, so that emails show trip times in local time?

**A.** Everything is in the club's own time zone, set once as `timezone` in `config.json`. It's Europe/London unless changed. Everyone is in one place, so "9:00" must mean 9:00.

**Q34.** Should reminders or other emails include any particular information or wording, such as organiser contact details or a link to the trip?

**A.** The reminder must say how to drop out. All mail is plain text, and replies go to the trip's contacts by name, never a no-reply address, because they reply to emails and a person must get it. Ask me about specifics.

**Q35.** Should there be quiet hours when reminders or waiting-list emails are not sent, such as overnight?

**A.** I haven't thought about that. Your call.

**Q36.** Do you need attendance recording or a history of who dropped out late or didn't turn up?

**A.** I haven't thought about that. Your call.

**Q37.** Do you need an export of a trip's attendee list, for example as a spreadsheet for the walk leader?

**A.** I haven't thought about that. Your call.

**Q38.** Do walkers need to give emergency contact or medical details for trips, and if so, who should be able to see them?

**A.** I haven't thought about that. Your call.

**Q39.** Are there fees or payments for trips that affect whether someone's place is confirmed?

**A.** No. Money and reservations are the trip organiser's business, not the tool's.

**Q40.** Is there an existing member list you want imported in bulk, or will organisers add the 200 members one at a time?

**A.** I haven't thought about that. Your call.

**Q41.** Who are a trip's "contacts" that replies should go to, how are they set (for example a `contacts` list of member ids on the trip, defaulting to the organiser who created it), and can members see them?

**A.** The contacts are chosen from the organisers. Keep them as a `contacts` list of organiser member ids on the trip, starting as the organiser who made it and changed with `PATCH /trips/{id}`. Replies go to all of them, and if none is left, to the `club_contact` address in the config. Whether members can see them, I haven't thought about that. Your call.

**Q42.** Each email file has only `to`, `subject`, `body` and `kind`, so how should replies reach the contacts: an extra `reply_to` field with their addresses, their names and email addresses written in the body, or both?

**A.** Add a `reply_to` field to each mail file, as a list of the contacts' addresses, because they reply to emails and a person must get it. Whether to also write them in the body, I haven't thought about that. Your call.

**Q43.** If a member bringing a guest is first in the queue and only one place is free, should they keep waiting while the next person who fits moves up, hold up the queue until two places are free, or be offered the single place without the guest?

**A.** They keep waiting and stay first in line. The next person who needs only one place moves up ahead of them, because an empty seat is worse than a skipped turn.

**Q44.** Can a member add, change or remove their guest after signing up (and if so, through which call), and what happens to someone who already has a place and wants to add a guest when the trip is full?

**A.** Adding a guest later is a second `POST /trips/{id}/signup` with `guest_name`. If the trip is full, it's refused with a plain message and the booking stays as it was, because a guest never waits alone. As for changing or removing a guest, I haven't thought about that. Your call.

**Q45.** In the last 24 hours, while a freed place is still unclaimed and people are waiting, can someone not on the waiting list take it by signing up, or is it reserved for those waiting?

**A.** I haven't thought about that. Your call.

**Q46.** In the last 24 hours, should someone who joins the waiting list after the offer emails went out also be able to accept a place that is still free?

**A.** I haven't thought about that. Your call.

**Q47.** Where should `config.json` with the `timezone` setting live: next to `server.py`, or inside `DATA_DIR`?

**A.** Inside `DATA_DIR`, as `DATA_DIR/config.json`, not in code. The numbers will be argued about at the next committee meeting.

**Q48.** How should someone ask for past trips, for example `GET /trips?past=true`, and should that return only past trips or past and upcoming together?

**A.** I haven't thought about that. Your call.

**Q49.** What exact shape should `me` take for the screen builder, for example `{"status": "waiting", "position": 2}`, and should it appear in the trip list as well as on a single trip?

**A.** Yes, `me` is like `{"status": "waiting", "position": 2}`, where the status is going, waiting, offered or none, and `position` is there only when waiting. As for showing it in the trip list too, I haven't thought about that. Your call.

**Q50.** The reminder must say how to drop out, but there are no screens yet, so what wording or web link should it use?

**A.** I haven't thought about that. Your call.

**Q51.** Besides the title, start time and drop-out instructions, is there anything specific the reminder or other emails must include, such as the club's name, a sign-off or a meeting point?

**A.** I haven't thought about that. Your call.

**Q52.** Should other members with a place see a guest in the `going` list, and if so how (for example "Sam P." or "guest of Mary O.")?

**A.** I haven't thought about that. Your call.

**Q53.** Can a switched-off member be switched back on, for instance when an organiser adds the same email address again, with their old history restored?

**A.** I haven't thought about that. Your call.

**Q54.** If a trip is moved to a new date, should people keep their places and queue positions, and is there anything they must be told or asked to do to confirm they can still come?

**A.** I haven't thought about that. Your call.

**Q55.** Can a cancelled trip ever be reinstated, or would the organiser simply create a new one?

**A.** I haven't thought about that. Your call.
