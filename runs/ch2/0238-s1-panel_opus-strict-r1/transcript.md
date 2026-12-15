# Questions put to the client, and the client's answers

**Q1.** When someone with a place drops out, should the first person on the waiting list get the place automatically, or be offered it and asked to confirm within a time limit? If offered, how long do they have before it passes to the next person?

**A.** Automatically. The first person waiting gets the place straight away and is emailed. It's fair, and it's no work for the organiser.

**Q2.** If an organiser reduces a trip's places below the number already going, what should happen to the people who no longer fit? Options: move the most recent sign-ups to the top of the waiting list, keep everyone and just block new sign-ups, or refuse the change. Should those affected be emailed, and should zero-place or already-started trips be allowed to change places?

**A.** Keep everyone. Nobody is removed: the trip is just over-full, takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself. On emailing those affected, and on zero-place or started trips, I haven't thought about that. Your call.

**Q3.** When an organiser increases a trip's places, should people on the waiting list be moved up automatically, in order, straight away, and be emailed?

**A.** Yes. They move up straight away by the normal rules, in order, and each one is emailed.

**Q4.** Should sign-up and drop-out close at some point before the trip (e.g. at the start time or a day before)? Can members sign up for, or drop out of, a trip that has already started or finished? After any cut-off, should members contact an organiser instead?

**A.** Sign-up closes when the trip starts, not before. Dropping out after the start is refused with a plain message saying the trip has started, and they still show as going. Nobody joins part-way either. On telling them to contact an organiser, I haven't thought about that. Your call.

**Q5.** If a place frees up close to the start (e.g. the night before), should the waiting list still move up automatically, or should it stop moving at some cut-off before the trip?

**A.** It stops moving automatically in the last 24 hours. Someone moved up an hour before may never see it, and the seat goes empty. Instead everyone waiting is emailed, and the first to accept with `POST /trips/{id}/accept` gets it. The 24 hours is `late_window_hours` in the config.

**Q6.** If someone drops out and then signs up again for the same trip, should they go to the back of the queue like anyone else, or get their old place back if it's still free?

**A.** Back of the queue, like anyone else.

**Q7.** How long before a trip should the reminder email go out (e.g. 24 hours, 48 hours, a fixed time the day before)? Should there be one reminder or several, and should timing differ per trip? If the server was down when a reminder was due, should it still be sent late (but not after the trip has started)?

**A.** One reminder, two days before, at 09:00 club time. That leaves time to fill a freed place before the 24-hour rule starts. The days and hour are `reminder_days` and `reminder_hour` in the config, so they're the same for every trip. If the server was down or restarted around then, each reminder still goes out exactly once. Whether a late one should stop at the start time, I haven't thought about. Your call.

**Q8.** Who should get the reminder: only people with a place, or also people still on the waiting list?

**A.** Only people with a place.

**Q9.** When an organiser changes a trip's date, time or title, should everyone going and waiting be emailed? Should the reminder be rescheduled to match, with a fresh one sent if the old one already went out?

**A.** I haven't thought about that. Your call.

**Q10.** When a trip is cancelled, should everyone going and waiting be emailed? Should the trip still appear in the trip list (marked cancelled) or disappear? If it was cancelled by mistake, can it be un-cancelled with people getting their places back?

**A.** Yes, everyone going or waiting is emailed. It stays in the list marked cancelled, with `cancelled: true`. A trip that vanishes makes people phone. On un-cancelling, I haven't thought about that. Your call.

**Q11.** Which changes should trigger an email to a member: getting a place, joining the waiting list, moving up from the waiting list, dropping out, trip time/title changed, trip cancelled, being removed from the club? Should members get confirmations of things they did themselves, or only of things they didn't do?

**A.** The one that matters most is that someone who gets a place from the waiting list is emailed. They have to know they're going. Ask me about specifics.

**Q12.** Should organisers be emailed automatically about anything, such as someone dropping out at short notice, a trip becoming full, or a removed member freeing up a place?

**A.** I haven't thought about that. Your call.

**Q13.** When an organiser deletes a member, should that member's upcoming places and waiting-list spots be freed and passed to the next person waiting, with emails to those affected? Should the removed member be told by email?

**A.** They're switched off, not deleted. Their places on future trips are freed and passed on by the normal rules, so whoever moves up gets the usual email. The removed member gets no mail.

**Q14.** When a member is deleted, should their personal details and past trip history be kept for the club's records or erased entirely for privacy? Should their sessions and unused login links stop working immediately, so a later login request from their address is treated like a stranger's?

**A.** Kept. The club wants its trip history, so they're switched off rather than erased, and past trips still show them. Once switched off they can't log in.

**Q15.** Can organisers also sign up for trips as ordinary walkers, taking a place like anyone else?

**A.** I haven't thought about that. Your call.

**Q16.** Should organisers be able to sign up, drop out, or reorder a specific member on a trip on their behalf (e.g. someone who phoned in), or do members always do it themselves?

**A.** Yes, an organiser can sign a member up or drop them out on their behalf, by passing `member_id` in the body. The member is emailed. Some members phone. Reordering isn't something I've decided, though. Your call.

**Q17.** Should any organiser be able to edit or cancel any trip, or only the organiser who created it? Are different roles likely later (e.g. a trip leader who manages only their own trips versus a club admin)?

**A.** Any organiser can do anything on any trip. On roles later, I haven't thought about that. Your call.

**Q18.** Can organisers make another member an organiser or remove organiser rights, can there be several organisers, and should the person affected be emailed?

**A.** There are several organisers, six or so. How someone becomes one or stops being one, and whether they're emailed, I haven't thought about. Your call.

**Q19.** Should deleting or demoting the last remaining organiser (including the first one from ORGANISER_EMAIL, or an organiser deleting themselves) be blocked so the club can't lock itself out?

**A.** I haven't thought about that. Your call.

**Q20.** Should ordinary members see who else is going or waiting on a trip (perhaps names only), or only the count of places taken and their own status?

**A.** A member who has a place sees the others going as first name and initial, like "Mary O.", in a `going` list. A member without a place sees only how many are going. Nobody but organisers sees the waiting list. Phone numbers must not get around.

**Q21.** Should phone numbers be visible only to organisers, or also to other walkers on the same trip (e.g. for lift-sharing)? Should organisers see members' email addresses? Is a phone number required when adding a member?

**A.** Phone numbers are for organisers only. The committee worries about them getting around. On organisers seeing email addresses, and on whether a phone number is required, I haven't thought about that. Your call.

**Q22.** Should the trip list show past and cancelled trips or only upcoming ones, and in what order (soonest first)? Do you need draft or hidden trips that members can't see yet?

**A.** Soonest first, with past trips left out unless asked for. Cancelled trips stay in, marked cancelled. On drafts or hidden trips, I haven't thought about that. Your call.

**Q23.** Should each member see in the trip list whether they are going or waiting, and their waiting-list position? Should they be emailed whenever their position changes, or only when they get a place?

**A.** A member reading a trip sees their own state in `me`: going, waiting with their position, offered, or none. They aren't shown how long the list is. They're emailed when they get a place. On emails when the position changes, I haven't thought about that. Your call.

**Q24.** Should there be a limit on how many trips or waiting lists one member can join at once, a cap on waiting-list size, or priority rules (e.g. people who missed out last time go first)?

**A.** No priority rules: first come, first served. On limits or caps, I haven't thought about that. Your call.

**Q25.** Can a member sign up a guest, partner or child taking more than one place? Can two members (e.g. a couple) share one email address, and if so how should login work for them?

**A.** A member can bring one guest per trip, named in `guest_name`, and the guest takes a place. Partners come along, but more than one crowds members out. Two members can't share an address. Every member has their own, and a second member with the same address is refused.

**Q26.** What other trip information do members need: meeting point, description, difficulty, distance, end time, cost, leader or organiser contact? Should organisers be able to add their own fields without a code change?

**A.** I haven't thought about that. Your call.

**Q27.** How long should a login link stay valid, and should it work only once, or more than once (e.g. clicked on a phone and then a laptop)?

**A.** Seven days, and it works more than once. Members open mail days late and click twice.

**Q28.** How long should a login session last before a new link is needed (e.g. 30 days, 1 year, until logout)? Should there be a logout, should organisers be able to end all of a member's sessions (e.g. after a lost phone), and should organiser accounts get shorter sessions or extra checks?

**A.** Ninety days. On logout, ending sessions, or different rules for organisers, I haven't thought about that. Your call.

**Q29.** If someone who isn't a member requests a login link, should they get nothing, or an email saying they're not a member? Should the on-screen reply look identical to a real member's, so nobody can tell who is in the club?

**A.** A stranger gets nothing, and the on-screen reply is identical to a member's. Otherwise anyone can find out who's in the club.

**Q30.** Should login-link requests be limited per address (e.g. a few per hour) to stop inbox flooding? Should repeated failed token attempts be limited? Should the link email say when it was requested, so members can spot one they didn't make?

**A.** Yes, at most three links per address per hour. It stops someone filling a member's inbox. On failed token attempts, and on putting the request time in the email, I haven't thought about that. Your call.

**Q31.** Can members see and change their own name, phone and email, or only organisers? If an email address changes, how should it be handled, and should the old address be notified?

**A.** I haven't thought about that. Your call.

**Q32.** What sender name, from-address, subject lines and tone should emails use? Which local time zone should times be shown in? Should organisers be able to edit email wording themselves, or is fixed wording in the code fine?

**A.** Plain text, and replies go to the trip's contacts by name through `reply_to`. No no-reply address, because they reply to emails. Times are in the club's own time zone, `timezone` in the config. The wording lives in files under `templates/`, so the secretary can change it without touching code. Sender name and subject lines, I haven't thought about. Your call.

**Q33.** What should emails contain? Could trip titles and times be sensitive (e.g. revealing when a house is empty)? Should they mention other members' names (e.g. 'X dropped out')? Should reminders list who else is going or the organiser's contact? Should promotion emails say clearly how to drop out?

**A.** The reminder says how to drop out. The rest, I haven't thought about. Your call.

**Q34.** How long should personal data be kept, such as past trips, attendance lists and old outbox emails, before it is deleted?

**A.** I haven't thought about that. Your call.

**Q35.** Do you need a record of who did what (which organiser created, changed or cancelled a trip or deleted a member, and when someone dropped out) for accountability or disputes?

**A.** Yes. Anything an organiser does for someone else, or to a trip, is recorded with who and when, and organisers can read it at `GET /log`. When a member says "I never dropped out", someone has to be able to check.

**Q36.** What will pick up and send emails from the outbox, and should the server tidy old outbox files itself? Will a real mail server (SMTP or a provider's API) replace it later, and might SMS to stored phone numbers be wanted?

**A.** How mail is sent must be swappable by a setting, `MAIL_SENDER`, naming a module with `send(message)`. The default just writes to the outbox. The club will move to a mail service later. On tidying the outbox and on SMS, I haven't thought about that. Your call.

**Q37.** How will this be run: on the public internet behind someone else's HTTPS? Who looks after it day to day? Is copying DATA_DIR while it runs acceptable as a backup? Should anything, such as phone numbers, be encrypted on disk?

**A.** I haven't thought about that. Your call.

**Q38.** Roughly how many trips run at once and how far ahead are they scheduled? Is membership likely to grow well beyond 200 or be shared with other clubs, such that a real database may be needed later?

**A.** I haven't thought about that. Your call.

**Q39.** Are any of these likely later: payment or deposits before a place is confirmed, recurring trips, a CSV or attendance export, or members choosing which emails they receive?

**A.** I haven't thought about that. Your call.

**Q40.** Should settings like reminder timing, link and session lifetime and the club's web address be configurable without code changes? Should the API be versioned (e.g. /v1/), with replies allowed to gain new fields over time?

**A.** Yes, the club's values live in `DATA_DIR/config.json`, not in code. The numbers will be argued about at the next committee meeting. Versioning the API is up to you.

**Q41.** In the last 24 hours, when a freed place is offered to everyone waiting, how long does the offer stay open: until the trip starts, or should it expire or be withdrawn earlier (for example if the person who dropped out re-joins)? Can people who join the waiting list after the offer was sent also accept it? If nobody accepts, does the place simply stay empty, and should an organiser be told?

**A.** The offer stays open until the trip starts. If the place is still empty a set number of hours before the start, the trip's contacts are emailed. That's `empty_place_alert_hours` in the config, 6 unless changed. On withdrawing the offer early, or letting later joiners accept it, I haven't thought about that. Your call.

**Q42.** In the last 24 hours, if two or more places free up, does each go out as a separate offer, with the first people to accept each getting one? Once the places are taken, should the others who were offered be emailed that it's gone, and do they keep their old order on the waiting list?

**A.** As soon as a place is taken, everyone else who was sent the offer is emailed that it has gone, so nobody is left thinking they might be going. How several places are split up, and whether people keep their old order, I haven't thought about. Your call.

**Q43.** In the last 24 hours, if a place is free and someone not on the waiting list signs up, do they get it straight away, or must the people already waiting get the first chance?

**A.** I haven't thought about that. Your call.

**Q44.** When a member brings a guest and only one place is left, should the member take the place and the guest go on the waiting list, or should they wait together as a pair until two places are free? Can a member add, change or remove their guest after signing up (and does a guest added later to a full trip go to the back of the waiting list)? If the member drops out, does the guest's place go too?

**A.** They wait together as a pair until two places are free. The guest never holds a place alone, and a guest never waits alone either. Adding a guest later is a second `POST /trips/{id}/signup` with `guest_name`. On a full trip that's refused with a plain message and the booking stays as it was. If the member drops out, the guest goes too. On changing or removing a guest, I haven't thought about that. Your call.

**Q45.** Who are a trip's 'contacts' that replies go to: the organiser who created the trip, named leaders the organiser sets per trip, or all organisers? If a trip has none, who gets replies? And is it acceptable for every member who gets a trip email to see those contacts' personal email addresses, or should replies go to one shared club address instead?

**A.** Each trip has its own list of `contacts`, chosen from the organisers. It starts as the organiser who made the trip and can be changed with `PATCH /trips/{id}`. Replies go to all of them. If none is left, replies go to `club_contact` in the config.

**Q46.** When an organiser signs a member up on their behalf, can they put them on a full trip over the limit or after it has started, or are they held to the same rules as members? On an over-full trip, should the waiting list stay frozen until there's a genuinely free place?

**A.** On an over-full trip, yes, the waiting list stays put. A drop-out moves nobody up until the trip is back below its number of places. Whether organisers acting for a member are held to the same limits, I haven't thought about. Your call.

**Q47.** If an organiser moves a trip's start time, should everyone going and waiting be emailed, and should a reminder that already went out be sent again for the new time? If a trip is created or moved so its reminder time has already passed, should the reminder go out at once or not at all? If the move takes the trip into or out of the last 24 hours, should open late offers be withdrawn and the matching rules take over? And if the clock jumps backwards or a trip is moved later, should things already done (reminders, closed sign-ups) be undone or reopened?

**A.** Even if the clock jumps around, each reminder goes out exactly once. The rest, about moving trips, emails and late offers, I haven't thought about. Your call.

**Q48.** Should members be emailed to confirm things they did themselves (signing up, joining the waiting list, dropping out), or only about things done to them by an organiser or by the system? Should they be emailed when they move up the waiting list without yet getting a place? And should organisers be emailed when someone drops out in the last 24 hours?

**A.** I haven't thought about that. Your call.

**Q49.** If sending an email fails (for example the mail service is down), should the member's action still succeed with the email kept and retried later, and for how long before giving up? When an email finally fails, who should find out and how: an email to organisers, an entry in GET /log, or a list organisers can read?

**A.** The action still succeeds. A sign-up must not be lost because the mail is down. The failed mail is kept, and organisers can list failures at `GET /mail/failures`. On retrying, and for how long, I haven't thought about that. Your call.

**Q50.** Who may make someone an organiser or remove organiser rights: any organiser, or only the original organiser from ORGANISER_EMAIL? Should the club be stopped from removing its last organiser, should all organisers be emailed when the list changes, and are separate roles (such as a trip leader who manages only their own trips) likely to be wanted later?

**A.** I haven't thought about that. Your call.

**Q51.** Can members change their own name, phone or email, or only organisers? Since the email address is how people log in, should a change of email be restricted or confirmed, and should the old address be told?

**A.** I haven't thought about that. Your call.

**Q52.** Should other walkers see the going list at all for current and past trips, can a member opt out of appearing as 'Mary O.', and should guests' names be shown to other walkers or only to organisers?

**A.** A member with a place sees the others going as first name and initial, like "Mary O.". A member without a place sees only how many are going. On past trips, opting out, and guests' names, I haven't thought about that. Your call.

**Q53.** When a member is switched off, should their phone and email be erased (keeping only their name for trip history) or kept, and can they be switched back on with their history? How long should the activity log, old outbox emails and switched-off members' records be kept before deletion, if ever?

**A.** They're kept, not erased. The club wants its trip history, and a switched-off member just can't log in. On switching them back on, and how long anything is kept, I haven't thought about that. Your call.

**Q54.** When config.json changes (for example reminder_days, late_window_hours or timezone), should new values take effect without a restart, and should they also apply to trips already scheduled, including reminders not yet sent? Should times in emails always be shown in the club's timezone?

**A.** The config is read at start, so a change needs a restart. Yes, times in emails are always in the club's zone, `timezone` in the config, written as 24-hour HH:MM. Whether new values apply to trips already scheduled, I haven't thought about. Your call.

**Q55.** Besides title, start time and places, should a trip have a meeting point, description, or other details (distance, cost) that members see and that go in the reminder, and should trips accept extra fields so the screens can add them without a server change?

**A.** I haven't thought about that. Your call.
