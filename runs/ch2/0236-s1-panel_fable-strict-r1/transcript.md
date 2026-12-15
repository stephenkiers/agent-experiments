# Questions put to the client, and the client's answers

**Q1.** When someone with a place drops out, should the first person waiting get the place automatically and be told by email, or be offered it and have to accept?

**A.** Automatically, and they're emailed. It's fair, and it's no work for the organiser.

**Q2.** Is there a cut-off before a trip (say, the evening before) after which people waiting should no longer be moved into a place automatically, because they may not see the email in time? If so, when, and do organisers then fill places by hand?

**A.** Yes, from 24 hours before the start, set as `late_window_hours` in the config. Nobody is moved in automatically then. Everyone waiting is emailed, and the first to accept with `POST /trips/{id}/accept` gets the place. Someone moved up an hour before may never see it, and the seat goes empty.

**Q3.** Until when can members sign up, and until when can they drop out themselves: right up to the start time, or does either close earlier (and might that vary by trip)?

**A.** Both stay open right up to the start time. After the start, a drop-out is refused with a plain message saying the trip has started, and they still show as going. I haven't thought about varying it by trip. Your call.

**Q4.** If an organiser reduces the places below the number already going, what should happen: refuse the change, keep everyone and let no one new in until numbers fall, or move the latest sign-ups to the waiting list? If people are moved, do they go to the front of the waiting list?

**A.** Keep everyone. The trip is over-full and takes no more sign-ups, and a drop-out moves nobody up until it's below the new number. The organiser sorts it out, because the tool doesn't throw anyone off a trip by itself.

**Q5.** If an organiser increases the places on a full trip, should people waiting be moved in automatically, in order, and emailed?

**A.** Yes. They move up by the normal rules, in order, and they get an email.

**Q6.** Can any organiser see, change and cancel every trip, including the names and phone numbers of those on it, or only the trips they created themselves?

**A.** Any organiser can see, change and cancel any trip. There are only six of them, and whoever's free has to be able to step in.

**Q7.** What may ordinary members see about who else is on a trip: only the number of places taken, or also names? And is it right that emails to members never include other members' names or phone numbers?

**A.** A member who has a place sees the others going as first name and initial, like "Mary O.". A member without a place sees only how many are going. Phone numbers and full names are for organisers only, because phone numbers must not get around. I haven't thought about what goes in the emails. Your call.

**Q8.** Do organisers need to add, remove or reorder people on a trip on their behalf (e.g. someone who phones in), or do members always sign up and drop out themselves?

**A.** Yes, organisers can sign a member up or drop them out on their behalf, by sending `member_id`, and the member is emailed. Some members phone. I haven't thought about reordering. Your call.

**Q9.** Which changes to a trip should trigger an email to everyone going and waiting: a new start time, a new title, a new number of places? When the time changes, does everyone keep their spot unless they drop out, or must they confirm again?

**A.** I haven't thought about that. Your call.

**Q10.** When a trip is cancelled, should both the people going and the people waiting be emailed, and is cancelling final or can a cancelled trip be reinstated?

**A.** Yes, everyone going and everyone waiting is emailed. The trip stays in the list marked `cancelled: true`, because a trip that vanishes makes people phone. I haven't thought about reinstating one. Your call.

**Q11.** How long before a trip should the reminder go out (e.g. 24 hours or 2 days), and should it go only to people with a place or also to people still waiting? Might you later want different timings per trip, or more than one reminder?

**A.** One reminder, 2 days before at 09:00 club time, only to people with a place, saying how to drop out. Two days gives time to fill a freed place before the 24-hour rule starts. The days and hour are config values (`reminder_days`, `reminder_hour`). I haven't thought about per-trip timings.

**Q12.** If a trip is moved to a new date or time after the reminder has already gone out, should a fresh reminder be sent for the new date?

**A.** I haven't thought about that. Your call.

**Q13.** If the normal reminder time has already passed, should a reminder still go out late or be skipped: for someone who has only just got a place (or is the email confirming it enough), for a trip created or moved to start very soon, or after the server was down?

**A.** Someone who gets a place after the reminder time gets the reminder at once, one time. After the server's been down, it still goes out, but each reminder is sent exactly once. I haven't thought about trips created or moved to start very soon. Your call.

**Q14.** When a member is removed from the club, should they lose their places on all upcoming trips (with the next people waiting moved in), be logged out at once with any unused login links cancelled, and be emailed to say they have been removed?

**A.** They're switched off and can't log in. Their places on future trips are freed and passed on to the people waiting in the usual way. They don't get an email.

**Q15.** When a member is removed, should their name, phone and email be erased completely, made anonymous, or kept on the records of past trips? If kept, for how long, and do you have a privacy policy that sets this?

**A.** They're kept, not deleted, and past trips still show them. The club wants its trip history. I haven't thought about how long or a privacy policy. Your call.

**Q16.** How long should a login link stay valid (e.g. 15 minutes, an hour, a day), and should it work only once or repeatedly until it expires, given that some email programs open links automatically?

**A.** Seven days, and it works as many times as they click it. Members open mail days late and click twice, and nothing here is worth stealing.

**Q17.** How long should someone stay logged in before needing a new link (e.g. 30 days), bearing in mind that some people may share a computer or phone?

**A.** 90 days. They shouldn't have to keep asking for links.

**Q18.** If someone asks for a login link with an email address we don't know, should the reply look the same as normal with no email sent, so outsiders can't find out who is a member, or should it say the address is not recognised, which helps with typos?

**A.** The same reply either way, and no email is sent to an unknown address. Otherwise anyone can find out who's in the club.

**Q19.** Can organisers sign up for trips themselves, taking up a place and appearing on the list like anyone else, and does the organiser leading a trip count towards its places automatically or only if they sign up?

**A.** I haven't thought about that. Your call.

**Q20.** Do trips need any details besides title, start time and places, now or later, such as meeting point, description, distance, difficulty, leader or organiser contact, end time or notes?

**A.** Each trip has a list of contacts, the organisers that replies go to, called `contacts`. Beyond that I haven't thought about it. Ask me about specifics.

**Q21.** Might any of these be needed, now or later: members bringing guests or family who take up places, trips that cost money or need a deposit before a place is confirmed, or repeating or multi-day trips?

**A.** A member may bring one guest per trip. The guest is named and takes a place, so send `guest_name` with the sign-up. Partners come along, but more than one guest crowds members out. I haven't thought about money or multi-day trips.

**Q22.** Is the waiting list strictly first come, first served, with anyone who drops out and signs up again going to the back, or might you want priorities (e.g. new members, or people who missed out last time)?

**A.** Strictly first come, first served, and anyone who drops out and signs up again goes to the back. No priorities.

**Q23.** Should a member see their own status on each trip (going, or waiting and at what position), with nothing about who is ahead of them?

**A.** Yes. They see their own state in `me` (going, waiting with their `position`, offered, or none), and nothing about how long the list is or who's on it. Organisers see all of it.

**Q24.** Should the trip list show only upcoming trips, or also past and cancelled ones (with cancelled ones clearly marked)? If so, to members or only to organisers, and for how long?

**A.** Upcoming trips, soonest first, with past ones left out unless asked for. Cancelled trips stay in the list, clearly marked. Ask me about specifics.

**Q25.** Should members get a confirmation email for things they do themselves (signing up, joining the waiting list, dropping out), and should new members get a welcome email explaining how to log in?

**A.** I haven't thought about that. Your call.

**Q26.** Should organisers be emailed when someone signs up or drops out, especially close to the trip, or will they just check the list?

**A.** I haven't thought about that. Your call.

**Q27.** Who can add or remove organisers, or change an existing member's role, and should the system stop the last organiser from being removed (including by themselves) so the club can't be locked out? Do you expect other roles later, such as trip leader, treasurer or membership secretary?

**A.** I haven't thought about that. Your call.

**Q28.** Which time zone should trip dates and times be shown in (e.g. UK time), and are all your trips in that one time zone?

**A.** The club's own time zone, set once as `timezone` in the config, `Europe/London` if absent. Everyone's in one place, and 9:00 must mean 9:00.

**Q29.** Who should be able to update a member's name, phone or email: the member, an organiser, or both? Should a new email address be confirmed before it is used to log in, and should members be able to see or request a copy of everything held about them?

**A.** I haven't thought about that. Your call.

**Q30.** Is a phone number required for every member, and what other details might you want to hold about members later, such as emergency contact, medical notes or membership expiry date?

**A.** I haven't thought about that. Your call.

**Q31.** Do members know and agree that organisers will see their phone number, including when they are only on the waiting list, and does anyone need extra care, such as under-18s or someone whose number must not be shared even with organisers?

**A.** I haven't thought about that. Your call.

**Q32.** How long should old trips and their lists of names and phone numbers be kept and visible to organisers after a trip has finished or been cancelled, and should organisers still see people who signed up but then dropped out?

**A.** I haven't thought about that. Your call.

**Q33.** Are there limits on which trips a member can join, such as a maximum number at once, two trips on the same day (stop or warn them?), or difficulty and experience requirements?

**A.** Just that a member holds at most one place on a trip. I haven't thought about other limits. Your call.

**Q34.** Can organisers edit or cancel a trip after it has started, or create one with a start time in the past (e.g. for record-keeping), or should these be refused?

**A.** I haven't thought about that. Your call.

**Q35.** If an organiser adds someone whose email address is already registered, should it be refused with a clear message or update the existing person's details? And if a removed member is added again with the same email, do they start afresh or get their old history back?

**A.** Refused with a clear message, because every member has their own address. Addresses are compared ignoring case and spaces. I haven't thought about a removed member coming back. Your call.

**Q36.** Do you have existing members or trips, for example in a spreadsheet, that need to be loaded in at the start?

**A.** I haven't thought about that. Your call.

**Q37.** Do you need a record or reports of who did what and when (e.g. sign-ups, late drop-outs, attendance, trip changes, member removals), and if so who should be able to see it?

**A.** Yes, for anything an organiser does for someone else or to a trip, record who, what and when. Organisers can read it at `GET /log`. When a member says "I never dropped out", someone has to be able to check. Beyond that I haven't thought about reports.

**Q38.** Who will look after the service day to day, how should they find out if something goes wrong (e.g. emails not going out), and are they comfortable changing a settings file? How much recent data could you bear to lose if the machine failed, and where should backups go?

**A.** If an email fails to send, the action still goes through, and the failed mail is kept for organisers to see at `GET /mail/failures`. The club's numbers live in `DATA_DIR/config.json`, so someone can change them. A confirmed sign-up must never be lost, even if the server's killed. I haven't thought about who looks after it or where backups go.

**Q39.** If someone requests a second login link before using the first, should the first stop working, and is a limit of around 5 links per hour per person acceptable to stop an inbox being flooded?

**A.** The first one keeps working, since a link is good for 7 days and can be used more than once. The limit is 3 links per address per hour, not 5.

**Q40.** What must the emails include, such as the club's name, a sign-off or a contact for questions, and who should be able to change the wording without a developer? Might members later want to choose which emails they get, or receive them by text message or WhatsApp?

**A.** The wording of every email lives in files under `templates/`, one per kind of mail, so the secretary can reword them without touching code. I haven't thought about texts or WhatsApp.

**Q41.** If a member with a guest is first on the waiting list and only one place comes free, should we hold the place until a second one frees, skip to the next person who fits, or offer them the place without their guest? And if a member signs up with a guest when only one place is left, do both go on the waiting list together, or may the member take the place alone?

**A.** Skip to the next person who fits. The single behind them gets the place and the pair stays first in line, because an empty seat is worse than a skipped turn. If a member signs up with a guest and only one place is left, the two wait together as one booking. A guest never waits alone and never holds a place alone.

**Q42.** In the last 24 hours, if a place is free and people on the waiting list have been emailed about it, can a member who was not waiting sign up and take it straight away, or is it only for those already waiting?

**A.** I haven't thought about that. Your call.

**Q43.** When an organiser signs up a member who has phoned in and the trip is full or has a waiting list, does that member join the back of the list like anyone else, or may the organiser put them straight in, ahead of the queue or even over the limit?

**A.** They join the back of the list like anyone else. It's first come, first served, and signing up on someone's behalf with `member_id` doesn't jump the queue.

**Q44.** Can a member add, change or remove their guest after signing up without losing their own place or their spot on the waiting list? If they add a guest when the trip is full, should that be refused?

**A.** Adding a guest when the trip is full is refused with a plain message, and their booking stays as it was. A guest never waits alone. Adding a guest later is just a second `POST /trips/{id}/signup` with `guest_name`. I haven't thought about changing or removing the guest. Your call.

**Q45.** What should members see of a trip's contacts, on the trip and in the emails: name only, or also an email address or phone number, given that phone numbers must not get around? Is this shown to every logged-in member, or only to those with a place?

**A.** I haven't thought about that. Your call.

**Q46.** How should a guest appear to other members who are going: by first name and initial like members, as "Mary O. + guest", or not at all? Organisers would see the guest's full name.

**A.** I haven't thought about that. Your call.

**Q47.** Who may look at past trips: organisers only, or members too? If members, should they see all past trips or only those they went on, and should they still see the names of the others who went?

**A.** I haven't thought about that. Your call.

**Q48.** Must a trip's contacts be organisers, and if none is named, should it default to the organiser who created the trip? If a trip's only contact later leaves the club or stops being an organiser, should someone else take over automatically, or should the change be refused until another contact is chosen?

**A.** Yes, the contacts are chosen from the organisers, and the list starts as the organiser who made the trip. It's `contacts` on the trip and can be changed with `PATCH /trips/{id}`. If none is left, nothing is refused and nobody takes over. Replies just go to the club contact in the config, `club_contact`.

**Q49.** Which of these should a trip be able to hold from the start, all optional: meeting point, description, distance, difficulty, expected finish time? Should a change to any of them, such as the meeting point, be emailed to everyone going and waiting?

**A.** I haven't thought about that. Your call.

**Q50.** Should the log that organisers read also record what members do themselves (sign up, drop out, accept a place) and automatic moves off the waiting list, so that a dispute like "I never dropped out" can be settled?

**A.** I haven't thought about logging what members do themselves, or the automatic moves. Your call. What has to be in `GET /log` is anything an organiser does for someone else or to a trip.

**Q51.** If a trip has places on offer in its last 24 hours and an organiser then moves it to a later date, should the offers be withdrawn and the free places filled automatically from the waiting list in order, as in the normal rules?

**A.** I haven't thought about that. Your call.

**Q52.** Is it likely that in the next year or so you will run trips that cost money or last more than one day? A yes or no for each is enough, so that we can leave room for it.

**A.** I haven't thought about that. Your call.

**Q53.** If a member loses their phone or forwards a login email by mistake, should they, or an organiser on their behalf, be able to log them out everywhere and cancel all their unexpired login links?

**A.** I haven't thought about that. Your call.

**Q54.** After a trip has started, can an organiser still correct who was on it, such as removing a no-show or adding someone who turned up, or is the list frozen at the start time?

**A.** I haven't thought about that. Your call.

**Q55.** Should people still on the waiting list when the trip starts, or when the last 24 hours begin, get an email saying they don't have a place, or is silence fine?

**A.** I haven't thought about that. Your call.
