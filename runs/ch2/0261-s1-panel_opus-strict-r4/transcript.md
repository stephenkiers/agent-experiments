# Questions put to the client, and the client's answers

**Q1.** When a place frees up (someone drops out or the organiser increases the number of places), should the first person on the waiting list be moved in automatically and emailed, or offered the place with a deadline to accept? If offered, how long should they have before it passes to the next person? Might you want to switch between these approaches later?

**A.** Move the first person waiting in automatically and email them. It's fair and it's no work for the organiser. The same applies when an organiser raises the places: people move up by the normal rules, with mail. As for switching approaches later, I haven't thought about that. Your call.

**Q2.** Should sign-ups and drop-outs close at some point before the trip, such as at the start time or a set number of hours before? If so, when, and should that cut-off be adjustable?

**A.** Both close at the start time. Nobody signs up for a trip that has started, and a drop-out after the start is refused with a plain message saying the trip has started, so they still show as going. Whether that cut-off should be adjustable, I haven't thought about. Your call.

**Q3.** If an organiser reduces the number of places below the number already going, what should happen to the people who no longer fit? Options include moving the latest sign-ups to the front of the waiting list, keeping everyone and leaving the trip over-full, or refusing the change. Is that policy likely to change?

**A.** Nobody is removed. The trip stays over-full and takes no more sign-ups, and the organiser sorts it out, because the tool doesn't throw anyone off a trip by itself. Whether that policy will change, I haven't thought about. Your call.

**Q4.** How long before a trip should the reminder email go out (e.g. 24 or 48 hours)? Should there be one reminder or several, should it go to people on the waiting list too, and should organisers be able to set it per trip?

**A.** One reminder, 2 days before at 09:00 club time, only to people with a place, saying how to drop out. Two days gives time to fill a freed place before the last 24 hours. Put the numbers in the config as `reminder_days` and `reminder_hour`. Per-trip settings I haven't thought about. Your call.

**Q5.** Which events should email a member? Candidates are sign-up confirmed, put on the waiting list, dropping out, moved from waiting to going, trip changed, trip cancelled, and removed from the club. Would you add or leave out any, and might members later want to choose which emails they get?

**A.** The one that matters most is getting a place off the waiting list: that person must be emailed. Ask me about specifics. Letting members choose which emails they get, I haven't thought about. Your call.

**Q6.** Should organisers get any emails themselves, for example when someone signs up, drops out (especially close to the trip), or a trip fills up? Or should they just see this by looking at the trip? If someone drops out very late, should the waiting list still be promoted automatically?

**A.** I haven't thought about emails to organisers in general. Your call. For a very late drop-out, no. In the last 24 hours the place isn't given automatically. Everyone waiting is emailed and the first to accept with `POST /trips/{id}/accept` gets it, because someone moved up an hour before may never see it.

**Q7.** When an organiser changes a trip's date/time or title, should everyone going and waiting be emailed? Should the reminder move to the new time, and if a reminder already went out, should a fresh one be sent before the new time?

**A.** I haven't thought about that. Your call.

**Q8.** When a trip is cancelled, should everyone going and waiting get an email, and should organisers get a copy? Should the trip stay in the trip list marked as cancelled, or disappear? Can a cancelled trip be un-cancelled, edited, or signed up to (we'd assume not)?

**A.** Everyone going or waiting gets an email, and the trip stays in the list marked `cancelled: true`. A trip that vanishes makes people phone. Copies to organisers and un-cancelling I haven't thought about. Your call.

**Q9.** When an organiser removes a member, should that person immediately lose access (sessions and unused login links stop working)? Should they be taken off all upcoming trips with the waiting list promoted, and should they or anyone else be emailed?

**A.** They're switched off, not deleted, so they can't log in any more. Their places on future trips are freed and passed on to whoever is waiting by the normal rules. Past trips still show them, because the club wants its history. The removed member gets no mail.

**Q10.** Should ordinary members see the names (but not phone numbers) of others going on or waiting for a trip? Or should they see only counts and their own status, leaving the full lists to organisers?

**A.** A member with a place sees the others going as first name and initial, like "Mary O.", in a `going` list. A member without a place sees only how many are going. Full names and phone numbers are for organisers only, because phone numbers must not get around.

**Q11.** Should members see their own status on each trip (going, or waiting and their position)? Should waiting-list people be emailed when their position changes, or only when they get a place? Do you foresee the screens needing more data like this later (e.g. a 'my bookings' list), and should the API be versioned so it can change without breaking them?

**A.** Yes. A member sees their own state in a `me` field: going, waiting with their own `position`, offered, or none. They don't see how long the waiting list is or who's on it. Emails on position changes I haven't thought about, and versioning the API is up to you.

**Q12.** Should organisers be able to add or remove a specific member to or from a trip on their behalf, bypassing the waiting list? Examples are someone who phoned in, or giving a place to the trip leader.

**A.** Yes, an organiser can sign a member up or drop them out on their behalf by sending `member_id`, and the member is emailed, because some members phone. Whether that bypasses the waiting list, I haven't thought about. Your call.

**Q13.** Can organisers sign up for trips themselves as ordinary participants, and do they count against the places?

**A.** I haven't thought about that. Your call.

**Q14.** If a member drops out and later signs up again for the same trip, is that allowed, and do they go to the back of the queue like anyone else?

**A.** Yes, they can. They go to the back like anyone else.

**Q15.** Should there be any rules on who may sign up? Examples are only paid-up members, a limit on how many trips one person can be going on or waiting for at once, or refusing sign-ups for two trips at the same time. Do you expect such rules to be added later?

**A.** Only people an organiser has added as members can sign up. Nobody registers themselves, because the club knows its members. Other rules I haven't thought about. Your call.

**Q16.** Should members be able to sign up guests or family members, or ever take more than one place each?

**A.** One guest per trip, named in `guest_name`. The guest takes a place, so the booking counts 2 in `places_taken`. Partners come along, but more than one guest would crowd members out.

**Q17.** Is any trip information needed beyond title, start time and places? Examples are meeting point, description, cost, end time, difficulty, leader or contact organiser. Do you expect other kinds of activity later, such as socials or multi-day trips?

**A.** Each trip has `contacts`, a list of organisers set with `PATCH /trips/{id}`. It starts as the organiser who made the trip, and replies go to all of them. Other fields and other kinds of activity I haven't thought about. Your call.

**Q18.** Can an organiser create a trip, or move one, to a start time in the past, or change a trip once it has started or finished? Should a trip with 0 places (waiting-list only) be allowed, and should the waiting list have a maximum length?

**A.** I haven't thought about that. Your call.

**Q19.** Should past trips still be listed in GET /trips, and if so for how long? Should the list be in date order, soonest first?

**A.** Soonest first, and past trips are left out unless asked for. How long to keep showing them, I haven't thought about. Your call.

**Q20.** If someone is still on the waiting list when the trip starts, should they get an email telling them they didn't get a place?

**A.** I haven't thought about that. Your call.

**Q21.** How long should a login link stay valid, and should it work only once? Should opening it on any device be fine (e.g. requested on a phone, clicked on a laptop), or only in the browser that requested it? If a new link is requested before the old one is used, should the older one stop working? Are these values you might want to tune?

**A.** Seven days, and it can be used more than once. Members open mail days late and click twice, and nothing here is worth stealing. The device question and whether older links stop working, I haven't thought about. Your call.

**Q22.** How long should a login session last before the member must request a new link, and should logging out end it immediately?

**A.** Ninety days. Whether logging out ends it at once, I haven't thought about. Your call.

**Q23.** If someone requests a login link with an email that isn't a member, should we silently do nothing and give a reply identical to a real member's, so we don't reveal who is in the club? Or should we tell them the address isn't recognised?

**A.** Give the identical reply and do nothing. Otherwise anyone can find out who's in the club.

**Q24.** Should there be a limit on how often login links can be requested for the same email (e.g. a few per hour) to stop someone flooding a member's inbox or the outbox?

**A.** Yes, at most 3 links per address per hour. After that no mail is sent, but the reply looks the same. Requests for addresses that aren't members count too.

**Q25.** Can any organiser make another member an organiser or remove organiser rights, and should the first organiser (from ORGANISER_EMAIL) be protected from removal? Are other roles likely later, such as trip leader for one trip only, committee, or guest?

**A.** I haven't thought about that. Your call.

**Q26.** Can any organiser edit or cancel any trip, or only the trips they created?

**A.** Any organiser can do anything on any trip.

**Q27.** Should members be able to see and update their own details (name, phone, email), or only organisers? If an email changes, should a notice go to the old address?

**A.** I haven't thought about that. Your call.

**Q28.** If two members share an email address (e.g. a couple), do we need to support that, and if so how should login work? Or is one email per member a firm rule?

**A.** One address per member is firm. Addresses are compared ignoring case and spaces, and a second member with the same address is refused.

**Q29.** Should every organiser see the phone numbers of everyone on every trip, or only on trips they set up? Are there other privacy rules the club follows? Is it acceptable for phone numbers to be stored as plain text in the data folder?

**A.** Any organiser sees everything on any trip, phone numbers included, and phone numbers are for organisers only. Other privacy rules I haven't thought about. How it's stored is up to you.

**Q30.** How long should data be kept? This covers past trips and their attendee lists, sign-up history, removed members' personal details, old sessions, and sent emails in the outbox. When a member is removed, should their details be deleted entirely or kept for the club's records? Might privacy rules such as GDPR deletion change this?

**A.** A removed member is switched off, not deleted, because the club wants its trip history. The rest I haven't thought about. Your call.

**Q31.** Should organisers be able to see a history of who signed up or dropped out and when, and who did what (e.g. which organiser cancelled a trip or removed a member)? Or are the current lists enough?

**A.** Yes. Anything an organiser does for someone else, or to a trip, is recorded with who did it and when. Organisers can read it at `GET /log`. When a member says "I never dropped out", someone has to be able to check.

**Q32.** Who should emails appear to be from, and what should they include (club name, organiser contact, link to the trip, date and meeting details)? Should the 'you got a place' email say what to do (e.g. 'reply if you can no longer come')? Should emails avoid including other members' names or phone numbers?

**A.** Plain text mail, and replies go to the trip's contacts by name, never a no-reply address. Each mail carries `reply_to` with their addresses. They reply to emails, and a person must get it.

**Q33.** What time zone should trip times in emails be shown in (e.g. UK time), given the system stores UTC? Could it vary by trip or change later?

**A.** The club's own zone, set once as `timezone` in `config.json`, `Europe/London` if absent. Everyone's in one place, so "9:00" must mean 9:00. It doesn't vary by trip.

**Q34.** Will club volunteers need to edit email wording without touching the code (e.g. templates in a file), possibly in another language? Should settings such as the club's name and the login link address (club.example) be configurable rather than fixed in code?

**A.** Yes. Each kind of mail has its own file under `templates/`, because the secretary will want to reword them. The club's values, like `club_name`, live in `DATA_DIR/config.json`, not in code.

**Q35.** Do you expect to send real email later through a mail provider, or to use SMS/WhatsApp instead of or alongside email?

**A.** Yes, a mail service later. Make the sender swappable with `MAIL_SENDER`, which names a Python module with `send(message)`, and default to the outbox. SMS or WhatsApp I haven't thought about.

**Q36.** Might you later want charges or payments for trips, such as deposits or refunds on drop-out?

**A.** I haven't thought about that. Your call.

**Q37.** If the server was down when a reminder was due, should it send the missed reminder on restart (if the trip hasn't started), or skip it? If the clock in now.txt is moved backwards, should each email still only ever go once?

**A.** Each reminder goes exactly once, whatever happens with restarts or the clock. Missed means send it once, and never a second time.

**Q38.** Is it acceptable if a crash or power cut loses the last second or so of changes, or must every accepted sign-up be saved before we reply? Will only one copy of the server ever run on this data folder at a time?

**A.** Every confirmed sign-up must survive the server being killed. A lost sign-up strands someone. Whether one copy runs at a time is up to you.

**Q39.** Do you expect the club to grow well beyond 200 members or run many trips at once, so storage might need to move to a real database? Are there likely to be big bursts of sign-ups at the same moment where fairness over the last place matters?

**A.** Storage is up to you. For the last place, yes: if two people ask at once, exactly one gets it and waiting order follows arrival.

**Q40.** Will the service ever be reachable directly from the public internet, or always behind something else (listening only on 127.0.0.1)? Who will look after it day to day, and do they need anything beyond the health check, such as a log of sign-ups, emails sent and errors?

**A.** I haven't thought about that. Your call.

**Q41.** When a place frees up in the last 24 hours and everyone waiting is emailed: (a) does the first to accept win regardless of queue position, and can only people who were emailed and are still on the waiting list accept? (b) Until someone accepts, does everyone stay on the waiting list in their old order, and once it's taken, do the others go back to plain 'waiting' and get a 'the place has gone' email? (c) Does a late accept get a plain 'sorry, it's gone' refusal with the person keeping their position? (d) If several places free up, does each acceptance take one until they run out, and does an unaccepted offer stay open until the trip starts and then lapse with no further mail? (e) Should the offer survive a server restart exactly as before?

**A.** (a) Yes, the first to accept wins whatever their position, through `POST /trips/{id}/accept`. Anyone who isn't waiting is told plainly that the place has gone. (b) Yes, nobody is moved until someone accepts. Once the place is taken, everyone else who was offered it gets one mail saying it has gone. (c) Yes, a late accept is told plainly that the place has gone. Whether they keep their position I haven't thought about. Your call. (d) Whether each acceptance takes one of several places I haven't thought about. Your call. The offer does stay open until the trip starts, but there is more mail: if a place is still empty `empty_place_alert_hours` before the start (6 unless changed), the trip's contacts are emailed. (e) I haven't thought about that. Your call.

**Q42.** If only 1 place frees up and the first person waiting has a guest (needs 2 places), should they be skipped for the next person who needs 1, or should the place stay empty until a second one frees? In the last-24-hours offer, can a 2-place booking accept a single freed place?

**A.** Skip them. The person behind who needs one place gets it, and the pair stays first in line, because an empty seat is worse than a skipped turn. Whether a pair can accept a single place in the last-24-hours offer I haven't thought about. Your call.

**Q43.** Can a member add, change or remove their guest after signing up? If they add a guest when the trip is full, does just the guest go on the waiting list or the whole booking? If a guest is removed, does the freed place go to the waiting list by the normal rules? If a member with a guest drops out, does the guest always go too, or can an organiser keep the guest on, for example as a named non-member?

**A.** Yes, they can add a guest later with a second `POST /trips/{id}/signup` carrying `guest_name`. If the trip is full, that is refused with a plain message and the booking stays as it was, because a guest never waits alone. Changing or removing a guest, and where the freed place goes, I haven't thought about. Your call. When the member drops out, the guest always goes too. A guest never holds a place alone, so an organiser can't keep them on.

**Q44.** When an organiser signs a member up on their behalf and the trip is full, should the member join the back of the waiting list like anyone else, or go straight to 'going' with the trip over-full? And when a trip is over-full (after places were reduced or such an override) and someone drops out, should nobody move up until the number going is back below the limit?

**A.** Whether an organiser's sign-up bypasses the waiting list I haven't thought about. Your call. On an over-full trip, nobody moves up when someone drops out until the number going is back below the limit. The organiser sorts it out, not the tool.

**Q45.** Is the 24-hour cut-off for automatic promotion measured from the trip's start time, and does it apply the same way when an organiser raises places or a member is removed inside that window? Should the 24 hours be a setting in config.json (like reminder_days) or stay fixed?

**A.** It runs from exactly 24 hours before the trip's start time. It applies to any freed place, so raising the places or removing a member inside that window follows the same rule. Make it a setting, `late_window_hours` in `config.json`, because the numbers will be argued about at committee.

**Q46.** Can organisers sign up for trips as ordinary participants, taking a place and appearing in the lists like anyone else, or are organisers kept separate from participants?

**A.** I haven't thought about that. Your call.

**Q47.** Besides getting a place off the waiting list, which events should email the member: sign-up confirmed, put on the waiting list (with position), own drop-out confirmed, being signed up or dropped out by an organiser (saying who did it), trip date or time changed (to everyone going and waiting), trip cancelled (and should the organiser be able to type a reason on the cancel call), and still waiting when the trip starts ('sorry, you didn't get a place')? Or should mail go only for changes the member didn't make?

**A.** When an organiser signs a member up or drops them out on their behalf, the member is emailed. Whether the mail says who did it I haven't thought about. When a trip is cancelled, everyone going or waiting is emailed. A typed reason I haven't thought about. Sign-up confirmations, waiting-list mail, own drop-out confirmations, date changes, the 'you didn't get a place' mail, and only mailing for changes the member didn't make: I haven't thought about any of those. Your call.

**Q48.** Reminders: if a trip is created or moved so its reminder time (2 days before at 09:00) has already passed, should the reminder go out straight away or be skipped? If a trip is moved after its reminder was sent, should a fresh reminder go out for the new time? Should someone who gets a place after the reminder went out get their own reminder? And should the reminder show the guest's name, the trip contacts' names, and a way to drop out (a link, with what web address, or 'reply to this email')?

**A.** Someone who gets a place after the reminder time has passed gets the reminder straight away, one time. A trip created or moved past its reminder time, or a fresh reminder after a move, I haven't thought about. Your call. The reminder must say how to drop out. Whether that's a link or a reply, and whether it shows the guest's name or the contacts' names, is your call.

**Q49.** Should a trip that has already started be locked against edits (title, time, places, contacts) and cancellation, or can organisers still correct it afterwards? And should a member be able to see the trips they're going on or waiting for, including past ones, for example a 'my trips' filter on GET /trips?

**A.** I haven't thought about locking a started trip. Your call. A 'my trips' filter I haven't thought about either. Your call.

**Q50.** Can a member read and change their own name, phone and email, or are member details changed only by organisers? If organisers can change a member's email address (which lets the new address's owner log in as that member), should a notice go to the old address?

**A.** I haven't thought about that. Your call.

**Q51.** Organiser powers and security: can an organiser give or take away organiser rights from another member, and can the last remaining organiser be removed or demoted? Since organisers see every phone number, should their login links and sessions be stricter (e.g. single-use links lasting an hour, sessions lasting a day) rather than the 7-day link and 90-day session? Should organisers be able to see the outbox or a member's sent emails, given login emails contain working login links?

**A.** Giving or taking away organiser rights, and protecting the last organiser, I haven't thought about. Your call. Logins for organisers are the same as for everyone: a 7-day link that works more than once, and 90 days logged in. Whether organisers can see the outbox I haven't thought about. Your call.

**Q52.** In the 'going' list members see, should guests appear, and how (e.g. 'John S.' or only 'Mary O. +1')? Can a member ask to be left out of that list so they appear only as a count? For trip contacts, should members see names only or email addresses too, given addresses reach members in reply_to anyway?

**A.** I haven't thought about any of that. Your call.

**Q53.** When a member is removed: should they vanish from waiting and going lists on future trips without notice, or should trip contacts be emailed that a place was freed? Should their phone and email be cleared while their name stays for trip history, or all details kept? Can they later be added again with the same email address, getting their old record and history back?

**A.** Their places on future trips are freed and passed on to whoever is waiting by the normal rules. The removed member gets no mail. Whether trip contacts are told I haven't thought about. They're switched off, not deleted, because the club wants its trip history. Clearing their phone and email, and adding them again later, I haven't thought about. Your call.

**Q54.** Operations: when the real mail service (via MAIL_SENDER) fails to send, should the server keep the message and retry until it succeeds, give up after a while, or just record the failure? Is a plain log file under DATA_DIR enough for errors and sent mail, or should organisers see failures through GET /log, and should GET /log also record members' own sign-ups, drop-outs and accepts? How long should GET /log entries and outbox files be kept (forever, or a period set in config.json)? If now.txt's clock moves backwards, should expired links and sessions stay expired? Should a daily backup of DATA_DIR be built in, or will whoever runs the machine handle backups?

**A.** If sending fails, the action still succeeds. The failed mail is kept, and organisers can list failures at `GET /mail/failures`, because a sign-up must not be lost because the mail service is down. Retrying is your call. Whether `GET /log` records members' own actions, how long things are kept, links and sessions when the clock goes backwards, and backups: I haven't thought about those. Your call.

**Q55.** Configuration and templates: should templates/ live in the code folder, under DATA_DIR so edits survive updates, or as code defaults overridden by DATA_DIR/templates/? Should templates set the subject as well as the body, and is simple {placeholder} substitution enough or is conditional text (e.g. when a guest is booked) needed? Should edits to config.json or templates take effect without a restart? If config.json or a template is missing or broken, should the server refuse to start or use built-in defaults with a warning? Should the one-guest limit and the login link address be config.json settings, and should send(message) receive a plain dict with to, reply_to, subject, body and kind?

**A.** Put `templates/` beside `server.py`, one file per kind of mail. Both the templates and `config.json` are read at start, so changes take effect on a restart. Subjects in templates and conditional text are your call. If `config.json` is broken, the `timezone` is unknown, or the `IMPORT_FILE` is bad, the server prints one plain line and exits non-zero. It never falls back silently. The config keys are all optional, though, so a missing file just means the defaults. Missing or broken templates are your call. The guest limit is a setting, `guest_limit`, 1 unless changed. The login link address is your call. `send(message)` gets the same dict that would have been written to the outbox.
