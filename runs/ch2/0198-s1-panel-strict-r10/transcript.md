# Questions put to the client, and the client's answers

**Q1.** When a place opens up (someone drops out), should the first person on the waiting list be promoted automatically and emailed, or should the place be offered and need their confirmation (perhaps within a time limit), or be decided by an organiser? Might this rule change later?

**A.** Give it straight to the first person waiting and email them, so the organiser has nothing to do and it's fair. Whether that rule changes later, I haven't thought about that. Your call.

**Q2.** If an organiser increases a trip's places, should waiting people be promoted automatically, in order, and told by email?

**A.** Yes. They move up by the normal rules, in order, and each one gets an email.

**Q3.** If an organiser lowers a trip's places below the number already going, should the change be refused, or should the last people to sign up be moved to the waiting list (with an email)?

**A.** Neither. Nobody is removed. The trip is just over-full, takes no more sign-ups, and the organiser sorts it out, because the tool doesn't throw anyone off a trip by itself.

**Q4.** Are signup, dropout and waiting-list changes applied atomically so two people cannot both take the last place (e.g. by serialising with a lock)? Is that acceptable?

**A.** Two people asking for the last place at once must end with exactly one of them getting it, and a sign-up that was confirmed must survive the server being killed. A double-booked seat strands someone. How you do it is up to you.

**Q5.** When an organiser cancels a trip, should everyone going or waiting be emailed, should the trip stay in the trip list marked as cancelled (e.g. a `cancelled` field) or disappear, and should later signups be refused?

**A.** Everyone going or waiting gets an email, and the trip stays in the list marked `cancelled: true`. A trip that vanishes makes people phone. As for later sign-ups, I haven't thought about that. Your call.

**Q6.** When an organiser deletes a member, should their places and waiting spots be removed (promoting waiting people and notifying them), should the member be emailed, and should their sessions and login links stop working immediately?

**A.** Don't delete them, switch them off. They can't log in any more. Their places on future trips are freed and passed on to whoever is waiting, by the usual rules. The removed member gets no email.

**Q7.** When a member is deleted, should their personal data (name, email, phone) be erased entirely, including from past trip lists and the outbox, or kept for historical records?

**A.** Keep it. A removed member is switched off, not deleted, and past trips still show them, because the club wants its trip history.

**Q8.** For POST /login/request with an email that is not a member, should we reply 200 identically with no email sent (so membership cannot be discovered), or say the address is unknown?

**A.** Same reply either way, same status and same body, and no email goes to a stranger. Otherwise anyone can find out who's in the club.

**Q9.** How long should a login link stay valid, and should it be usable only once (suggested: 15 minutes, single use)? Should the duration be configurable?

**A.** Seven days, and it can be used more than once. Members open mail days late and click twice, and nothing here is worth stealing. Whether the length should be a setting, I haven't thought about that. Your call.

**Q10.** How long should a session last before the member must log in again (suggested: 30 days)?

**A.** Ninety days.

**Q11.** Should login requests be rate-limited (e.g. a few per email per hour), and failed token attempts too, to avoid flooding member inboxes? What limits are acceptable?

**A.** At most 3 login links per email address per hour, and requests for addresses that aren't members count too. That stops someone filling a member's inbox. Failed token attempts, I haven't thought about that. Your call.

**Q12.** Can organisers create other organisers (POST /members with organiser: true) or demote them? Can an organiser delete another organiser or themselves, and should the last organiser be protected from deletion?

**A.** I haven't thought about that. Your call.

**Q13.** Should members see names or phone numbers of other members anywhere, or only organisers (members seeing just the counts places/places_taken and their own status)? Are phone numbers visible to organisers only in the organiser trip view?

**A.** Phone numbers and full names are for organisers only. A member who has a place sees the others going as first name and initial, like "Mary O.". A member without a place only sees how many are going. Phone numbers mustn't get around.

**Q14.** Should a member see their own status on a trip (going or waiting, with waiting position), and should positions renumber as people ahead leave?

**A.** Yes. A member sees their own state: going, waiting with their own position, offered, or none. That's `me` with a `status`, and a `position` when they're waiting. Positions count from 1 with no gaps, so they close up as people ahead leave.

**Q15.** How long before a trip should the reminder email go out (e.g. 24 hours), should there be more than one reminder, should it go to going members only or also the waiting list, and should timing be configurable by organisers later?

**A.** One reminder, 2 days before at 09:00 club time, and only to people with a place. It tells them how to drop out. Two days gives time to fill a freed place. The days and hour are `reminder_days` and `reminder_hour` in `config.json`, so the committee can change them.

**Q16.** If the server is down or restarted around a reminder time, should missed reminders still be sent exactly once, with nothing sent twice after a restart?

**A.** Yes. Each reminder goes out exactly once, whatever happens with restarts or the clock.

**Q17.** If an organiser changes a trip's starts_at (or title), should going and waiting members be emailed, should the reminder move to the new time, and if the new reminder time has already passed should it still be sent?

**A.** I haven't thought about that. Your call.

**Q18.** Should GET /trips include past and cancelled trips, or only upcoming active ones?

**A.** Soonest first, and past trips are left out unless someone asks for them. Cancelled trips stay in, marked `cancelled: true`, so people don't phone wondering where it went.

**Q19.** Can members sign up or drop out after a trip has started or been cancelled, or should those actions be refused?

**A.** Once a trip has started, both are refused with a plain message saying the trip has started, and the record still shows them as going. Nobody joins part-way. After a cancellation, I haven't thought about that. Your call.

**Q20.** Should signing up twice for the same trip, or dropping out when not signed up, be an error (4xx) or a harmless repeat returning the current status?

**A.** A harmless repeat. It returns 200 with the same state as before, including waiting and position. They click twice, and an error makes them phone.

**Q21.** Should dropping out close to the trip start (e.g. within 24 hours) be blocked or treated differently, or is it always allowed until the start time?

**A.** It's always allowed until the trip starts. It's only refused once the trip has started.

**Q22.** Can organisers sign members up or remove them from a trip on their behalf, or can only members manage their own place?

**A.** Organisers can do both on a member's behalf by passing `member_id`, and the member gets an email. Some members phone. A member can't do it for someone else.

**Q23.** If a member drops out and later signs up again, should they go to the back of the waiting list (assumed yes)? Should waiting order be strictly first come first served, or might the club want other rules later (priority, per-member limits)?

**A.** Yes, they go to the back. Waiting is first come, first served. Other rules later, I haven't thought about that. Your call.

**Q24.** Which events should trigger an email (signup confirmation, waitlisted, promotion, dropout confirmation, cancellation, time change, places reduced, member removed)? Should members get confirmation emails for their own actions, and should the wording be easy for the club to edit?

**A.** The wording should be easy to edit: one file per kind of mail under `templates/`, changed without touching code, because the secretary will want to reword them. As for which events send mail, ask me about specifics.

**Q25.** Should emails contain only the trip title and time, with no other members' details?

**A.** I haven't thought about that. Your call.

**Q26.** What timezone and language should be used for trip times in emails (UTC or the club's local time), and might this vary per member later?

**A.** The club's own time zone, set once as `timezone` in `config.json`, for everything sent and shown. Everyone is in one place, and "9:00" must mean 9:00.

**Q27.** Should members' email addresses be unique and compared case-insensitively?

**A.** Yes. Every member has their own address. Compare them ignoring case and spaces, and refuse a second member with the same address.

**Q28.** Should a member be able to view or edit their own details, or request their deletion, or is that organiser-only for now?

**A.** I haven't thought about that. Your call.

**Q29.** Are there limits on trip creation: how far in the past starts_at may be, and minimum/maximum places (e.g. is zero allowed)?

**A.** I haven't thought about that. Your call.

**Q30.** Is there any limit on how many trips a member can be signed up to at once, or any rule about overlapping trips?

**A.** I haven't thought about that. Your call.

**Q31.** Roughly how many trips and signups should this hold over the years, and should old trips be kept forever or may they be hidden or archived?

**A.** I haven't thought about that. Your call.

**Q32.** Should outbox files be kept forever, or may a real mailer written by someone else pick them up and delete them? Should email delivery sit behind a swappable interface (SMTP, SMS later) with the outbox file as one implementation?

**A.** Yes, how mail is sent should be swappable by a setting, because the club will move to a mail service later. `MAIL_SENDER` names a Python module with `send(message)`, and the default writes to the outbox. How long outbox files are kept, I haven't thought about that. Your call.

**Q33.** Is single-process file-based storage (JSON or SQLite under DATA_DIR) enough for about 200 members, or might it move to a real database later so storage should be behind an interface? Is a backup or particular data format needed?

**A.** Storage is up to you. What I need is that an organiser can take everything out as one JSON file with `GET /export`, and a new server started with `IMPORT_FILE` comes back the same. The club must be able to leave.

**Q34.** Will members later have more profile fields or roles beyond member/organiser (e.g. trip leaders), or is the two-role model stable?

**A.** I haven't thought about that. Your call.

**Q35.** Might trips later carry more details (location, difficulty, cost, signup deadline, minimum numbers), so the stored format must be extendable without breaking existing data?

**A.** I haven't thought about that. Your call.

**Q36.** Should the API be versioned or have fixed URLs the front-end developer can rely on, and will the contract grow (e.g. listing or editing members)?

**A.** That's up to you.

**Q37.** Which events should send an email to the member concerned? Proposed: sign-up confirmed, put on waiting list (with position), promoted from waiting list, drop-out confirmed, trip cancelled, trip time/title changed, places reduced (over-full notice to organisers), and sign-up/drop-out done by an organiser on a member's behalf. Should any be left out (e.g. no confirmation for a member's own actions)? Should emails contain only the trip title, time and the recipient's own status, never other members' names or phone numbers?

**A.** Moving up from the waiting list, a cancelled trip, and anything an organiser does on a member's behalf all send mail. Confirmations for a member's own sign-up, waiting or drop-out, time or title changes, and an over-full notice: I haven't thought about those. Your call. What goes in the body I haven't thought about either. Your call.

**Q38.** After a trip is cancelled, should sign-ups be refused with a clear message, drop-outs be allowed as a harmless repeat with no promotions, and should an organiser be able to un-cancel the trip?

**A.** I haven't thought about that. Your call.

**Q39.** When an organiser changes a trip's starts_at or title, should going and waiting members be emailed? Should the reminder move to the new time (sent right away if the new reminder time has already passed but the trip hasn't started), and if a reminder was already sent, should a second one go out for the new time?

**A.** I haven't thought about that. Your call.

**Q40.** Reminder timing: if the server was down through a reminder time, should the missed reminder be sent on restart as long as the trip hasn't started (skipped if it has)? For a trip created less than 2 days before it starts, should the reminder go immediately or be skipped? Should reminders and the login-link limit use the clock in now.txt, and should the 09:00 'club time' follow the config timezone (e.g. Europe/London) across daylight-saving changes?

**A.** A missed reminder still goes out, exactly once, whatever happens with restarts or the clock. Whether to skip it once the trip has started, I haven't thought about. Your call. Anyone who gets a place after the reminder time has passed, which covers a trip made inside two days, is sent the reminder at once, one time. The clock is up to you. And 09:00 means 09:00 in the club's `timezone` all year round, daylight saving or not, because everyone is in one place.

**Q41.** Organiser roles: may organisers create other organisers? Should the last remaining active organiser be protected from being removed or demoted (and organisers from removing themselves), and should the ORGANISER_EMAIL person be protected from removal by others? What name and phone should the first organiser created from ORGANISER_EMAIL have?

**A.** I haven't thought about that. Your call.

**Q42.** When an organiser removes a member, should their places on future trips be freed (with the next waiting person promoted and emailed) and their waiting-list spots dropped with positions closing up? Should their login links and sessions stop working immediately, should they be refused all access, should no email be sent to their address (login requests still returning the same 200 reply), and should organisers still see their details on past trip lists?

**A.** Their places on future trips are freed and passed on to whoever's waiting by the usual rules, with mail to the person moving up. Their waiting spots I haven't thought about. Your call. They're switched off, so they can't log in. A login request for them gets the same reply as anyone else and sends nothing, and they get no email. Organisers still see them on past trips, because the club wants its history.

**Q43.** May a removed member be re-added later with the same email address (POST /members reactivating the old record), or should a switched-off address stay reserved and blocked?

**A.** I haven't thought about that. Your call.

**Q44.** What may members see on a trip? Proposed: a member with a place sees the others going as 'Mary O.' in a list field in GET /trips/{id} (e.g. `going_names`), plus `me` for their own status. A member without a place sees only the count (`places_taken`), and waiting members see nothing beyond the count. Members never see other members' emails or ids anywhere. Is that right?

**A.** Nearly. The list is called `going`, entries like `{"name": "Mary O."}`, and only a member with a place gets it. A waiting member does see their own `position` in `me`, but nothing about how long the waiting list is or who's on it. Phone numbers and full names are for organisers only.

**Q45.** Member details and administration: should members be able to see their own name, email and phone and edit their own name and phone (GET /me and PATCH /me), but not their email or organiser flag? Or is /me read-only with only organisers editing details? Should organisers also get GET /members (list) and PATCH /members/{id} (edit or reactivate) in addition to the contract?

**A.** I haven't thought about that. Your call.

**Q46.** Trip limits and listing: may places be 0 (full from the start / closed to sign-ups), must it be a whole number from 0 up, is there a sensible maximum (e.g. 1000), and should creating a trip with a start time in the past be refused? Should GET /trips be the same list for organisers and members, with past trips requested via `?include_past=true`?

**A.** Limits on places and past start times, I haven't thought about. Your call. Trips are listed soonest first, and past ones are left out unless someone asks. How they ask is up to you.

**Q47.** Waiting-list rules: is the 'offered' status from answer 14 ever used, or is `me.status` just going, waiting or none given that places go straight to the first person waiting? If places is reduced below the number already going, should nobody be promoted until going falls below places?

**A.** Yes, 'offered' is used. In the last 24 hours a freed place isn't handed out. Everyone waiting is emailed and the first to accept with `POST /trips/{id}/accept` gets it, because someone moved up an hour before may never see it. And on an over-full trip, nobody moves up until the number going is below the places.

**Q48.** Login security: should login and session tokens be stored hashed and excluded from the export? Should unknown, wrong, expired and removed-member tokens all return the same 4xx? Should failed attempts be rate-limited per client address (e.g. about 10 per hour or per 15 minutes)? Should the 3-links-per-hour limit apply to the normalised email (case and spaces ignored), and when exceeded return the same 200 reply as normal (silent, no email) or a 429? Is it acceptable that older login links stay valid until their 7 days end when a new one is requested?

**A.** How tokens are stored is up to you. Same error for every bad token, and limits on failed attempts, I haven't thought about. Your call. The 3-an-hour limit counts the address ignoring case and spaces. Going over it gets the same reply as normal, with no email sent. And yes, a link works for its seven days.

**Q49.** Export/import: should GET /export contain members, trips, sign-ups, waiting order and reminders already sent, but not sessions, login tokens or unsent mail (so everyone logs in again), or should IMPORT_FILE restore sessions too? Should only organisers be able to call it, and should IMPORT_FILE be accepted only when DATA_DIR has no existing data (otherwise refuse to start with an error)?

**A.** Everything comes out, and that includes the organiser log and the failed mail. Sessions and login tokens I haven't thought about. Your call. Only organisers can call `GET /export`. A server started with `IMPORT_FILE` and an empty `DATA_DIR` loads it. With data already there, I haven't thought about it. Your call.

**Q50.** Mail delivery: how long should outbox files be kept (proposed: forever, with no deletion by the server, since a separate mailer may collect them)? If a mail send fails (e.g. a swapped-in mail service is down), should the server queue it and retry (e.g. every minute) without blocking sign-ups?

**A.** How long outbox files are kept, I haven't thought about. Your call. If a send fails, the sign-up still succeeds. The failed mail is kept and organisers can list it at `GET /mail/failures`, because a sign-up mustn't be lost because mail is down. Retrying, your call.

**Q51.** Operations and hardening: if config.json is missing should defaults apply (reminder 2 days, 9:00, UTC), and should an invalid value (e.g. unknown timezone) stop startup with a clear error? Should the server log failures with timestamps to stdout/stderr, and keep an append-only audit log under DATA_DIR of organiser actions on members' behalf, removals and exports? Should request bodies and fields be capped (e.g. 10 KB body, name 100, phone 30, title 200 characters) with malformed input rejected with 4xx? Should the server listen only on 127.0.0.1 with no CORS headers, leaving HTTPS and cross-origin to a reverse proxy?

**A.** With no config the defaults apply, but the time zone default is `Europe/London`, not UTC. A broken config or an unknown `timezone` stops startup with one plain line and a non-zero exit, never a silent fallback. Server logging is up to you. Anything an organiser does for a member is recorded with who, what and when, readable at `GET /log`, so someone can check when a member says they never dropped out. Removals and exports, your call. Field caps I haven't thought about, but every refusal carries a `message` in a plain sentence a member could read. Where it listens and CORS are up to you.
