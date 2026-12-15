# Questions put to the client, and the client's answers

**Q1.** When a place frees up (someone drops out or is removed, or `places` goes up), should the first person waiting be moved to going automatically, first come first served, and emailed, or be offered the place and have to confirm within a time limit? The contract has only 'going' and 'waiting', with no 'offered' state.

**A.** Moved up automatically: the first person waiting gets the place and is emailed. It's fair and it's no work for the organiser.

**Q2.** If an organiser reduces `places` below the number already going, should the change be refused, should everyone keep their place with the trip over-full, or should the latest sign-ups be moved to the front of the waiting list?

**A.** Nobody loses their place. The trip is over-full, it takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q3.** Can members sign up and drop out at any time before the trip starts, or is there an earlier cut-off? Does automatic promotion from the waiting list also stop at some point, leaving an organiser to sort it out by hand?

**A.** Members can sign up right up to the start; there's no earlier cut-off. Promotion doesn't stop, but in the last 24 hours (`late_window_hours` in the config) nobody is moved up automatically. Everyone waiting is emailed and the first to accept with `POST /trips/{id}/accept` gets it. Someone moved up an hour before may never see it, and the seat goes empty.

**Q4.** Which changes to a trip (title, start time, places, cancellation) should email people, and should those on the waiting list be told as well as those going?

**A.** A cancelled trip emails everyone who is signed up or waiting. A trip that just goes quiet makes people phone. Ask me about specifics.

**Q5.** Should members be emailed to confirm their own actions, such as signing up or dropping out, or only about changes made by someone or something else (promotion, removal, trip changes)?

**A.** I haven't thought about that. Your call.

**Q6.** When a member is removed with `DELETE /members/{id}`, should they be logged out immediately, taken off all future trips and waiting lists with the next person promoted, and emailed about it?

**A.** They're switched off, not deleted, so they can't log in any more. Their places on future trips are freed and passed on to whoever's waiting, and past trips still show them. They don't get an email about it.

**Q7.** How long before a trip should the reminder go out, is there just one, and should people on the waiting list get it as well as those with a place?

**A.** One reminder, two days before at 09:00 club time, and only to people with a place. It should say how to drop out. Two days gives time to fill a freed place before the 24-hour rule starts. Put the numbers in the config as `reminder_days` and `reminder_hour`.

**Q8.** Can organisers sign up or drop out a particular member on their behalf, for example someone who phones in?

**A.** Yes, some members phone. The organiser's sign-up or drop-out carries a `member_id` (and `guest_name` if wanted), and the member is emailed. A member can't do that for someone else.

**Q9.** Should members see their own status on each trip (going, waiting and position, or not signed up) in `GET /trips` and `GET /trips/{id}`?

**A.** Yes, they should always see where they stand. `GET /trips/{id}` gives a member `me` with a `status` of going, waiting, offered or none, plus their own `position` when waiting. They don't see how long the waiting list is or who's on it.

**Q10.** May ordinary members see the names of who else is going, or only the number of places taken?

**A.** A member with a place sees who else is going as first name and initial, like "Mary O.", in a `going` list. A member without a place sees only how many are going. Phone numbers and full names are for organisers only, because phone numbers must not get around.

**Q11.** Once a trip has started, should sign-ups, drop-outs, edits, cancellation and promotion all be refused? Is cancellation permanent, or can a cancelled trip be reinstated?

**A.** Sign-ups are refused once it has started. A drop-out after the start is refused too, with a plain message that the trip has started, and they still show as going. I haven't thought about edits, cancellation, promotion or reinstating a cancelled trip. Your call.

**Q12.** If someone drops out and later signs up again, do they join the back of the queue like anyone else?

**A.** Yes, they go to the back.

**Q13.** If someone signs up or is promoted after the reminder time has passed, should they get the reminder straight away or not at all?

**A.** Straight away, once.

**Q14.** If an organiser moves a trip's start time after reminders have gone out, should people get a fresh reminder for the new time?

**A.** I haven't thought about that. Your call.

**Q15.** Should `GET /trips` and `GET /trips/{id}` include past and cancelled trips, and if so should they be clearly marked? The trip fields include no status.

**A.** Past trips are left out unless someone asks for them, and the list runs soonest first. A cancelled trip stays in the list marked `"cancelled": true`, because a trip that vanishes makes people phone.

**Q16.** Do organisers need to be emailed about anything, such as a drop-out close to the trip or a change to a trip?

**A.** I haven't thought about that. Your call.

**Q17.** Do organisers who go on a trip sign up like other members and take up one of the limited places?

**A.** I haven't thought about that. Your call.

**Q18.** How long should an emailed login link stay valid, and should it work only once? How long should a member then stay logged in, and do you need a log-out action?

**A.** Seven days, and it works more than once. They open mail days late and click twice, and nothing here is worth stealing. Once in, they stay logged in for 90 days. I haven't thought about a log-out. Your call.

**Q19.** Do organisers need to edit a member's name, email, phone or organiser status without removing and re-adding them, and to see a list of all members? The contract has no call to list them.

**A.** I haven't thought about that. Your call.

**Q20.** Should it be impossible to remove or demote the last remaining organiser, including an organiser removing themselves?

**A.** I haven't thought about that. Your call.

**Q21.** Do you have an existing member list (such as your 200 members) to import in bulk, or will organisers add people one at a time? If importing, what format is it in, and does it have duplicates or missing details?

**A.** I haven't thought about that. Your call.

**Q22.** Should email addresses be treated as the same regardless of capitals and surrounding spaces, both at login and when adding members, with duplicates refused?

**A.** Yes. Compare addresses ignoring case and spaces, and refuse a second member with the same address.

**Q23.** Could two members ever share one email address, such as a couple or family?

**A.** No, every member has their own address. A second member with an address already in use is refused.

**Q24.** Are name and phone required for every member, and what should the first organiser have, given that `ORGANISER_EMAIL` supplies only an email address?

**A.** I haven't thought about that. Your call.

**Q25.** When a member is removed, should their past trip history be kept with their name and phone, or should their personal details be erased?

**A.** Kept. A removed member is switched off, not deleted, because the club wants its trip history.

**Q26.** Can a removed member's email be added again, and if so should their old record and history be restored or a new member created?

**A.** I haven't thought about that. Your call.

**Q27.** If the same sign-up or drop-out is sent twice (double click or retry), or someone not on a trip drops out, should it succeed quietly with no change and no second email, or be refused with an error?

**A.** It succeeds and returns where they stand, with a 200 and the same state as the first time, including position if waiting. They click twice, and an error makes them phone.

**Q28.** If the server was down when a reminder was due, should it send it late on restart, provided the trip hasn't started, or skip it?

**A.** Send it. Each reminder goes out exactly once, restart or not.

**Q29.** Should times in emails be shown in one local time zone, and if so which? Some systems lack the time zone database Python relies on.

**A.** Yes, every time is in the club's own zone, set once as `timezone` in the config, `Europe/London` if it's not set. Everyone is in one place, so "9:00" must mean 9:00.

**Q30.** Who will turn the outbox JSON files into real email, and do they expect to delete or move the files once sent?

**A.** The club will move to a mail service later. That gets plugged in with the `MAIL_SENDER` setting, which names a Python module with `send(message)`, and nothing else changes. I haven't thought about what happens to the files. Your call.

**Q31.** Do trips need more than title, start time and places, such as a meeting point, description, end time or cost?

**A.** I haven't thought about that. Your call.

**Q32.** If someone requests a login link for an email that isn't a member, is it right to reply 200 as usual and send nothing, so the member list isn't revealed?

**A.** Yes. The same reply, same status and body, whether or not it's a member, and nothing is sent or created for a stranger. Otherwise anyone can find out who's in the club.

**Q33.** Will the screens be a web page on a different address that calls this service directly from the browser, so that cross-origin access must be allowed?

**A.** That's up to you.

**Q34.** Will this run for real on Python's built-in `http.server`, which its own docs warn against for production, and if so will something like an HTTPS reverse proxy sit in front of it?

**A.** That's up to you.

**Q35.** Which exact Python 3 version and operating system (Linux, macOS or Windows) will your real host use? Available standard-library features, file locking, atomic renames and time zone data can differ.

**A.** That's up to you.

**Q36.** Is Python's bundled `sqlite3` available on your host and acceptable for storage, or must data be kept in plain files that someone can open and edit by hand?

**A.** That's up to you.

**Q37.** Is it safe to assume only one server process ever uses a given `DATA_DIR`, with no second copy running during restarts or upgrades?

**A.** That's up to you.

**Q38.** Do you need a record of who did what and when (sign-ups, drop-outs, promotions, organiser changes) to settle disputes, and how long should past trips and members' personal details be kept before deletion?

**A.** Yes for what organisers do for someone else or to a trip: record who, what and when, and let organisers read it at `GET /log`. When a member says "I never dropped out", someone has to be able to check. I haven't thought about how long to keep things. Your call.

**Q39.** Can one member sign up for two trips at overlapping times, or should that be refused?

**A.** I haven't thought about that. Your call.

**Q40.** Should organisers be able to create a trip with a start time in the past, for example to record one that already happened?

**A.** I haven't thought about that. Your call.

**Q41.** When a sign-up includes `guest_name`, is the guest a second person who takes their own limited place (rather than a non-member going instead of the member)? If so, do member and guest move as a pair or separately for going, waiting, promotion, last-minute offers and drop-out? For example: what happens if only one place is left, can the guest stay if the member drops out or is removed from the club, can the guest be dropped alone, and who is offered and may accept a last-minute place for a waiting guest?

**A.** Yes, the guest is a second person and takes their own place, so a booking with a `guest_name` counts 2 in `places_taken`. Member and guest move as one booking, and the guest never holds a place alone, so the guest goes when the member drops out or is removed. With one place free and a pair first in line, the pair waits for two places and a single behind them gets the one, because an empty seat is worse than a skipped turn. The pair stays first. A last-minute offer for a waiting guest goes to the member whose booking it is. I haven't thought about dropping the guest alone. Your call.

**Q42.** Can members bring a guest when they sign themselves up, or can only organisers add one on their behalf? How many guests may one member have on a trip?

**A.** Members can bring a guest themselves by adding `guest_name` when they sign up. It's one guest per trip, because partners come along and more than one crowds members out.

**Q43.** In the last 24 hours, if a place is free but people are still waiting and haven't accepted, can someone not yet on the list sign up and take it directly, or must they join the waiting list behind the others?

**A.** I haven't thought about that. Your call.

**Q44.** When a trip is full, or over-full because you reduced `places`, should a new sign-up join the waiting list or be refused outright (you said it "takes no more sign-ups")? Can an organiser still squeeze someone in over the limit?

**A.** A new sign-up on a full or over-full trip joins the waiting list and is told their position. It isn't refused. I haven't thought about an organiser squeezing someone in over the limit. Your call.

**Q45.** In the last 24 hours, does `offered` mean every waiting member who has been emailed about a free place, until someone accepts it or the trip starts? Do those who don't get it stay on the waiting list in their old order?

**A.** In the last 24 hours everyone waiting is emailed about the free place, and the first to accept with `POST /trips/{id}/accept` gets it. I haven't thought about the exact meaning of `offered` or about the order afterwards. Your call.

**Q46.** If the mail service is down or refuses a message, should we keep retrying until it goes, even at the risk of someone occasionally getting it twice, or try once and only record the failure?

**A.** If the mail fails, the sign-up or whatever else they did still succeeds. A sign-up must not be lost because the mail service is down. The failed mail is kept, and organisers can list failures at `GET /mail/failures`. Whether to retry is your call.

**Q47.** Should `GET /log` also record members' own sign-ups, drop-outs and accepted places, and automatic moves off the waiting list, so that "I never dropped out" can be checked even when no organiser was involved?

**A.** What I need logged is what organisers do for someone else or to a trip. I haven't thought about logging members' own actions or the automatic moves. Your call.

**Q48.** Can an organiser accept a last-minute place for a member who phones, using `member_id` as with sign-up and drop-out?

**A.** I haven't thought about that. Your call.

**Q49.** Where should a guest's name appear (the organiser's `going` and `waiting` lists, other members' `going` list, emails), and how should a guest be shown, given that they have no member record or phone number of their own?

**A.** In the organiser's `going` and `waiting` lists, the entry carries `guest_name`. I haven't thought about other members' lists or the emails. Your call.

**Q50.** If a trip's start time changes, should everyone going and waiting be emailed? Should a change to only the title or number of places email nobody?

**A.** I haven't thought about that. Your call.

**Q51.** The reminder should say how to drop out, but there are no screens yet, so what should it tell people to do (for example, visit a particular web address or contact an organiser)?

**A.** I haven't thought about that. Your call.

**Q52.** Do you or your future mail service already have a definition of what `send(message)` receives and returns? If not, we'll pass a dict with `to`, `subject`, `body` and `kind`, and treat a normal return as sent and an exception as failed.

**A.** There's nothing beyond this: `send(message)` gets the same dict that would have been written to the outbox. Your plan for what it returns and what counts as failed is your call.

**Q53.** Where should the settings (`timezone`, `reminder_days`, `reminder_hour`, `late_window_hours`, `MAIL_SENDER`) live: a config file or environment variables? Do you, whoever runs the service or the mail provider expect a particular name, format or location? If not, we'd assume a `config.json` in `DATA_DIR`, with defaults if it's missing.

**A.** The club's values go in `DATA_DIR/config.json`, with every key optional and read at start: `timezone`, `reminder_days`, `reminder_hour`, `late_window_hours` and the rest. The numbers will be argued about at committee, so they shouldn't be in code. `MAIL_SENDER` is an environment variable.

**Q54.** When `MAIL_SENDER` is set, should your mail module replace the outbox files entirely, or should both happen?

**A.** It replaces the outbox. When `MAIL_SENDER` is set, its `send` gets every message and the outbox stays empty.

**Q55.** If a setting is mistyped or invalid (say an unknown time zone or a mail module that won't load), should the server refuse to start with a clear message rather than fall back to a default?

**A.** Yes, refuse to start. A bad `config.json` or an unknown `timezone` should make the server print one plain line and exit with a non-zero status, never fall back quietly. I haven't thought about a mail module that won't load. Your call.
