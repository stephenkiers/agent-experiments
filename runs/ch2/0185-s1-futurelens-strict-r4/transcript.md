# Questions put to the client, and the client's answers

**Q1.** When a place opens up (someone drops out), should the first person on the waiting list be promoted automatically and emailed, or should it be offered for them to accept or an organiser to confirm? If offered, how long do they have to respond? If the next person has since been removed as a member, should we silently skip to the one after?

**A.** Yes, promote the first person waiting automatically and email them, because that's fair and makes no work for the organiser. In the last 24 hours before a trip it's different: everyone waiting is emailed and the first to accept with `POST /trips/{id}/accept` gets it, because someone moved up an hour before may never see the email. I haven't thought about a removed member being next in line. Your call.

**Q2.** When an organiser raises a trip's places, should waiting people be promoted automatically, in order, and emailed?

**A.** Yes. They move up by the normal rules, in order, and each one gets an email.

**Q3.** If an organiser reduces a trip's places below the number already going, what should happen: refuse the change, keep everyone, or move the last sign-ups back to the waiting list (with an email)?

**A.** Keep everyone, because the tool doesn't throw anyone off a trip by itself. The trip is just over-full and takes no more sign-ups, and the organiser sorts it out.

**Q4.** Should signing up for a trip that has already started, is in the past, or has been cancelled be refused with a clear error? (Developer 2 plans to refuse all of these.)

**A.** Yes, nobody can sign up once a trip has started, and that includes past trips. The refusal needs a `message` in a full plain sentence a member could read. I haven't thought about cancelled trips. Your call.

**Q5.** Should members be able to drop out right up to the start of the trip, or is there a cutoff (e.g. no changes within some hours of the start)? Should a late dropout be treated differently, and can they drop out after the trip has started?

**A.** No cutoff, they can drop out right up to the start. In the last 24 hours the freed place isn't handed on automatically; everyone waiting is emailed and the first to accept gets it. After the trip has started it's too late: refuse with a plain message saying the trip has started, and they stay down as going.

**Q6.** When an organiser cancels a trip, should everyone going and waiting be emailed, should reminders stop, can the trip still be edited, and should it stay visible in the list marked as cancelled or disappear?

**A.** It stays in the list marked `cancelled: true`, and everyone signed up or waiting is emailed, because a trip that vanishes makes people phone. I haven't thought about reminders or editing a cancelled trip. Your call.

**Q7.** How long should a login link stay valid and should it be single-use? How long should a session last before the member must log in again? (Developer 2 plans 15 minutes single-use for links and 30 days for sessions.) Is it acceptable for us to choose these now and make them configurable later?

**A.** A link works for 7 days and can be used more than once, and staying logged in lasts 90 days. Members open mail days late and click twice, and nothing here is worth stealing. Whether those numbers are configurable I haven't thought about. Your call.

**Q8.** Should a login request for an email that isn't a member reply identically to a known one (200, no email sent) so the API can't reveal who is a member, or return an explicit error?

**A.** Identical: same status and same body whether or not they're a member. Otherwise anyone can find out who's in the club.

**Q9.** Can members see who else is going on a trip (names), or only counts? Should phone numbers and other member details be visible only to organisers, and should members never have a way to list other members' data?

**A.** A member who has a place sees the others going as first name and initial, like "Mary O.". Full names and phone numbers are for organisers only, and a member without a place sees only how many are going. Phone numbers must not get around.

**Q10.** Should members see their own status on a trip (going / waiting / position) in GET /trips and GET /trips/{id}, rather than just counts?

**A.** Yes. Give them a `me` field with their status (going, waiting, offered or none) and their `position` when waiting. They aren't shown how long the waiting list is or who's on it, but organisers see all of it.

**Q11.** How long before a trip should the reminder go out (e.g. 24 hours), and should it go only to people going, not those waiting?

**A.** One reminder, 2 days before at 09:00 club time, only to people with a place, and it says how to drop out. Two days leaves time to fill a freed place before the 24-hour rule starts. Put the numbers in config as `reminder_days` and `reminder_hour`.

**Q12.** If an organiser changes a trip's start time, should everyone going and waiting be emailed, and should the reminder move to the new time (and be re-sent if already sent)?

**A.** I haven't thought about that. Your call.

**Q13.** If the server is restarted or the clock jumps past a reminder time while it was down, should the missed reminder still be sent once, and must it never be sent twice?

**A.** Yes, each reminder is sent exactly once, never missed and never twice.

**Q14.** When an organiser deletes a member, should their trip places be released (promoting waiting people), their waiting spots and future sign-ups removed, their sessions stop immediately, and should they be emailed?

**A.** Switch them off rather than delete them, so they can't log in. Free their places on future trips, and pass those places on by the normal rules. The removed member gets no email.

**Q15.** When a member is removed, should their past trip history and sign-ups be kept (e.g. attendance or safety/insurance records) or their personal data erased entirely?

**A.** Keep it. They're switched off, not deleted, and past trips still show them, because the club wants its trip history.

**Q16.** Can organisers create other organisers (organiser: true on POST /members), promote or demote them later, and should those changes be tracked (who did what)?

**A.** I haven't thought about that. Your call.

**Q17.** Can an organiser delete themselves or the last remaining organiser, and should the first organiser from ORGANISER_EMAIL be protected from deletion?

**A.** I haven't thought about that. Your call.

**Q18.** If a member signs up twice for the same trip, or drops out when not signed up, should that be an error or silently succeed (returning current status)?

**A.** Silently succeed: a 200 with their current state, same place or same waiting position, and no second place taken. They click twice, and an error makes them phone.

**Q19.** Should GET /trips include past and cancelled trips, or hide them by default?

**A.** Past trips are left out unless asked for, soonest first. Cancelled trips stay in the list, marked `cancelled: true`.

**Q20.** Must member email addresses be unique, and should matching and login ignore upper/lower case?

**A.** Yes, every member has their own address, and a second member with the same one is refused. Compare addresses ignoring case and spaces, for login too.

**Q21.** Are there limits you want enforced on trips: minimum/maximum places, title length, and refusing a start time in the past when creating a trip?

**A.** I haven't thought about that. Your call.

**Q22.** Should we limit login-link requests per email address and per client to prevent email flooding (about 5 per hour per email planned)?

**A.** At most 3 login links per email address per hour, counting addresses that aren't members too, and the reply stays the same either way. It stops someone filling a member's inbox. Per client I haven't thought about. Your call.

**Q23.** If a member drops out and later signs up again, do they go to the back of the waiting list or keep any earlier position? Should a waiting person's position in emails and replies update as others ahead drop out?

**A.** They go to the back. And yes, their position should always be current, counting from 1 with no gaps.

**Q24.** Should members be able to view and edit their own profile (name, phone, email) later, and do you have data-protection obligations (e.g. GDPR export or erase on request) we should design for now?

**A.** I haven't thought about that. Your call.

**Q25.** Do trips need extra details such as location, description, meeting point, difficulty, cost, or payments/deposits, now or later, so the trip record should allow added fields without breaking existing clients?

**A.** I haven't thought about that. Your call.

**Q26.** Should we cap request body size and field lengths (e.g. 10 KB body, name 100 chars) to prevent abuse?

**A.** I haven't thought about that. Your call.

**Q27.** Is it okay for outgoing emails and logs to omit phone numbers, and for stored login tokens to be saved only as hashes?

**A.** Phone numbers are for organisers only, so they shouldn't go anywhere members can see them. How you store tokens is up to you.

**Q28.** Can members be on several trips with overlapping times, or should that be restricted?

**A.** I haven't thought about that. Your call.

**Q29.** Roughly how many members, trips and emails per year should this handle, and is it OK to keep all data in simple files under DATA_DIR with old trips never purged? Might you later need a real database, backups, or exports (e.g. CSV of members)?

**A.** About 200 members. How you store it is up to you, but an organiser must be able to take everything out as one JSON file with `GET /export`, and a new server must be able to start from it with `IMPORT_FILE`. The club has to be able to leave.

**Q30.** Is it acceptable to keep outbox files forever, or should old ones be cleaned up after some time?

**A.** I haven't thought about that. Your call.

**Q31.** Will other systems (front-end, website, calendar feeds, a real mail service) need to integrate within two years, so the API should be versioned and the outbox swappable for a real mailer?

**A.** Yes, the club will move to a mail service later, so make how mail is sent swappable by a setting. `MAIL_SENDER` names a Python module with `send(message)`, and the default writes to the outbox.

**Q32.** Do you expect the club to keep trip history for years (browsable past trips, attendance counts per member), or can old trips be archived or deleted?

**A.** I haven't thought about that. Your call.

**Q33.** Is the club likely to grow beyond ~200 members or run multiple groups/branches with their own organisers, so data separation per group should stay possible?

**A.** I haven't thought about that. Your call.

**Q34.** Do you foresee other sign-up features such as guests/plus-ones, signing up friends, per-trip waivers or emergency contacts, or places reserved for certain members?

**A.** Guests, yes: a member may bring one named guest per trip, sent as `guest_name`, and the guest takes a place. Partners come along, but more than one crowds members out.

**Q35.** Will reminders need to be configurable later (different lead times, per-member preferences, email opt-out, SMS)?

**A.** The reminder days and hour should live in `DATA_DIR/config.json`, not in code, because they'll be argued about at the next committee meeting. Beyond that I haven't thought about it. Your call.

**Q36.** Do you expect recurring trips (e.g. weekly walks) or multi-day/multi-leg trips that need a different shape than a single start time?

**A.** I haven't thought about that. Your call.

**Q37.** What time zone is 'club time' for the 09:00 reminder and the 24-hour window (e.g. the IANA name Europe/London), should it follow daylight saving, and should it be a config.json setting (or could it change in future)?

**A.** Every time is in the club's own time zone, set once as `timezone` in `DATA_DIR/config.json` (an IANA name, `Europe/London` if absent). Everyone is in one place, so 9:00 must mean 9:00 on the club's clock, summer or winter.

**Q38.** In the last 24 hours, when a place opens and everyone waiting is emailed and the first to accept wins: what should `me` show while the offer is open (status 'offered', with the waiting position still counting as normal?), what should accept return to someone who is too late or not on the waiting list, should the other waiting people be told when it is taken, and is it fine for the place to stay empty if nobody accepts before the trip starts?

**A.** While the offer is open their `me` status is `offered`. Whether a position still shows alongside it I haven't thought about; your call. Anyone who accepts after the place has gone, or who isn't waiting, is told plainly that it has gone, but a repeat accept by the winner succeeds. As soon as the place is taken, everyone else who was offered it gets an email saying it has gone. If nobody accepts, the offer stays open until the trip starts. If the place is still empty `empty_place_alert_hours` before the start (6 unless changed), the trip's organisers are emailed.

**Q39.** In the last 24 hours, does the same offer rule apply when an organiser raises the number of places, a member drops out, or a member is removed, and when several places are free may each waiting person accept until they are all gone?

**A.** Yes for a drop-out and for a removed member: in the last 24 hours their freed place is offered to everyone waiting, and the first to accept gets it. I haven't thought about raising the places inside the last 24 hours, or about several places being free at once. Your call.

**Q40.** Does a guest take a place (member plus guest = 2 places)? If only one place is free when a member signs up with a guest, should they be refused, should the member go on the list without the guest, or should both wait? And when the freed place is only one, should a waiting member with a guest be skipped for the next single person, or should the list hold until two places are free?

**A.** Yes, a guest takes a place: a sign-up with `guest_name` counts 2 in `places_taken`. I haven't thought about signing up with a guest when only one place is free. Your call. If one place frees with a pair first in line and a single behind them, the single gets it and the pair stays first, because an empty seat is worse than a skipped turn.

**Q41.** Can a member add, change or remove their guest after signing up (including adding a guest while going on a full trip), can they drop only the guest, and when the member drops out or is removed does the guest go too, with their place passing to the waiting list?

**A.** Adding a guest later is a second `POST /trips/{id}/signup` with `guest_name`. On a full trip that is refused with a plain message and the booking stays as it was, because a guest never waits alone. When the member drops out or is removed, the guest goes too, and their places pass on by the normal rules. I haven't thought about changing the guest or dropping only the guest. Your call.

**Q42.** How should guests appear in the organiser's view (e.g. a guest_name on the member's entry, or a separate entry tied to the member), and may members with a place see guest names in the list (e.g. 'Mary O. +1'), or should only organisers see them?

**A.** In the organiser's `going` and `waiting` lists, put `guest_name` on the member's entry. Whether members with a place see guests in their list I haven't thought about. Your call.

**Q43.** Should the first organiser (from ORGANISER_EMAIL) and the last remaining organiser be protected from removal or demotion, may organisers create other organisers, and may organisers remove or demote themselves if another organiser remains?

**A.** I haven't thought about that. Your call.

**Q44.** What exactly should an IMPORT_FILE start restore (members including switched-off ones, trips, sign-ups, waiting order, sent-reminder markers, config; keeping the same member and trip ids), should sessions and login tokens be excluded so everyone logs in again, and should the import apply only when DATA_DIR is empty or may it overwrite existing data?

**A.** Everything comes back the same: trips, members, places and waiting order, plus the organiser log and the failed mail. A server started with `IMPORT_FILE` and an empty `DATA_DIR` loads it. I haven't thought about sessions, or about overwriting existing data. Your call.

**Q45.** Should GET /export include everything about members (emails, phone numbers), may any organiser call it, should login links, sessions and raw tokens be kept out of it (storing only hashes), and should the export carry a format version number so a future server can read it?

**A.** Yes, it's everything, because the club must be able to leave with its data whole. Any organiser can call `GET /export`. How tokens are stored is up to you, and I haven't thought about a version number. Your call.

**Q46.** If the mail sender fails (e.g. the real mail service is down), should messages stay queued and be retried, with a reminder counted as sent only once delivered, rather than being dropped with a log line? Should outbox files be named to sort in send order, and should old outbox files, expired sessions and login tokens be cleaned up or kept forever?

**A.** If a mail fails to send, the action still succeeds and the failed mail is kept. Organisers can list failures with `GET /mail/failures`, because a sign-up must not be lost because the mail service is down. I haven't thought about retrying, outbox file names or cleaning things up. Your call.

**Q47.** Reminder edge cases: if the server starts late or the clock jumps and a trip is already inside the reminder window, should the reminder still be sent once? Should trips created or moved inside the window get one immediately? When an organiser changes a trip's start time, should going and waiting members be emailed and the reminder re-sent if the new time falls after one already sent? Should edits to reminder_days and reminder_hour in config.json apply without a restart, and what happens to reminders already sent?

**A.** Yes, if the server starts late or the clock jumps, the reminder is still sent, exactly once. The config is read at start, so changes to `reminder_days` and `reminder_hour` take effect after a restart. I haven't thought about trips created or moved inside the window, start-time changes, or reminders already sent. Your call.

**Q48.** When a member is removed: should their sessions and login links stop working immediately, should a login request for their email get the same reply but no email, and can the same email later be re-added or reactivated with their earlier history restored?

**A.** They're switched off, so they can't log in. A login request for their address gets the same reply as any other and sends no mail. I haven't thought about re-adding or reactivating them. Your call.

**Q49.** For cancelled and past trips: should members still see the lists and their `me` status as it was before cancellation, should signup, dropout and accept be refused with a plain message, should organisers see the full going/waiting/offered list, and what parameter should ask for past trips (e.g. GET /trips?include_past=true)?

**A.** Nobody can sign up once a trip has started, and dropping out after the start is refused with a plain message saying the trip has started. Either way the refusal carries a `message` a member could read. Organisers always see the full lists. I haven't thought about cancelled trips' views and actions, accept after the start, or the name of the past-trips parameter. Your call.

**Q50.** Do organisers need to add or remove a member on a trip directly (not only member signup/dropout), keep an audit log of organiser actions (member removal, promotion, trip changes) that can be exported, or store extra trip fields later (location, meeting point, description, cost) returned unchanged?

**A.** Yes, an organiser can sign a member up or drop them out on their behalf by sending `member_id` (and `guest_name` if wanted), and the member is emailed, because some members phone. Anything an organiser does for someone else, or to a trip, is recorded with who and when. Organisers read it at `GET /log`, and it goes out in the export. I haven't thought about extra trip fields. Your call.

**Q51.** Operational limits and robustness: should a new login request invalidate earlier links (they are reusable for 7 days, 3 per hour per email), is it OK to cap request bodies at about 10 KB with field length limits (name 100, title 200, phone 30, guest_name 100) and reject malformed bodies with a 400, is a brief restart outage acceptable (atomic writes so a kill mid-write loses nothing), should GET /health report more than ready, and should the API stay additive-only (or versioned, e.g. /v1) so other people's screens keep working?

**A.** Every refusal, including a malformed body, needs a `message` in a full plain sentence a member could read. A sign-up that got a confirmed reply must survive the server being killed. I haven't thought about invalidating earlier links, size limits, health details or versioning. Your call.
