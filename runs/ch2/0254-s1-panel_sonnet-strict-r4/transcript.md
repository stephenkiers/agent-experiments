# Questions put to the client, and the client's answers

**Q1.** When a place frees up on a full trip (a member drops out, is removed, or an organiser raises the places), should the first person on the waiting list be promoted automatically, in order, and emailed? Or should an organiser decide, or the person confirm? Should this policy be easy to swap later?

**A.** Yes, the first person waiting gets the place automatically and is emailed. That's fair and it's no work for the organiser, and it works the same when an organiser raises the places. The exception is the last 24 hours before a trip, when everyone waiting is emailed and the first to accept gets it. I haven't thought about making the policy swappable.

**Q2.** If an organiser lowers a trip's places below the number already going, should existing members keep their places (and no one is promoted until there is room), should the latest sign-ups be moved to the top of the waiting list (with an email), or should the change be refused?

**A.** Nobody is removed. The trip is over-full, takes no more sign-ups, and nobody moves up until it's back below the new number. The organiser sorts it out, because the tool doesn't throw anyone off a trip by itself.

**Q3.** Should members be able to sign up for trips that have already started or been cancelled, and should organisers be able to create trips with a start time in the past? Or should both be refused?

**A.** Nobody can sign up for a trip that has started. I haven't thought about cancelled trips or organisers creating trips in the past. Your call.

**Q4.** Should a member be able to drop out after the trip has started or been cancelled, or only before it starts? Should dropping out close to the trip date work differently, for example a late-dropout notice to organisers?

**A.** After the start it's too late. It's refused with a plain message saying the trip has started, and they're still shown as going. I haven't thought about dropping out of a cancelled trip or a late-dropout notice to organisers. Your call.

**Q5.** If a member who is already going or waiting signs up again, or drops out when not signed up, should that be an error or quietly return the current status? Should a member who drops out and signs up again go to the back of the waiting list?

**A.** Quietly succeed. Return 200 with the current state, including waiting and position, because they click twice and an error makes them phone. A waiting member who drops out and signs up again goes to the back.

**Q6.** How long should a login link stay valid, and should it be single-use? How long should a session last before the member must log in again? Should these durations be configurable?

**A.** Seven days, and it can be used more than once, because members open mail days late and click twice. Staying logged in lasts 90 days. I haven't thought about making those configurable.

**Q7.** Should POST /login/request for an email that isn't a member return the same 200 response with no email sent, so membership isn't revealed?

**A.** Yes, the same status and body whether or not they're a member. Otherwise anyone can find out who's in the club.

**Q8.** Should repeated login requests be limited per email address or per client, to prevent mail flooding and token guessing? If so, what limit, with a generic 200 reply when limited?

**A.** At most 3 links per email address per hour, and addresses that aren't members count too. After that no mail goes out, and the reply looks exactly the same.

**Q9.** How long before a trip should the reminder be sent (e.g. 24 hours), and should it go only to people who are going, not those waiting? How many reminders per trip, and might the timing or number differ per trip or change later?

**A.** One reminder, 2 days before at 09:00 club time, only to people with a place, and it says how to drop out. Two days leaves time to fill a freed place before the 24-hour rule starts. The days and hour go in `config.json` as `reminder_days` and `reminder_hour`. I haven't thought about different timing per trip.

**Q10.** If someone signs up or is promoted less than the reminder lead time before the trip starts, should they still get a reminder right away, or none?

**A.** They get the reminder at once, one time.

**Q11.** If the server was down when a reminder was due, or the clock jumps past several reminder times, should the missed reminders be sent late, or skipped for trips that have already started?

**A.** Each reminder is sent exactly once, whatever the restarts or clock jumps. I haven't thought about trips that have already started. Your call.

**Q12.** When the server restarts (crash or redeploy), must it keep all trips, signups, waiting lists, sessions and pending reminders exactly as they were, and never resend reminders already sent?

**A.** Yes. A sign-up that was confirmed must survive the server being killed, because a lost sign-up strands someone. Reminders already sent are never sent again.

**Q13.** When an organiser cancels a trip, who should be emailed (going, waiting, or both)? Should the cancelled trip stay visible in GET /trips marked as cancelled, or disappear?

**A.** Everyone going or waiting is emailed. The trip stays in the list with `"cancelled": true`, because a trip that vanishes makes people phone.

**Q14.** Should an organiser be able to change a trip's start time after people have signed up? If so, should everyone going and waiting be emailed, and should the reminder be rescheduled to the new time?

**A.** I haven't thought about that. Your call.

**Q15.** When an organiser removes a member, should their places on upcoming trips be released (with waiting people promoted and emailed), and should their sessions and login links stop working immediately? Should their personal data (name, phone, email) be erased or their history kept for records? Should the removed member be emailed?

**A.** They're switched off, not deleted. They can't log in, their places on future trips are freed and passed on as usual, and past trips still show them, because the club wants its history. The removed member gets no mail.

**Q16.** Should duplicate member emails be refused with a 4xx error, and should email matching ignore upper/lower case? Should a deleted member's email be reusable to create a new member?

**A.** Yes. Every member has their own address, and a second member with the same address is refused. Addresses are compared ignoring case and spaces. Members aren't deleted, they're switched off, and I haven't thought about reusing a switched-off member's address.

**Q17.** Can an organiser create other organisers (POST /members with organiser true)? Can organisers be removed or demote themselves, and should the last remaining organiser be protected from removal?

**A.** I haven't thought about that. Your call.

**Q18.** Should members see other members' names or phone numbers anywhere, or only organisers? Should members see only trip summaries, with the going and waiting lists visible to organisers only?

**A.** A member with a place sees the others going as first name and initial, like `going` with `{"name": "Mary O."}`. Phone numbers and full names are for organisers only, because phone numbers must not get around. A member without a place sees only how many are going.

**Q19.** Can a member see their own status on a trip (going, waiting and position, or not signed up)? Should GET /trips and GET /trips/{id} include a field for it?

**A.** Yes. `GET /trips/{id}` for a member has `me` with a `status` of going, waiting, offered or none, plus `position` when waiting. They aren't shown how long the waiting list is or who's on it.

**Q20.** Should past trips and cancelled trips appear in GET /trips, or only upcoming ones?

**A.** Past trips are left out unless asked for, and the list is soonest first. Cancelled trips stay in the list, marked cancelled.

**Q21.** Should an organiser also be able to sign up for trips like a member, and do they count toward the places?

**A.** I haven't thought about that. Your call.

**Q22.** Should an organiser be able to add or remove a member from a trip on that member's behalf?

**A.** Yes, because some members phone. The organiser's call carries `member_id`, and `guest_name` if wanted, and the member is emailed.

**Q23.** Which emails should be sent: sign-up confirmation, drop-out confirmation, waiting-to-going promotion, trip cancellation, trip changes, a welcome email with a login link for new members, or notifications to organisers when someone signs up, drops out or joins the waiting list? Or do you want a different set?

**A.** Whatever is sent, it's plain text and replies go to a person, the trip's contacts, never a no-reply address, because they reply to emails. Ask me about specifics.

**Q24.** Is it acceptable to run as a single process with one lock around all changes, so that two people grabbing the last place at the same moment are handled one after the other?

**A.** That's up to you.

**Q25.** Roughly how big can the data get (about 200 members, a few dozen trips a year)? Are plain JSON files under DATA_DIR fine, or might it move to a database such as SQLite later? Should old trips and sent emails be kept forever or cleaned up?

**A.** About 200 members, yes. Storage is up to you. I haven't thought about cleaning up old trips or mail.

**Q26.** Should login tokens and session values be stored only as hashes on disk, with the data directory readable only by the server's user?

**A.** That's up to you.

**Q27.** Should email addresses, phone numbers and tokens be kept out of the server log? How much logging or visibility do you want for failures, such as a log file under DATA_DIR or a record of emails that could not be written?

**A.** If a mail fails to send, the action still succeeds and the failed mail is kept. Organisers can list failures at `GET /mail/failures`. A sign-up must not be lost because the mail is down. I haven't thought about what goes in the server log.

**Q28.** Will real email sending (SMTP or a provider) replace the outbox files later? Should the outbox be kept as one swappable delivery channel, and might SMS or push notifications be added?

**A.** Yes, the club will move to a mail service later, so sending must be swappable by a setting. Use `MAIL_SENDER`, naming a Python module with `send(message)`. The default writes to the outbox. I haven't thought about SMS or push.

**Q29.** Should the email text (subjects and bodies) be easy for non-developers to edit, for example in template files? Is there any need for different languages?

**A.** Yes, the secretary will want to reword them. Put one text file per kind of mail in a `templates/` folder beside `server.py`, read at start. I haven't thought about languages.

**Q30.** Which of the club's rules are likely to change (e.g. signup deadline, max trips per member, who can see phone numbers, one waiting list per trip)?

**A.** The numbers. They'll be argued about at the next committee meeting, so they live in `DATA_DIR/config.json`, not in code. Ask me about specifics.

**Q31.** Are organisers only a flag on a member, or might finer roles come later (e.g. a trip leader per trip)?

**A.** Any organiser can do anything on any trip. Each trip has `contacts`, a list chosen from the organisers that starts as whoever made it, and replies go to them. I haven't thought about finer roles.

**Q32.** Will the front-end team soon need extra fields or endpoints (e.g. trip description, location, price, a member's own signups list, a member list), so that trip and member data should be allowed to grow extra fields easily?

**A.** I haven't thought about that. Your call.

**Q33.** In the last 24 hours before a trip, when everyone waiting is emailed and the first to accept gets the place: how does someone accept (which endpoint, e.g. signup again), must they be logged in or does the offer email carry a link that works without login, and how long does an offer stay open? Also, what happens if the trip is full again or the person accepting is too late, if nobody accepts (does the place stay open to anyone, including new sign-ups, until the trip starts), if a place frees up with nobody waiting, and when the 24-hour window starts with free places and people already waiting (do offers go out at once to all)?

**A.** They accept with `POST /trips/{id}/accept` and an empty body `{}`, and get back 200 `{"status": "going"}`. If someone accepts after the place has gone, they're told plainly that it has gone. A repeat accept by the person who got it still succeeds, and everyone else who was offered it is emailed that it's taken. If nobody accepts, the offer stays open until the trip starts, and if the place is still empty `empty_place_alert_hours` before the start (6 unless changed), the trip's contacts are emailed. I haven't thought about whether the offer email logs them in, new sign-ups taking that place, a place freeing with nobody waiting, or what happens when the window opens with places free. Your call.

**Q34.** When an organiser adds someone to a trip with `guest_name` (a non-member guest with no email), does the guest take a place, appear in going/waiting lists (to organisers by name with no phone, and to members by the name given), and get no email? Which endpoints should organiser add and remove use (e.g. the same signup/dropout endpoints with member_id in the body)?

**A.** Yes, the guest is named and takes a place, so that booking counts 2 in `places_taken`. In an organiser's `going` and `waiting` lists the entry has `guest_name`. Organisers use the same sign-up and drop-out calls, with `member_id` in the body and `guest_name` if wanted. I haven't thought about whether the guest gets mail or how members see them. Your call.

**Q35.** Organisers: can they sign up for trips and drop out like members and take a place (my default: yes, as normal members)? Can organisers create other organisers via POST /members with organiser true, and may an organiser remove or demote themselves, with the last active organiser protected from removal (my default: yes to creating, refuse removing the last)?

**A.** I haven't thought about organisers signing up for themselves, creating other organisers, or protecting the last one. Your call.

**Q36.** Which emails should be sent exactly? My proposal: sign-up confirmation, waiting-list notice, promotion, offer in the last 24 hours, drop-out confirmation, removal from a trip by an organiser, trip cancelled, start time or title changed, and reminder; no welcome email for new members and no organiser notifications (e.g. when someone signs up, drops out or joins the waiting list). Is that right?

**A.** These I'm sure of: the person moved up from the waiting list is emailed, everyone waiting gets the offer in the last 24 hours, everyone going or waiting is told of a cancellation, people with a place get the reminder, and a member is emailed when an organiser signs them up or drops them out. I haven't thought about the rest of your list. Your call.

**Q37.** If an organiser changes a trip's start time (or places or title), should going and waiting people be emailed and the reminder rescheduled, with one reminder per trip only (re-sent if the new time is later and one was already sent)? If the server was down or the clock jumped and a reminder time has passed, should a reminder for a trip that has already started be skipped and otherwise sent late?

**A.** I haven't thought about changing a trip's start time. Your call. Each reminder goes out exactly once, whatever the restarts or clock jumps. I haven't thought about trips that have already started either, so that's your call.

**Q38.** For a cancelled trip, should sign-up and drop-out be refused with a clear message (or should drop-out quietly succeed) and no reminder be sent? Should organisers be blocked from creating trips with a start time in the past (my default: refuse with a 4xx)?

**A.** I haven't thought about signing up for or dropping out of a cancelled trip, or about trips created in the past. Your call.

**Q39.** When a member is switched off, should every call with their existing session and their pending login links be refused at once? May their email address be reused or re-activated, or stay reserved as a duplicate? Should their name and phone still show to organisers on past trips (with erasure requests handled by hand, no erase feature for now), and should they be left out of what other members see?

**A.** They're switched off and can't log in. Past trips still show them, because the club wants its history. I haven't thought about reusing their address, erasure, or hiding them from other members. Your call.

**Q40.** Who can see what? Should organiser-only calls (member create/remove, trip create/edit/cancel, GET /mail/failures, signing up on someone's behalf) return 403 for ordinary members? Should the going/waiting lists with phone numbers be hidden from members entirely (members who are only waiting see just a count, going names shown as e.g. 'Mary O.')? Should organisers see the full waiting list in order, and should people behind a promoted person be emailed their new position?

**A.** Members are refused anything that's for organisers, with a plain `message` they could read. A member with a place sees the others going as first name and initial, like "Mary O.". A member without a place sees only how many are going. Phone numbers are for organisers only. Organisers see all of it, including the waiting list. I haven't thought about emailing people their new position. Your call.

**Q41.** Trip contacts: may organisers set `contacts` (a list of organiser member ids) on POST /trips and PATCH /trips, and what happens to a contact who is later removed or when none are left? Should replies go to the contacts via a Reply-To field (what about login emails, which have no trip), should each email name the contacts, and may members see contact names and emails (my default: only for trips they are going on or waiting for)?

**A.** A trip's `contacts` start as the organiser who made it and can be changed with `PATCH /trips/{id}`. Replies go to all of them through the `reply_to` list on each mail. If none are left, replies go to the `club_contact` address in the config. I haven't thought about login emails, naming the contacts in the mail, or members seeing them. Your call.

**Q42.** What time zone is 'club time' for the 09:00 reminder and the 24-hour rule (e.g. Europe/London, with daylight saving), and should it be a setting in config.json?

**A.** Everyone's in one place, so every time is in the club's own zone, set once as `timezone` in `config.json` with `Europe/London` if it's absent. "9:00" must mean 9:00 there. Times in mail are written as 24-hour `HH:MM`.

**Q43.** Besides reminder_days and reminder_hour, which numbers should live in config.json (e.g. the 24-hour offer window, login link validity, session length, the 3-per-hour login limit) with the defaults I choose? Should config changes be picked up without a restart, and should a bad value stop startup or fall back to defaults?

**A.** `config.json` holds `club_name`, `timezone`, `reminder_days`, `reminder_hour`, `late_window_hours`, `guest_limit`, `empty_place_alert_hours`, `claim_hours` and `club_contact`. It's read at start. A bad value means the server refuses to start, printing one plain line and exiting non-zero, and it never quietly falls back. I haven't thought about making the login numbers configurable.

**Q44.** Login security: login links are reusable for 7 days, so is it acceptable that anyone who gets the email can log in until it expires, or should a new login request invalidate earlier links? Should failed logins with a wrong or expired token be rate limited per client, with an identical generic 401 for unknown, expired and switched-off cases?

**A.** Yes, that's acceptable. Members open mail days late and click twice, and nothing here is worth stealing. A link gives only that member's access. I haven't thought about cancelling old links or limiting failed logins. Your call.

**Q45.** If a mail fails to send, should the server retry automatically (how often, how many times) or leave it in GET /mail/failures for an organiser to resend by hand? What should each failure record show, should login links and tokens be redacted in the stored bodies, and should organisers get an email when something goes wrong or is the list the only place?

**A.** The action still succeeds, and the failed mail is kept for organisers to list at `GET /mail/failures`. I haven't thought about retries, what each record shows, or emailing organisers about it. Your call.

**Q46.** Data and operations: is it acceptable to store data as atomically written JSON files with one process-wide lock and only one server process per DATA_DIR, keeping the data directory private (0700/0600) with login tokens and sessions stored only as hashes? Should the server log only ids and event types to stderr (no emails, phones or tokens, no log files), keep outbox files, expired sessions and old login records forever, cap request body size and field lengths (e.g. 64 KB), refuse malformed JSON or invalid values with a 4xx, and refuse to start or warn if ORGANISER_EMAIL is missing or invalid (first organiser's name and phone blank until edited)?

**A.** Storage, locking, hashing and size limits are up to you. Anything refused should carry a plain `message` a member could read. I haven't thought about the server log, keeping or cleaning up old records, or a missing `ORGANISER_EMAIL`. Your call.

**Q47.** API shape for the front-end team: should GET /trips accept ?include_past=true (is a trip 'past' once it has started?), should the 'me' status (going/waiting/offered/none) appear on each trip in GET /trips or only GET /trips/{id}, should trips and members store and return extra fields (e.g. description, location, price) unchanged or refuse unknown fields, and how should names be shortened for the 'first name and initial' display (one-word and multi-word names like 'Mary Ann O'Brien'; is the rule likely to change)?

**A.** Past trips are left out unless asked for. The parameter name, when a trip counts as past, `me` on the list, and extra fields are your call. For names, use the first word plus the first letter of the last word, so "Mary Ann O'Brien" is "Mary O.". A one-word name is shown whole. I haven't thought about that rule changing.
