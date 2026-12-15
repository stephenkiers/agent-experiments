# Questions put to the client, and the client's answers

**Q1.** When a member drops out of a full trip and people are waiting, should the first person on the waiting list be promoted automatically and emailed right away (later positions shifting up), or should they have to confirm within some time, or an organiser decide? Might that rule change per trip?

**A.** Yes, the first person waiting gets the place automatically and is emailed straight away. It's fair and it's no work for the organiser. Whether that could differ per trip, I haven't thought about that. Your call.

**Q2.** When an organiser raises a trip's places and people are waiting, should they be promoted automatically in order (and emailed)?

**A.** Yes. They move up by the normal rules, in order, and each one is emailed.

**Q3.** When an organiser lowers a trip's places below the number already going, should existing members keep their places (and new sign-ups just stop), should the most recent sign-ups be bumped to the waiting list, or should the change be refused?

**A.** Nobody is removed. The trip is over-full, takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q4.** Should sign-up be refused for a trip that has already started, whose start is in the past, or that is cancelled, and should sign-up close at some cutoff before the trip?

**A.** Once a trip has started, nobody can sign up. For cancelled trips and a cutoff before the start, I haven't thought about that. Your call.

**Q5.** If someone signs up when already going or waiting, should that be an error or just return their current status? Can a member who dropped out rejoin, and do they go to the back of the waiting list if the trip is full?

**A.** No error. It succeeds with a 200 and returns their current state, same place, same position. They click twice, and an error makes them phone. Yes, someone who dropped out can sign up again, and if the trip is full they go to the back of the waiting list.

**Q6.** Who may sign up for trips: only members, or organisers too (who are also members)? Can organisers sign members up or remove them on the member's behalf, or only view the lists? Might guests, partners or one member signing up several people be needed later?

**A.** Only people an organiser has added as members can sign up; nobody registers themselves. Yes, an organiser can sign a member up or drop them out on their behalf by putting `member_id` in the body, and the member is emailed, because some members phone. A member can bring one named guest per trip, sent as `guest_name`, and the guest takes a place.

**Q7.** How long should a login link stay valid, should it be single-use, and should it stop working once a newer one is requested for the same person? How long should a session last before the member must log in again, and should these durations be configurable?

**A.** Seven days, and it can be used more than once, because members open mail days late and click twice. Staying logged in lasts 90 days. Whether a newer link cancels the old one, and whether these are settings, I haven't thought about that. Your call.

**Q8.** Should POST /login/request for an email that isn't a member always answer 200 and send nothing, so outsiders can't discover who is a member?

**A.** Yes. A stranger gets exactly the same reply as a member, and no member is created and no mail is sent. Otherwise anyone can find out who's in the club.

**Q9.** Should login requests be rate-limited per email and per client (e.g. max 5 per hour per email) to prevent mail flooding and token guessing?

**A.** At most 3 login links per email address per hour, and requests for addresses that aren't members count too. That stops someone filling a member's inbox. Per client, I haven't thought about that. Your call.

**Q10.** Should members see who else is going (names), or only counts and their own status, with names and phone numbers visible to organisers only?

**A.** A member who has a place sees the others going as first name and initial, like "Mary O.", in a `going` list. A member without a place sees only how many are going. Phone numbers and full names are for organisers only.

**Q11.** Should a member see their own status (going/waiting/position) when listing or viewing trips, and get a list of their own trips?

**A.** Yes, a member reading a trip sees their own state in `me`: going, waiting with their `position`, offered, or none. A list of their own trips, I haven't thought about that. Your call.

**Q12.** How long before a trip should the reminder go out (e.g. 24 or 48 hours), should there be one reminder or several, should it go only to those going or also to the waiting list, and should the lead time be changeable without code changes (config file or per-trip setting)?

**A.** One reminder, two days before, at 09:00 club time, only to people with a place, and it says how to drop out. Two days gives time to fill a freed place before the last-24-hours rule starts. Yes, it's changeable without code changes: `reminder_days` and `reminder_hour` in `config.json`.

**Q13.** If the server was down or the clock jumped when a reminder was due, should the missed reminder be sent on restart (as long as the trip hasn't started), never twice? What if the trip starts before the reminder could be sent: send nothing, or send anyway?

**A.** Each reminder goes out exactly once, whatever happens with restarts or the clock. If the trip starts before it could be sent, I haven't thought about that. Your call.

**Q14.** If someone dropped out or was deleted after a reminder was scheduled but before it was sent, should they be skipped, and should someone promoted from the waiting list shortly before the trip still get a reminder?

**A.** Skip them; the reminder only goes to people who have a place. Someone who gets a place after the reminder time is sent the reminder at once, one time.

**Q15.** If a trip's start time or title is changed, should everyone going or waiting be notified, and should reminders be rescheduled (a new one sent for the new time even if one was already sent)?

**A.** I haven't thought about that. Your call.

**Q16.** When a trip is cancelled, should everyone going or waiting be emailed and reminders stop, and should the cancelled trip stay visible in GET /trips (marked cancelled) or be hidden? May a cancelled trip be reopened, and may a start time be moved into the past by mistake?

**A.** Yes, everyone signed up or waiting is emailed, and the trip stays in the list marked `"cancelled": true`. A trip that vanishes makes people phone. Stopping reminders, reopening, and start times moved into the past, I haven't thought about that. Your call.

**Q17.** Which events should trigger an email (signed up going/waiting, promoted, trip cancelled, time/title changed, removed by an organiser, others)? Should waiting members be told when their position changes or only when they get a place? Should emails go only to the affected member's own registered address?

**A.** The one that matters most is that a member is emailed when they get a place. Ask me about specifics.

**Q18.** When an organiser deletes a member, should their trip places be released (promoting and emailing waiting people) and their sessions and login links stop working immediately?

**A.** Yes. They're switched off, so they can't log in, and their places on future trips are freed and passed on to whoever's waiting by the normal rules. The removed member gets no mail.

**Q19.** When a member is deleted, should their name, email and phone be erased or just disabled, should a record of past trips be kept, should deletion be reversible, and does the club have privacy duties (e.g. GDPR erasure requests) to honour?

**A.** Switched off, not deleted, and past trips still show them, because the club wants its trip history. Reversibility and erasure requests, I haven't thought about that. Your call.

**Q20.** Can organisers create other organisers (POST /members with organiser true)? Can an organiser delete themselves or the last remaining organiser? Are roles beyond member and organiser likely (e.g. trip leaders managing only their own trips)?

**A.** No trip leaders: any organiser can do anything on any trip. Each trip has a list of `contacts` chosen from the organisers, and replies go to them. Creating organisers and deleting the last one, I haven't thought about that. Your call.

**Q21.** If ORGANISER_EMAIL later changes to another address, should the first organiser be recreated or kept, and what happens to the old person's organiser rights?

**A.** I haven't thought about that. Your call.

**Q22.** If a member's email is mistyped, should an organiser be able to correct the email, name or phone, and should changing the email log out sessions and cancel login links sent to the old address?

**A.** I haven't thought about that. Your call.

**Q23.** Can two members share one email address (e.g. a couple), and should login emails be matched ignoring upper/lower case and surrounding spaces?

**A.** No, every member has their own address, and adding a second member with the same address is refused. Addresses are compared ignoring case and spaces.

**Q24.** Should organisers be able to see a full member list (GET /members), or only the people on a specific trip?

**A.** I haven't thought about that. Your call.

**Q25.** What validation limits apply: can places be zero or negative, must a new trip's start be in the future, and what maximum title/field lengths and request body size should be enforced?

**A.** I haven't thought about that. Your call.

**Q26.** Should email subjects and bodies be built so that names or trip titles containing newlines or odd characters cannot inject extra content or headers (e.g. by stripping control characters)?

**A.** I haven't thought about that. Your call.

**Q27.** If the server crashes or restarts (e.g. a machine reboot or update), must all trips, signups, waiting lists, sessions, login tokens and unsent reminders survive exactly, with no reminder or promotion email sent twice?

**A.** A sign-up that was confirmed must survive the server being killed. A lost sign-up strands someone.

**Q28.** If two people take the last place at the same instant, is it essential that exactly one gets it and the other is waiting, even if requests are handled one at a time? Is one server process on one machine enough, or might two run against the same DATA_DIR (e.g. during an update)?

**A.** Yes, essential: exactly one gets it and the other waits, in the order they came. A double-booked seat strands someone. Two processes on one data folder, I haven't thought about that. Your call.

**Q29.** How much downtime is acceptable during upgrades, should the server shut down cleanly on a stop signal, and if a data file on disk is damaged should it refuse to start and say why or start with what it can read (and how will you notice)?

**A.** I haven't thought about that. Your call.

**Q30.** Who or what picks up files from outbox/ and actually sends the emails (should files be marked sent/unsent or written only when complete, or should the server send later)? If an email can't be written (e.g. disk full), should the action still succeed with a retry later or fail? How long should old outbox files be kept before cleanup?

**A.** If a mail can't be sent, the action still succeeds. The failed mail is kept, and organisers can list failures at `GET /mail/failures`. A sign-up must not be lost because mail is down.

**Q31.** Is it acceptable to keep personal data (names, phones, emails, login links) as plain files readable by anyone with access to the machine, or should login tokens and sessions be stored hashed, with raw tokens appearing only in the outbox?

**A.** I haven't thought about that. Your call.

**Q32.** Should the server keep a log or audit trail (organiser actions, signups, promotions, failed email writes, reminders sent), who may read it, and should it be a file only or also exposed to organisers?

**A.** Anything an organiser does for someone else, or to a trip, is recorded with who and when, and organisers can read it at `GET /log`. When a member says "I never dropped out", someone has to be able to check.

**Q33.** Which time zone is the club in, and should emails show trip times and compute 'a day before' in local time rather than UTC?

**A.** Everything uses the club's own time zone, set once as `timezone` in `config.json`, `Europe/London` if it's not set. Everyone's in one place, so 9:00 must mean 9:00.

**Q34.** Should the base URL used in login links (currently the fixed club.example) be a setting such as an environment variable so links work once the real site exists?

**A.** I haven't thought about that. Your call.

**Q35.** Do you need backup or export of data (a simple copy of DATA_DIR, or an attendee CSV export for a trip leader), or should data be available only through the API to logged-in organisers?

**A.** An organiser can take everything out as one JSON file with `GET /export`, and a new server started with `IMPORT_FILE` loads it. The club must be able to leave. A CSV for a trip leader, I haven't thought about that. Your call.

**Q36.** Are other sign-up rules likely later (opening/closing dates, per-member limits, member levels or fees), so the sign-up decision should be kept in one easy-to-change place?

**A.** I haven't thought about that. Your call.

**Q37.** Might notifications later use channels other than email (SMS, push), and should email wording be editable by the club (template or config files) without code changes?

**A.** How mail is sent has to be swappable by a setting, `MAIL_SENDER` naming a module with `send(message)`; other channels beyond that I haven't thought about. And yes, the wording of every email lives in files under `templates/`, one per kind of mail, so the secretary can reword them.

**Q38.** Will the front-end team need extra fields on members or trips later (meeting place, description, cost) that should be stored and passed through? Might you outgrow flat files (is 200 members and tens of trips a safe assumption), and should the API be versioned (e.g. /v1) or keep the contract's paths as written?

**A.** Extra fields, I haven't thought about that. Your call. Flat files and versioning, that's up to you.

**Q39.** The answers mention an 'offered' state in `me`, but places seem to be given automatically. Is there an offer-and-confirm step for waiting members (a place is offered and must be accepted within some time)? If not, should `offered` be left out?

**A.** Keep `offered`. In the last 24 hours before a trip a freed place isn't handed out automatically. Everyone waiting is emailed, and the first to accept gets it with `POST /trips/{id}/accept` and an empty body, which answers 200 `{"status": "going"}`. Someone moved up an hour before the start may never see the email, and the seat goes empty.

**Q40.** What exactly is the 'last-24-hours rule' (for example no drop-outs, no sign-ups, no promotions, sign-ups closed in the final 24 hours)? Who does it restrict, and may organisers who sign a member up or drop them out on their behalf override it, along with the other rules members face (trip started, trip full)?

**A.** It's only about freed places: from 24 hours before the start, a freed place isn't given to the first person waiting. Everyone waiting is emailed and the first to accept gets it. The hours are `late_window_hours` in `config.json`. Whether organisers acting for a member can override that rule, a started trip or a full trip, I haven't thought about that. Your call.

**Q41.** Does a guest count as one extra place for the member? If only one place is left when a member signs up with a guest, should both wait, the member go and the guest wait, or the sign-up be refused? Is the guest counted as a place on the waiting list too (member plus guest needing two places at once, or the guest waitlisted separately)?

**A.** Yes, the guest takes a place, so the booking counts 2 in `places_taken`. A member and their guest are one booking, and a guest never holds a place alone. So with only one place left they wait together, needing two places.

**Q42.** When a member drops out or is removed, does their guest drop out with them? Can the guest be dropped or added separately later, and if so how?

**A.** Yes, the guest leaves when the member leaves. Adding a guest later is a second `POST /trips/{id}/signup` with `guest_name`. Dropping just the guest, I haven't thought about that. Your call.

**Q43.** When a promotion needs two places (member plus guest) but only one has been freed, should the next person on the waiting list who fits be promoted, or must the list keep strict order and wait?

**A.** The next person who fits goes ahead. If one place frees with a member-plus-guest first in line and a single person second, the single gets it and the pair stays first. An empty seat is worse than a skipped turn.

**Q44.** For a cancelled trip, should sign-ups and drop-outs be refused and its reminders stop? When a trip's start time is moved, should everyone going or waiting be emailed about the change?

**A.** I haven't thought about either of those. Your call.

**Q45.** Reminders: if the reminder time (two days before, 09:00) is already past when a trip is created, moved, or someone is promoted, should the reminder be sent at once (only if the trip hasn't started) or skipped? If the start time changes after a reminder was sent, should a second reminder go out? When a promoted person gets the promotion email and an immediate reminder, should that be one email or two?

**A.** Someone who gets a place after the reminder time is sent the reminder at once, one time. Trips created or moved after the reminder time, a second reminder after a time change, and whether the promotion and reminder go in one email, I haven't thought about that. Your call.

**Q46.** Trips have `contacts`. How should they be set (a list of organiser member ids in `POST /trips` and `PATCH /trips/{id}`)? What does 'replies go to them' mean for emails (a Reply-To field in the outbox file, or details in the body)? Who may see their names, emails and phone numbers, and may members see them?

**A.** `contacts` is a list of organiser member ids. It starts as the organiser who made the trip and is changed with `PATCH /trips/{id}`. Replies go to all of them through `reply_to`, a list of addresses in each mail file. If no contact is left, it falls back to `club_contact` in the config. Who may see their details, I haven't thought about that. Your call.

**Q47.** May the first organiser (from ORGANISER_EMAIL) create other organisers? May an organiser be deleted, including the last one (I would refuse that)? If ORGANISER_EMAIL changes at a later start, should the old organiser keep their rights and the new address be added as another organiser?

**A.** I haven't thought about any of that. Your call.

**Q48.** A removed (switched-off) member's email is still on file. May an organiser add the same address again, or reactivate the old record, and should the old trip history stay attached to it?

**A.** I haven't thought about that. Your call.

**Q49.** API scope details: may a member see their own trips in the `GET /trips` list (with `me`) or only when reading one trip? Should `GET /trips` include past and cancelled trips by default, or offer an upcoming-only filter? Is `places` = 0 acceptable, and may a trip be created with a start time in the past? Should organisers be able to list all members (`GET /members`) and correct a member's name, email or phone (`PATCH /members/{id}`)? Besides promotion, which emails should a waiting member get (confirmation of being waitlisted, a note when their position moves)?

**A.** Trips are listed soonest first, and past trips are left out unless asked for. Cancelled trips stay in the list marked `"cancelled": true`, because a trip that vanishes makes people phone. Showing `me` in the list, places of 0, start times in the past, listing or correcting members, and other emails to waiting members: I haven't thought about those. Your call.

**Q50.** If sending a mail fails (the mail sender raises an error or an outbox write fails), should the server keep running and retry automatically (for example every minute until it succeeds), or only retry when an organiser asks? Should a reminder stay pending until it succeeds so that it counts as sent exactly once, and should the audit log record reminders sent?

**A.** Each reminder has to go out exactly once. How you make sure of that is your call. Automatic or organiser-triggered retries, and logging reminders, I haven't thought about. Your call.

**Q51.** For `GET /export` and `IMPORT_FILE`: should the export include phones and emails of all members (it holds personal data)? Should it exclude sessions and login tokens, since they are secrets (so people must log in again after a move)? If IMPORT_FILE is set but DATA_DIR already has data, should the server ignore the import, refuse to start, or overwrite (I would import only into an empty DATA_DIR and otherwise refuse to start)?

**A.** Yes, the export is everything, members' details included, plus the organiser log and the failed mail. The club must be able to take its data out whole. Leaving out sessions and tokens, and what to do if `IMPORT_FILE` is set but `DATA_DIR` isn't empty, I haven't thought about that. Your call.

**Q52.** May an organiser see full names and phone numbers of members who are only waiting (not going), in the trip view and in `GET /log`, or should the log hold only member ids and names?

**A.** Yes, organisers see all of it, waiting members included, with full names and phone numbers. Only members are kept to first name and initial. In `GET /log`, `by` and `member` are email addresses.

**Q53.** Operational defaults: if a data file is damaged at startup, refuse to start with a clear log message (my default)? Allow only one server process per DATA_DIR via a lock file (my default)? Is a brief pause for restarts and a clean shutdown on SIGTERM after the current request fine? Is it OK to keep the audit log, failed-mail list and outbox/ files forever? Should the login link base URL come from an optional environment variable (default https://club.example), and should the 3-links-per-hour limit answer a silent 200 with no mail sent rather than 429?

**A.** For the login limit, a fourth request in the hour sends no mail and gets exactly the same reply as usual, not a 429. Otherwise you'd give away that the address is being used. Damaged data files, a lock file, restarts and shutdown, how long files are kept, and the link base URL, I haven't thought about those. Your call.
