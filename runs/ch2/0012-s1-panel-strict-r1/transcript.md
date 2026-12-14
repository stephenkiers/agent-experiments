# Questions put to the client, and the client's answers

**Q1.** When a place frees up on a full trip (someone drops out or places are added), should the first person waiting be moved in automatically, or offered the place with a time limit to accept (and if so, how long)? Is the club likely to change this policy?

**A.** It goes straight to the first person waiting, and they get an email. That's fair and it's no work for the organiser. If an organiser raises the places while people are waiting, they move up by the same rule, with mail. I haven't thought about whether the club will change it.

**Q2.** Is there a cut-off before a trip after which members can no longer sign up or drop out, and what should happen to someone who needs to pull out after it (for example, allowed but flagged to the organiser)?

**A.** There's no cut-off before the trip. Sign-ups close when it starts. After the start, dropping out is refused with a plain message saying the trip has started, and they still show as going. Money and reservations are the organiser's business, not the tool's.

**Q3.** If a place frees up close to the trip (say the night before), should the first person waiting still be moved up automatically, even though they may not see the email in time? If not, what should happen to the free place?

**A.** No. In the last 24 hours nobody is moved up automatically, because someone moved up an hour before may never see it. Everyone waiting is emailed and the first to accept gets it, with `POST /trips/{id}/accept`. The 24 is `late_window_hours` in the config.

**Q4.** Can organisers add or remove a particular member on a trip on their behalf, for example someone who phones in or doesn't use email?

**A.** Yes. Some members phone. An organiser can sign someone up or drop them out by sending `member_id` in the body, and the member is emailed.

**Q5.** Is it strictly one place per member, or can members bring or sign up a guest, partner or child, so that one booking takes more than one place?

**A.** A member can bring one named guest per trip, and the guest takes a place. Partners come along, but more than one would crowd members out. Send it as `guest_name` on the sign-up, and it counts 2 in `places_taken`.

**Q6.** Do any members share an email address (such as couples or families), and if so does each need their own login and sign-up? As things stand, one login link could give access to more than one person's membership.

**A.** Every member has their own address. A second member with the same address is refused. Addresses are compared ignoring case and spaces.

**Q7.** If an organiser reduces places below the number already going, should the change be refused, should the last to sign up move to the front of the waiting list, or should everyone keep their place?

**A.** Everyone keeps their place, because the tool doesn't throw anyone off a trip by itself. The trip is just over-full and takes no more sign-ups, and the organiser sorts it out.

**Q8.** If a trip moves to a new date or time, should people keep their places and waiting positions or have to confirm again, and should a new reminder be sent even if one has already gone out?

**A.** I haven't thought about that. Your call.

**Q9.** How long before a trip should the reminder be sent, and will organisers want to change that per trip or send more than one?

**A.** One reminder, two days before, at 09:00 club time. That leaves time to fill a freed place before the 24-hour rule starts. The days and hour are `reminder_days` and `reminder_hour` in the config.

**Q10.** Should only those with a place get the reminder, or should people on the waiting list also get one (or a 'you didn't get a place' notice)?

**A.** Only people with a place get it, and it tells them how to drop out.

**Q11.** If someone signs up or is moved up after the reminder time has passed, should they get the reminder straight away?

**A.** Yes, they get it straight away, once.

**Q12.** Which trip changes should email people (date or time, title, number of places, cancellation, any other details), and should those on the waiting list hear about them as well as those going?

**A.** If a trip is cancelled, everyone signed up or waiting is emailed. The trip stays in the list with `cancelled: true`, because a trip that vanishes makes people phone. I haven't thought about the other changes.

**Q13.** Should members get a confirmation email for their own actions (signing up, joining the waiting list, dropping out), or only for changes made by others or by the system?

**A.** I haven't thought about that. Your call.

**Q14.** Should organisers be emailed when someone drops out or is moved up from the waiting list, and if so in which cases (for example only at short notice, and how short)?

**A.** I haven't thought about that. Your call.

**Q15.** Should ordinary members see who else is going or waiting on a trip (names only), or nothing beyond the counts?

**A.** A member with a place sees the others going as first name and initial, like "Mary O." A member without a place sees only how many are going. Phone numbers have to stay private.

**Q16.** Should ordinary members ever see other members' phone numbers or email addresses, for instance to arrange lifts or contact a trip leader, or should those stay with organisers?

**A.** No. Phone numbers and full names are for organisers only. Phone numbers must not get around.

**Q17.** Should members be able to see their own status and waiting-list position when viewing trips?

**A.** Yes, but only their own state, as `me` with a `status` of going, waiting, offered or none, plus `position` when waiting. They don't see how long the list is or who's on it.

**Q18.** Which club rules about sign-ups do you expect to change or vary from trip to trip, such as a drop-out deadline, a sign-up opening date or a booking limit?

**A.** The club's numbers go in `DATA_DIR/config.json`, not in the code, because they'll be argued about at the next committee meeting. Ask me about specifics.

**Q19.** Should the waiting list stay strictly first come, first served, or might you later give priority to some people (such as those who missed out last time) or let organisers reorder it?

**A.** First come, first served, and a member can see where they stand. I haven't thought about priority or letting organisers reorder it.

**Q20.** Is there any limit on how many upcoming trips a member can hold places on, or any rule about overlapping trips?

**A.** I haven't thought about that. Your call.

**Q21.** Do trips need more than a title, start time and places, now or soon (such as meeting point, description, difficulty, end date or cost), that members should see or get in the reminder?

**A.** I haven't thought about that. Your call.

**Q22.** Are trips likely to need payments or deposits later, so that a place might be held as unconfirmed until paid?

**A.** I haven't thought about that. Your call.

**Q23.** Times are given to the server in UTC: what time zone should emails show them in (for example UK time with summer time)?

**A.** Everything is shown in the club's own time zone, set once as `timezone` in the config, `Europe/London` if it's left out. Times are written as 24-hour HH:MM. Everyone is in one place, so "9:00" has to mean 9:00.

**Q24.** Can every organiser see and manage every trip and member, or are narrower roles needed, such as a leader who can only manage their own trips and see the details of people on them?

**A.** Any organiser can do anything on any trip. Each trip has a list of `contacts` chosen from the organisers, and replies go to them.

**Q25.** Can any organiser add other organisers or remove organiser rights, including from the first one, as long as the last remaining organiser can't be removed?

**A.** I haven't thought about that. Your call.

**Q26.** Can organisers also sign up for trips as ordinary participants, taking up places?

**A.** I haven't thought about that. Your call.

**Q27.** When a member is removed, should they be logged out immediately, have unused login links cancelled and be taken off all upcoming trips (with waiting people moved up), and should they be emailed about it?

**A.** They're switched off, not deleted, so they can't log in. Their places on future trips are freed and passed on to people waiting by the normal rules. They don't get an email.

**Q28.** When a member leaves or is removed, should their details and trip history be kept or erased, how long should these and past trip records be kept, and can they be added back with the same email?

**A.** Kept. They're switched off rather than deleted, and past trips still show them, because the club wants its history. I haven't thought about how long to keep things or about adding them back.

**Q29.** Only organisers would add members (no self-registration), and a login request from a non-member's email would send nothing but get the same reply, so outsiders can't tell who is in the club. Is that right?

**A.** Yes, on both points. Only an organiser adds members, with `POST /members`, because open sign-up invites strangers. A link request gives the same reply whether or not the address belongs to a member, so nobody can find out who's in the club.

**Q30.** How long should an emailed login link stay valid (bearing in mind some members may not check email promptly), and should it work only once?

**A.** Seven days, and it can be used more than once. Members open mail days late and click twice, and nothing here is worth stealing.

**Q31.** How long should a member stay logged in before needing a new link, and should there be a log out, including 'log out everywhere' for a lost phone?

**A.** Ninety days. I haven't thought about logging out.

**Q32.** Can members view and correct their own name, phone and email, or must an organiser do it (at least for the login email, given the takeover risk)?

**A.** I haven't thought about that. Your call.

**Q33.** Do you need a history of who signed up, dropped out, was moved up or was changed (members, organiser rights, trips), by whom and when, for example to settle disputes or spot no-shows?

**A.** Yes, for anything an organiser does for someone else or to a trip. Record who did it and when, and let organisers read it at `GET /log`. When a member says "I never dropped out", someone has to be able to check.

**Q34.** Should the trip list members see include past and cancelled trips, or only upcoming ones?

**A.** Upcoming trips, soonest first. Past ones are left out unless asked for. Cancelled trips stay in the list, marked cancelled.

**Q35.** Should all members be emailed when a new trip opens for sign-ups?

**A.** I haven't thought about that. Your call.

**Q36.** If the server was down when a reminder was due, should it be sent late on restart as long as the trip hasn't started?

**A.** Each reminder is sent exactly once, whatever happens with restarts. So yes, it goes out on restart if it hasn't been sent.

**Q37.** Who will keep the service running and deal with problems such as emails not being sent?

**A.** I haven't thought about that. Your call.

**Q38.** Do you have an existing member list to load in bulk at the start, or will organisers add people one at a time?

**A.** I haven't thought about that. Your call.

**Q39.** Do you plan to move to a real email service or add other ways of notifying people, such as text messages, and roughly when?

**A.** Yes, the club will move to a mail service, so how mail is sent should be swappable by a setting. `MAIL_SENDER` names a Python module with `send(message)`, and by default mail goes to the outbox. I haven't thought about texts or when.

**Q40.** Is this likely to be used later by other clubs or separate branches, each with its own members, organisers and rules?

**A.** I haven't thought about that. Your call.

**Q41.** If only one place is free for a member with a guest (needing two), what should happen: at sign-up, do both wait or can the member go alone while the guest waits; and if they are first on the waiting list, should they be skipped (keeping their position) for the next person who fits, keep everyone waiting until two places are free, or be offered the single place without the guest?

**A.** They sign up as one booking, so if only one place is free they wait together. If they're first in line and one place frees, the next person who needs only one place gets it and the pair stay first, because an empty seat is worse than a skipped turn. If only pairs are waiting, the place is offered to them in order, one at a time, and each can take it without the guest within `claim_hours`, 24 unless changed.

**Q42.** In the last 24 hours, if a place is free while people are waiting, can someone who isn't on the waiting list sign up and take it, or is it reserved for those waiting to accept until the trip starts?

**A.** I haven't thought about that. Your call.

**Q43.** Can a member who has signed up or is waiting add, remove or rename their guest without losing their place or position, and if adding a guest needs a new place on a full trip, what should happen to the guest?

**A.** Adding a guest is a second `POST /trips/{id}/signup` with `guest_name`. If the trip is full, it's refused with a plain message and the booking stays as it was, because a guest never waits alone. I haven't thought about removing or renaming a guest.

**Q44.** When an organiser signs up a member (say one who phones in) for a full trip, should they join the waiting list like anyone else, or can the organiser put them straight on the trip, over the limit or ahead of the queue?

**A.** They join the waiting list like anyone else. The organiser is just acting for them with `member_id`, and it's first come, first served.

**Q45.** Are any trips likely to need different rules from the rest (such as an earlier reminder, a longer late window, or no guests or more than one guest), or might the committee change the guest rule generally, so that these should be settings?

**A.** The committee will argue about the numbers, so the reminder days and hour, the late window and the guest limit are settings in `config.json`, as `reminder_days`, `reminder_hour`, `late_window_hours` and `guest_limit`. I haven't thought about different rules for different trips.

**Q46.** Is the club likely to have kinds of member with different sign-up rights, such as prospective members, lapsed subscribers or priority groups?

**A.** I haven't thought about that. Your call.

**Q47.** Is the committee likely to introduce a sign-up opening date, a drop-out deadline or a limit on bookings per member in the next year or so, and if so which is most likely?

**A.** I haven't thought about that. Your call.

**Q48.** Should members see who a trip's contacts are, given that replies to trip emails go to them, and if so which details (name or first name and initial, email, phone)?

**A.** Phone numbers stay with organisers, because they mustn't get around. Beyond that, I haven't thought about showing members who the contacts are.

**Q49.** Should a guest's name be visible to other members with a place (for example as "Sam T., guest of Mary O." or just "Mary O. +1"), or only to organisers and the member who brought them?

**A.** I haven't thought about that. Your call.

**Q50.** Once a trip has started, should organisers still be able to change it or add and drop people (for example, so the record shows who actually came), or should it be frozen?

**A.** I haven't thought about that. Your call.

**Q51.** When someone changes a number in the config, should it apply to trips already set up, including reminders not yet sent?

**A.** I haven't thought about that. Your call.

**Q52.** If the mail service is down or rejects a message, is it enough to keep retrying and show failures to organisers (and after how long should it give up), and do you know of anything the future mail service will need, such as a particular from address?

**A.** If a mail fails, the action still goes through and the failed mail is kept. Organisers can list the failures at `GET /mail/failures`, because a sign-up mustn't be lost just because the mail service is down. I haven't thought about retrying, when to give up, or what the new service will need.

**Q53.** If a current or former member asks for their personal details to be erased, should an organiser be able to do that, leaving past trips and the log with an anonymous placeholder?

**A.** I haven't thought about that. Your call.

**Q54.** If an organiser cancels a trip by mistake, do you need to be able to reinstate it with its bookings, or is making a new trip acceptable?

**A.** I haven't thought about that. Your call.

**Q55.** Will someone on the committee want to change the wording of the emails without asking a programmer?

**A.** Yes, the secretary will want to reword them. Each kind of mail should have its own file in a `templates/` folder next to `server.py`, so it can be changed without touching the code.
