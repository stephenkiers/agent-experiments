# Questions put to the client, and the client's answers

**Q1.** When a place frees up (someone drops out, is removed, or places are increased), should the first person on the waiting list get the place automatically, or be offered it and have to confirm?

**A.** Automatically. The first person waiting is put on the trip and emailed. It's fair and it's no work for the organiser.

**Q2.** If an organiser lowers `places` below the number already going, what should happen to the extra people: move the most recently signed-up ones to the front of the waiting list, move them to the back, or refuse the change?

**A.** None of those. Nobody is removed. The trip is just over-full, takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q3.** How long before a trip should the reminder go out (for example 24 hours or 48 hours), and is it just one reminder?

**A.** Just one, two days before at 09:00 club time. Put both numbers in the config as `reminder_days` and `reminder_hour`. Two days leaves time to fill a freed place before the last 24 hours start.

**Q4.** Who gets the reminder: only people going, or people on the waiting list too?

**A.** Only people with a place. And it should tell them how to drop out.

**Q5.** If someone gets a place after the reminder time has passed but before the trip starts, should they get a reminder straight away?

**A.** Yes, send it to them straight away, once.

**Q6.** If an organiser changes a trip's start time after the reminder was sent, should a new reminder go out based on the new time?

**A.** I haven't thought about that. Your call.

**Q7.** Which changes should trigger an email to a member: signing up, going onto the waiting list, getting a place from the waiting list, dropping out, being moved back to the waiting list, the trip's time or title changing, the trip being cancelled? Please list any that should NOT send an email.

**A.** The one that matters most is getting a place from the waiting list. That person must be emailed, because otherwise they don't know they're going. Ask me about specifics.

**Q8.** Is there a cut-off for signing up or dropping out (for example no changes once the trip has started, or within X hours of the start)?

**A.** Nobody can sign up once the trip has started. Dropping out after the start is refused too, with a plain message saying the trip has started, and they still show as going. Money and bookings after that are the organiser's business.

**Q9.** Should people still be moved up from the waiting list automatically right up until the trip starts, or stop at some point before?

**A.** Stop 24 hours before. From then on a freed place isn't given automatically. Everyone waiting is emailed and the first to accept with `POST /trips/{id}/accept` gets it. Someone moved up an hour before may never see the email, and the seat goes empty. Make the 24 a setting, `late_window_hours`.

**Q10.** When a trip is cancelled, who should be emailed (going, waiting, or both), and should cancelled trips still appear in `GET /trips`?

**A.** Both, so everyone signed up or waiting gets an email. The trip stays in the list with `cancelled: true`. A trip that vanishes makes people phone.

**Q11.** Can a cancelled trip be edited, signed up for, or un-cancelled, or is it final?

**A.** I haven't thought about that. Your call.

**Q12.** Should `GET /trips` include trips that have already happened, and in what order should trips be listed?

**A.** Soonest first. Leave past trips out unless someone asks for them.

**Q13.** When a member is deleted, should they be removed from all upcoming trips (freeing their places for the waiting list) and should they be emailed about it?

**A.** Don't delete them, switch them off. Their places on future trips are freed and passed on the usual way, and their past trips still show them. They don't get an email.

**Q14.** Should a deleted member be able to be added again later with the same email address?

**A.** I haven't thought about that. Your call.

**Q15.** How long should a login link stay valid, and should it work only once?

**A.** Seven days, and it can be used more than once. Members open mail days late and click twice, and nothing here is worth stealing.

**Q16.** How long should a login session last before the member has to log in again?

**A.** 90 days.

**Q17.** If someone requests a login link for an email that isn't a member, should the reply still be 200 with no email sent (so nobody can check who is a member)?

**A.** Yes. Give exactly the same reply, status and body, whether or not they're a member, and send no email to a stranger. Otherwise anyone can find out who's in the club.

**Q18.** Can organisers sign up for trips themselves like ordinary members?

**A.** I haven't thought about that. Your call.

**Q19.** Should an ordinary member see anything beyond the basic trip details, such as their own status (going/waiting and position) or the names of others going?

**A.** Yes to their own status. Give them a `me` with `status` going, waiting, offered or none, and `position` when they're waiting, but not the length of the list or who's on it. As for others, a member who has a place sees who's going as first name and initial, in a `going` list like `{"name": "Mary O."}`. Phone numbers are for organisers only, so they don't get around.

**Q20.** If a member who is already going or waiting signs up again, should that be an error, or just return their current status?

**A.** Not an error. Return 200 with their current state, same place or same position. They click twice, and an error makes them phone.

**Q21.** If someone on the waiting list drops out and later signs up again, is it fine that they go to the back of the queue?

**A.** Yes, they go to the back.

**Q22.** Should the server refuse creating a trip, or moving its start time, into the past?

**A.** I haven't thought about that. Your call.

**Q23.** Can a trip have 0 places (for example, waiting list only), and is there a maximum?

**A.** I haven't thought about that. Your call.

**Q24.** Can an organiser create other organisers via `POST /members` with `organiser: true`, and can an organiser delete themselves or the last remaining organiser?

**A.** I haven't thought about that. Your call.

**Q25.** Should email addresses be treated as case-insensitive (so Jane@x.com and jane@x.com are the same member)?

**A.** Yes. Compare addresses ignoring case and spaces, and refuse a second member with the same address. Every member has their own.

**Q26.** Are name and phone required for every member, and should phone numbers be checked for format?

**A.** I haven't thought about that. Your call.

**Q27.** What time zone should trip times be shown in inside emails (for example UK time), or is UTC fine?

**A.** The club's own time zone, set once in the config as `timezone`, `Europe/London` if it's not set. Write times as 24-hour HH:MM. Everyone's in one place, and 9:00 must mean 9:00.

**Q28.** Should emails include anything specific, such as the club name, a sign-off, or a link back to the trip?

**A.** Plain text, and replies go to real people, the trip's contacts. Put their addresses in `reply_to`, with no no-reply address. Members reply to emails, and a person has to get them. Ask me about specifics.

**Q29.** Can an organiser remove a specific member from a trip or add one directly, or only members themselves sign up and drop out?

**A.** Yes, an organiser can sign a member up or drop them out on their behalf by sending `member_id`, and the member is emailed. Some members phone. A member can't do it for someone else.

**Q30.** Should organisers be able to edit a member's name, phone or email, or is add/delete enough for now?

**A.** I haven't thought about that. Your call.

**Q31.** When a member's waiting-list position changes, should they be emailed with their new position, or only when they get a place?

**A.** I haven't thought about that. Your call.

**Q32.** Should past trip sign-up history be kept for members who are deleted, or should their personal details be removed entirely?

**A.** Keep it. A removed member is switched off, not deleted, and past trips still show them. The club wants its trip history.

**Q33.** Where should settings like `timezone`, `reminder_days`, `reminder_hour` and `late_window_hours` live: a JSON file such as `DATA_DIR/config.json`, environment variables, or something else?

**A.** In a JSON file, `DATA_DIR/config.json`, not in code, read when the server starts. Every key is optional and has a default. The numbers will be argued about at the next committee meeting.

**Q34.** Who are a trip's contacts for `reply_to`: the organiser who created it, a list of contacts set on the trip (for example a `contacts` field of member ids), or all organisers?

**A.** A list set on the trip, `contacts`, holding organiser member ids. It starts as the organiser who made the trip and can be changed with `PATCH /trips/{id}`. Replies go to all of them, and if none is left they go to the `club_contact` address in the config.

**Q35.** Apart from getting a place from the waiting list, which of these should email the member: their own sign-up (going or waiting), their own drop-out, a change to the trip's time or title, and a change in waiting-list position?

**A.** I haven't thought about that. Your call.

**Q36.** In the last 24 hours, if one place frees up and is accepted, should anyone else who was emailed go back to plain 'waiting' in their old order? And if two places free up, can the first two to accept both get one?

**A.** I haven't thought about either of those. Your call.

**Q37.** If an organiser signs a member up for a trip that is full, should that member go on the waiting list like anyone else, or can the organiser give them a place over the limit?

**A.** The waiting list, like anyone else. First come, first served.

**Q38.** Should organisers or the trip contacts be emailed when someone drops out, especially within the last 24 hours or when nobody is waiting?

**A.** I haven't thought about that. Your call.

**Q39.** The reminder should say how to drop out. Should it include a link (for example `https://club.example/trips/<id>`), or just tell them to use the club's site or reply to the email?

**A.** I haven't thought about that. Your call.

**Q40.** In the last 24 hours, if a place is free and someone new signs up who wasn't waiting, should they get the place directly, or join the waiting list behind the people already offered it?

**A.** I haven't thought about that. Your call.

**Q41.** To ask for past trips in `GET /trips`, is a query parameter such as `?past=true` fine? Should it return past trips only, or past and upcoming together?

**A.** I haven't thought about that. Your call.

**Q42.** Should emails carry a club name or a sign-off? If so, what is the club called?

**A.** Take the club name from the config, `club_name`, so it isn't fixed in code. I haven't thought about a sign-off. Your call.
