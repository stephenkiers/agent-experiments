# Questions put to the client, and the client's answers

**Q1.** When a place frees up (someone drops out or the organiser increases places), should the first person on the waiting list be moved in automatically and emailed, or offered the place and asked to confirm? If they must confirm, how long should they have before it passes to the next person?

**A.** Moved in automatically and emailed, no confirming. It's fair and it's no work for the organiser. If an organiser raises the places with people waiting, the same happens: they move up by the normal rules and get an email.

**Q2.** If an organiser reduces the number of places below the number already going, what should happen: move the most recent sign-ups to the top of the waiting list, refuse the change, or leave everyone in place until people drop out?

**A.** Leave everyone in place. The trip is just over-full and takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q3.** Up to when can a member sign up or drop out: right until the trip starts, or is there a cut-off before it (e.g. 24 hours)? Should sign-ups be blocked for trips that have started or are in the past?

**A.** Right up until the trip starts, no earlier cut-off. Once it has started, nobody can sign up.

**Q4.** If someone drops out very close to the trip (e.g. the night before), should the waiting list still be promoted automatically, or should automatic moves stop at some point (e.g. in the last 24 hours) and the organiser handle it?

**A.** Stop automatic moves in the last 24 hours. Email everyone waiting, and the first to accept gets it with `POST /trips/{id}/accept`. Someone moved up an hour before may never see it, and the seat goes empty. The 24 is `late_window_hours` in the config.

**Q5.** How long before the trip should the reminder email go out (e.g. 24 or 48 hours)? Should there be one reminder or more, and might the lead time need to differ per trip (e.g. for overnight trips)?

**A.** One reminder, two days before, at 09:00 club time. That leaves time to fill a freed place before the 24-hour rule starts. It's a club-wide setting, `reminder_days` and `reminder_hour` in the config, not per trip.

**Q6.** Should the reminder go only to people with a place, or also to people still on the waiting list? Should anyone still waiting when the trip starts be told they did not get a place?

**A.** Only people with a place, and it should say how to drop out. As for telling people still waiting that they didn't get a place, I haven't thought about that. Your call.

**Q7.** Which events should email a member: sign-up confirmation (going or waiting, with their waiting-list position), dropout confirmation, promotion from the waiting list, waiting-list position changes, trip time or title change, cancellation, or removal due to reduced places? Do you expect this list to grow?

**A.** The one that matters most is that anyone moved up off the waiting list gets an email. Nobody should be going without knowing it. Ask me about specifics.

**Q8.** When an organiser changes a trip's date, time or title, should everyone going and waiting be emailed? Should the reminder be rescheduled to match the new time, and re-sent if one already went out?

**A.** I haven't thought about that. Your call.

**Q9.** When a trip is cancelled, should everyone going and waiting be emailed? Should the trip still appear in the trip list (marked cancelled) or disappear, and can a cancellation be undone?

**A.** Yes, email everyone going or waiting. The trip stays in the list marked cancelled, `"cancelled": true`, because a trip that vanishes makes people phone. Undoing a cancellation I haven't thought about. Your call.

**Q10.** Should GET /trips include past and cancelled trips or only upcoming ones, and in what order (e.g. soonest first)? Should anyone who is not logged in be able to see any trip information?

**A.** Soonest first, with past trips left out unless asked for. Cancelled ones stay in, marked cancelled. As for people who aren't logged in, I haven't thought about that. Your call.

**Q11.** Should ordinary members see who else is going or waiting on a trip (names only, or just counts), or is that list for organisers only? Should phone numbers or other people's names ever be shown to non-organisers, including in emails (e.g. for car-sharing or a reminder listing who is going)?

**A.** A member who has a place sees the others going as first name and initial, like "Mary O.", in a `going` list. A member without a place only sees how many are going. Phone numbers and full names are for organisers only, because phone numbers must not get around. What goes in emails I haven't thought about. Your call.

**Q12.** Should a member viewing a trip or the trip list see their own status (going, or waiting and their position)?

**A.** Yes. They see their own state: going, waiting with their own position, offered, or none. Put it in `me` with a `status`, and `position` when waiting. They don't see how long the waiting list is or who's on it.

**Q13.** Can organisers also sign up for trips as ordinary participants, taking a place like anyone else?

**A.** I haven't thought about that. Your call.

**Q14.** Should an organiser be able to sign a specific member up for a trip or drop them out on their behalf (e.g. for people who phone in)?

**A.** Yes, some members phone. The organiser's sign-up or drop-out carries `member_id`, and the member gets an email about it. A member can't do it for someone else.

**Q15.** Should all organisers have full powers (create, edit and cancel any trip, add and remove any member), or should some actions be limited, e.g. only a trip's own organiser can edit it? Might you later want more roles, such as a trip leader who manages only their own trips?

**A.** Any organiser can do anything on any trip. Each trip has its own contacts, though, for replies. More roles later I haven't thought about. Your call.

**Q16.** Can organisers make other members organisers or remove organiser rights after the first one is set up? Should the system prevent removing or demoting the last remaining organiser, including the first one from ORGANISER_EMAIL?

**A.** I haven't thought about that. Your call.

**Q17.** When a member is removed from the club, should their places and waiting-list spots be freed (promoting the waiting list), who should be emailed (the member, the person promoted), and should their existing login sessions stop working immediately?

**A.** They're switched off, not deleted, so they can't log in any more. Their places on future trips are freed and passed on by the normal rules, so whoever moves up gets the usual email. The removed member gets no mail.

**Q18.** When a member is deleted, should their personal data and trip history be erased completely, or kept (possibly anonymised) for club records? How long should data about past trips (who went, phone numbers) be kept before it is deleted?

**A.** Kept, not erased. The club wants its trip history, so past trips still show them. How long to keep it I haven't thought about. Your call.

**Q19.** How long should a login link stay valid, and can it be used more than once (e.g. clicked on a phone and then on a laptop)? How long should a login session last before the member needs a new link, and should there be a way to log out?

**A.** Seven days, and it can be used more than once. Members open mail days late and click twice. A session lasts 90 days. A log-out button I haven't thought about. Your call.

**Q20.** If someone requests a login link for an email address that isn't a member, should they get the same reply as a member with no email sent (so outsiders can't discover who is in the club), or an email saying they are not on the list?

**A.** Same reply either way, and no email to a stranger. Otherwise anyone can find out who's in the club.

**Q21.** Should sending a new login link make earlier unused links stop working, and is it acceptable to limit how often links can be requested for one email address (e.g. a few per hour) to stop inbox flooding?

**A.** Yes, limit it to three links per address per hour, counting addresses that aren't members too, and keep the reply the same when it's refused. Whether a new link kills older ones I haven't thought about. Your call.

**Q22.** If someone who is already going or waiting signs up again, or drops out of a trip they aren't on, should that be an error or just return their current status? If a member drops out and signs up again, do they go to the back of the queue like anyone new?

**A.** Not an error. Just return 200 with their current state, same place, nothing changed, because they click twice and an error makes them phone. And yes, someone who was waiting, drops out and signs up again goes to the back.

**Q23.** Is it acceptable that if two people sign up for the last place at the same moment, exactly one gets it (first request processed wins) and the other goes on the waiting list?

**A.** Yes, exactly one gets it and the other waits, in arrival order. A confirmed sign-up must also survive the server going down.

**Q24.** Should organisers be emailed when someone drops out (especially close to the start) or when a trip becomes full, or is seeing it in the trip details enough?

**A.** I haven't thought about that. Your call.

**Q25.** Do trips need details beyond title, start time and places (e.g. meeting point, description, end time, difficulty, distance, leader, cost, notes) that members will need in emails? Should these just pass through without special logic?

**A.** I haven't thought about that. Your call.

**Q26.** What limits apply to trips: can a trip have zero places (waiting list only), is there a maximum number of places or waiting-list length, and can a trip be created with, or moved to, a start time in the past?

**A.** I haven't thought about that. Your call.

**Q27.** Should members be able to sign up for overlapping trips or several on the same day, or is there a limit on how many trips a member can be signed up for at once?

**A.** I haven't thought about that. Your call.

**Q28.** Should members be able to see and update their own name, phone or email, or is that done only by organisers? If the email changes, should the new address be confirmed first?

**A.** I haven't thought about that. Your call.

**Q29.** If a missed reminder is noticed late (server was down or the clock jumped), should it still be sent, or skipped if the trip has already started?

**A.** Each reminder goes out exactly once, whatever restarts or clock jumps happen. Whether to skip it after the trip has started I haven't thought about. Your call.

**Q30.** What time zone should times be shown in within emails (e.g. UK local time), and might that setting change?

**A.** The club's own time zone, set once and used everywhere, so 9:00 means 9:00. It's `timezone` in the config, `Europe/London` if not set, and times are written 24-hour. Changing it is just changing the config.

**Q31.** What is the club called, and what should emails use for the 'from' name, subject style and content (e.g. club name, a contact for the organiser)?

**A.** The club name goes in the config as `club_name`. Mail is plain text from a person, not a no-reply, with `reply_to` going to the trip's contacts. The wording sits in files under `templates/` so the secretary can reword it. Subject style I haven't thought about. Your call.

**Q32.** Should a new member get a welcome email with a login link when an organiser adds them to the club?

**A.** I haven't thought about that. Your call.

**Q33.** Should there be a way for an organiser to send a message to everyone going on a trip (e.g. 'bring waterproofs', 'meeting point changed')?

**A.** I haven't thought about that. Your call.

**Q34.** Do you need a record of who did what and when (sign-ups, dropouts, promotions, which organiser cancelled a trip or removed a member) that someone can check later, and an export of who went on which trip (e.g. CSV for insurance or attendance)?

**A.** Yes, a record of what organisers do for someone else or to a trip, with who and when, readable at `GET /log`. When a member says "I never dropped out", someone has to be able to check. The export is `GET /export` as one JSON file, so the club can leave. A CSV for insurance I haven't thought about. Your call.

**Q35.** Might sign-up rules get more complex later, e.g. members bringing a guest or +1 who takes a place, members-only vs guest trips, priority for some members, or charging for trips (deposits, refunds on dropout) so places depend on payment?

**A.** Guests aren't a later thing. A member can bring one guest per trip now, named, and the guest takes a place. Call it `guest_name` on the sign-up. The other things I haven't thought about. Your call.

**Q36.** Is there any sensitive information (e.g. medical notes, emergency contacts) you might later want stored, which would need stricter access rules?

**A.** I haven't thought about that. Your call.

**Q37.** Will organisers want to edit email wording, so it should live in easy-to-change templates? Will you eventually send real email through a mail provider, so the outbox-file approach should be easy to swap out?

**A.** Yes to both. Wording goes in files under `templates/`, one per kind of mail. The sender is swappable through `MAIL_SENDER`, a Python module with `send(message)`, with the outbox as the default, because the club will move to a mail service.

**Q38.** Might members later want to choose how they are contacted (e.g. opt out of some emails, or SMS instead of email)?

**A.** I haven't thought about that. Your call.

**Q39.** Is the club likely to grow well beyond 200 members or be shared by other clubs, so storage might need to move from files to a database later?

**A.** That's up to you.

**Q40.** When a member signs up with a guest and only one place is left, or a member with a guest is first on the waiting list when only one place frees up, what should happen: the member takes the place and the guest waits, both wait together until two places are free (with the single place going to the next single person, or staying empty), or the sign-up is refused?

**A.** They wait together; the pair isn't split and isn't refused. When only one place frees with a pair first in line, the next single person waiting gets it, because an empty seat is worse than a skipped turn. The pair stays first in line and moves up when two places are free.

**Q41.** Can a member add, change or remove their guest after signing up (for example by signing up again with a different guest name) without losing their own place? Does a removed guest's place go to the waiting list in the usual way, and if the member drops out, does their guest drop out too?

**A.** If the member drops out, their guest goes with them; a guest never holds a place on their own. Adding, changing or removing a guest otherwise I haven't thought about. Your call.

**Q42.** In the last 24 hours, when a place frees up and everyone waiting is offered it, who gets it if someone new signs up before anyone accepts: the newcomer, or is it kept for the waiting list? If two places are free (or one frees while an earlier offer is still open), do the first two to accept each get one? And if places are simply still free, does a new sign-up get one straight away or go through the accept step?

**A.** I haven't thought about that. Your call.

**Q43.** In the last 24 hours, how does an offer end: what should someone see if they accept after the place is taken (a refusal, still waiting)? Should the others be emailed that it has gone? If nobody accepts, does the offer stay open until the trip starts, or stop earlier (e.g. a few hours before) with the organiser told?

**A.** If someone accepts after the place has gone, they get a plain message saying it has gone. If the winner clicks accept again, that still works. As soon as the place is taken, everyone else who was offered it gets an email saying it has gone. If nobody accepts, the offer stays open until the trip starts, and if the place is still empty a set number of hours before, the trip's contacts are emailed; that's `empty_place_alert_hours` in the config, 6 unless changed.

**Q44.** Should the offer-to-everyone rule also apply when someone who was moved up automatically before the 24-hour window then drops out inside it, and when an organiser raises the number of places inside the 24 hours?

**A.** Yes. Any place freed in the last 24 hours goes out to everyone waiting, and the first to accept gets it, however that person got their place. The same goes for places an organiser adds in that window. Someone moved up at the last minute may never see the email.

**Q45.** When an organiser signs up a member (e.g. one who phoned in), may they go past the normal limits, such as putting them in a place on a full trip or signing up after the trip has started, or do the same rules apply as for members? And should dropping out after the trip has started (by a member or an organiser) be refused, or allowed so the record shows who didn't turn up?

**A.** Nobody joins a trip once it has started, organiser or not. Whether an organiser can put someone on a full trip I haven't thought about. Your call. Dropping out after the start is refused with a plain message saying the trip has started, and the record still shows them as going.

**Q46.** How are a trip's contacts (used for reply_to) set: a list of member ids or email addresses given when the trip is created or edited? Must they be organisers or can they be any member, and if none are given, should it default to the organiser who created the trip? Should members see the contacts' name, email or phone in the trip details, or only reach them by replying to an email?

**A.** A trip has `contacts`, a list of organiser member ids, set with `PATCH /trips/{id}`. It starts as the organiser who made the trip, and replies go to all of them. If none are left, replies go to the `club_contact` address in the config. What members see of the contacts I haven't thought about. Your call.

**Q47.** Which name and address should mail come 'from', given it must be from a person rather than a no-reply: one fixed club address in the config (e.g. the secretary), or the trip's first contact? And if sending fails (e.g. the mail service is down), should the action still succeed with the email retried later, or be refused?

**A.** The 'from' name and address I haven't thought about. Your call. If sending fails, the action still succeeds, because a sign-up must not be lost because the mail service is down. The failed mail is kept, and organisers can list failures at `GET /mail/failures`.

**Q48.** Who may read GET /log: organisers only, or can a member also see the entries about themselves? Should the log record what members do for themselves (sign-up, drop-out, accept) with times, so a disputed 'I never dropped out' can be checked, or only organiser actions?

**A.** Organisers only. The log records what organisers do for someone else or to a trip, with who and when. Whether to record what members do for themselves I haven't thought about. Your call.

**Q49.** Who may call GET /export: every organiser, or only some (e.g. the first organiser from ORGANISER_EMAIL), given it contains everyone's phone numbers and emails? Should it include removed members?

**A.** Any organiser can call `GET /export`. It's everything, so the club can leave with its data whole. That includes removed members, since they're switched off rather than deleted.

**Q50.** What personal details may other members and emails show: in the going list, should a guest appear as e.g. 'Mary O. + guest', by the guest's own name, or not at all? May emails (e.g. a list for trip contacts) include going members' full names or phone numbers, or should phone numbers never appear in email?

**A.** I haven't thought about that. Your call.

**Q51.** How should reminders be timed: does 'two days before at 09:00' mean 09:00 club time on the calendar day two days before? If a trip is created or moved after that moment, or someone gets a place after it, should the reminder go out straight away or be skipped? If the start time changes after the reminder was sent, should a new one go out? And if reminder settings change in the config, should unsent reminders move?

**A.** Yes, 09:00 club time on the day two days before; those numbers are `reminder_days` and `reminder_hour` in the config. Someone who gets a place after that moment is sent the reminder straight away, once. The rest I haven't thought about. Your call.

**Q52.** When an organiser moves a trip to a new time, should everyone going or waiting be emailed the old and new time? If a trip is cancelled by mistake, can it be undone with everyone getting their old place back, or is cancellation final? Should trips also carry details like meeting point or what to bring for the reminder and moved-up emails?

**A.** I haven't thought about that. Your call.

**Q53.** How should member accounts change over time: can a removed member be switched back on (keeping their history, e.g. via POST /members with the same email)? If a member's email changes, should their sessions and unused login links stop working and the old address be told? Do any members share an email (e.g. couples), and if so may one login act for both? Can an organiser remove another organiser, including the one from ORGANISER_EMAIL, and should a restart restore them?

**A.** On shared addresses: every member has their own address. Addresses are compared ignoring case and spaces, and adding a second member with the same address is refused. The rest I haven't thought about. Your call.

**Q54.** How long should the log, and phone numbers of members on past trips or removed members, be kept: forever, or may phone numbers be erased (keeping names) after a set time, e.g. 12 months after the trip?

**A.** I haven't thought about that. Your call.
