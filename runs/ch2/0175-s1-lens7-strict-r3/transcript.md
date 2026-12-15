# Questions put to the client, and the client's answers

**Q1.** When a place frees up (a going member drops out), should the first person on the waiting list be promoted automatically and emailed, or offered the place and have to confirm (and if so, with what time limit)?

**A.** Automatically. The first person waiting gets the place and is emailed. It's fair, and the organiser doesn't have to do anything.

**Q2.** If an organiser raises a trip's places, should enough waiting members be promoted automatically, in order, to fill all the new places, and be emailed?

**A.** Yes. They move up by the normal rules, in order, and each one is emailed.

**Q3.** If an organiser lowers places below the number already going, should the change be refused, should everyone stay going with new signups just stopped, or should the most recent signups be moved to the waiting list (and told)?

**A.** Nobody is removed. Everyone stays going, the trip is over-full and takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q4.** Should members be able to see who else is going or waiting (names, phones, emails), or only organisers, with members seeing just counts and their own status?

**A.** A member who has a place sees the others going as first name and initial, like "Mary O.", in a `going` list of `{"name": ...}`. A member without a place only sees how many are going. Phone numbers and full names are for organisers only, because the committee doesn't want phone numbers getting around.

**Q5.** How long should a login link stay valid, can it be used only once, and should requesting a new link invalidate earlier ones? What should an expired, reused or unknown link return?

**A.** Seven days, and it can be used more than once. Members open the email days late and click twice, and nothing here is worth stealing. I haven't thought about whether a new link cancels the old ones. Your call. An expired link should just be refused with a plain sentence a member can read, in `message`.

**Q6.** How long should a session last, and should login links and sessions survive a server restart?

**A.** Staying logged in lasts 90 days. I haven't thought about whether links and sessions survive a restart. Your call.

**Q7.** Should POST /login/request for an email that isn't a member always answer 200 with no email sent (so membership isn't revealed), or give an error so organisers can explain why someone got no email?

**A.** The same reply whether or not the address belongs to a member, same status and same body. Otherwise anyone can find out who's in the club.

**Q8.** Should there be a limit on login-link requests per email or client (e.g. 5 per hour) to prevent mail flooding and token guessing?

**A.** At most 3 login links per email address per hour, and requests for addresses that aren't members count too. After that, no mail goes out, but the reply looks the same. It stops someone filling a member's inbox.

**Q9.** How long before a trip should the reminder go out (e.g. 24 hours), and should it go only to going members or also to people on the waiting list? Should there be more than one reminder or per-member preferences later?

**A.** One reminder, 2 days before at 09:00 club time, only to people with a place, and it says how to drop out. Two days leaves time to fill a freed place before the last 24 hours. Put the numbers in config as `reminder_days` and `reminder_hour`. I haven't thought about per-member preferences. Your call.

**Q10.** If someone signs up or is promoted after the reminder time has passed, or a trip is created or moved so its reminder time is already past, should a reminder be sent immediately, skipped, or sent only once per trip?

**A.** If someone gets a place after the reminder time has passed, they get the reminder at once, one time. I haven't thought about trips created or moved so the reminder time is already past. Your call.

**Q11.** If the server restarts or crashes mid-write, must all trips, signups, waiting lists and pending reminders survive intact, with missed reminders sent on restart and none sent twice? If the clock in now.txt jumps, should every reminder whose time has passed still be sent once, even for trips already started, and never twice if the start time changes after sending?

**A.** Yes. A sign-up that was confirmed has to survive the server being killed, because a lost sign-up strands someone. Through restarts and clock jumps, each reminder goes out exactly once. I haven't thought about trips that have already started or start times changed after sending. Your call.

**Q12.** When an organiser deletes a member, should their trip places be released (promoting waiting people), should they be emailed, and should their data be erased or kept (hard delete vs inactive, with history readable)?

**A.** Switch them off, don't delete them. Their places on future trips are freed and passed on by the normal rules, and past trips still show them. The club wants its history. The removed member gets no email.

**Q13.** When a member is deleted, should their sessions and login links stop working immediately, and can their email be reused for a new member later?

**A.** Yes, once they're removed they can't log in. I haven't thought about reusing their address for a new member. Your call.

**Q14.** Can an organiser delete themselves, or can the last organiser be deleted or demoted? Should the server refuse so the club can't lock itself out? Should the organiser be warned when deleting an organiser?

**A.** I haven't thought about that. Your call.

**Q15.** Can organisers make other members organisers (via POST /members with organiser true) and change or remove that status later, and should there be other roles (e.g. per-trip leader)?

**A.** I haven't thought about how organiser status is given or taken away. Your call. As for per-trip roles, any organiser can do anything on any trip. Each trip has a list of `contacts` chosen from the organisers, set with `PATCH /trips/{id}`, and replies go to them.

**Q16.** When a trip is cancelled, should everyone going or waiting be emailed and reminders stop? Should signup and dropout be refused on a cancelled trip, can an organiser reopen it, and should cancelling an already cancelled or past trip be refused or harmless?

**A.** A cancelled trip stays in the list marked `"cancelled": true`, and everyone going or waiting is emailed. A trip that just vanishes makes people phone. I haven't thought about the rest. Your call.

**Q17.** If an organiser changes a trip's starts_at (or title), should going and waiting members be emailed and the reminder rescheduled to the new time (including if it was already sent)?

**A.** I haven't thought about that. Your call.

**Q18.** Can a member sign up for a trip that has already started or whose starts_at is in the past, and can they drop out after it started? Should both be refused? May organisers still edit or cancel started or past trips?

**A.** Both are refused. Nobody signs up once a trip has started. A drop-out after the start gets a plain message saying the trip has started, and they still show as going. Money and reservations are the organiser's business. I haven't thought about organisers editing started trips. Your call.

**Q19.** If a member signs up for a trip they're already going on or waiting for, or drops out when not signed up, should that be a 4xx error or a harmless success returning their current status?

**A.** A harmless success. Return 200 with their current state, the same as the first time, including waiting position. They click twice, and an error makes them phone.

**Q20.** Should GET /trips list past and cancelled trips (marked as such), or only upcoming active ones, or hide old ones after some time?

**A.** Soonest first, with past trips left out unless asked for. Cancelled trips stay in the list, marked cancelled.

**Q21.** Should trips returned to a member include that member's own status (going, waiting with position, or none), and what field name do you want for it? Should places_taken count only going members?

**A.** Yes. Call it `me`, with `status` as going, waiting, offered or none, plus `position` when waiting. They aren't shown how long the waiting list is or who's on it. `places_taken` counts the places held by people going, and a guest counts as a place.

**Q22.** Should organisers be able to sign members up, drop them out, or add/remove them from the waiting list on their behalf (e.g. someone who phones in)?

**A.** Yes. Some members phone. The organiser's sign-up or drop-out carries `member_id`, and the member is emailed. A member can't do that for someone else.

**Q23.** Which events should trigger emails (signed up, dropped out, moved off waiting list, trip changed, cancelled, removed from club)? Should members get confirmation emails for their own signup or dropout, or only for changes they didn't make themselves? Should organisers be able to change wording or turn some off later?

**A.** The main thing is that mail is plain text from a person, and replies go to the trip's contacts through `reply_to`, never a no-reply address, because they reply to emails. Ask me about specifics. The wording lives in files under `templates/`, one per kind of mail, so the secretary can change it. I haven't thought about turning mails off. Your call.

**Q24.** Should emails avoid including other people's personal details, and never include organiser-facing data such as phone numbers?

**A.** Yes. Phone numbers and full names are for organisers only. They must not get around.

**Q25.** When a member on the waiting list drops out, should those behind move up with no email? If they sign up again later, do they go to the back of the queue?

**A.** I haven't thought about emailing the people who move up the queue. Your call. If they sign up again later, they go to the back.

**Q26.** POST /members with an email that already exists: refuse with 409 or return the existing member? Should emails be compared ignoring case and surrounding spaces?

**A.** Refuse it. Every member has their own address, compared ignoring case and spaces. I haven't thought about which status code. Your call.

**Q27.** What validation should apply when creating or editing trips: are places of 0, negative, non-integer or huge values refused, is an empty title or malformed/non-UTC starts_at a 400, is creating a trip in the past refused, and is there any maximum places or minimum notice?

**A.** I haven't thought about that. Your call.

**Q28.** Which status codes should be used for missing/invalid session (401), a member calling an organiser-only endpoint (403), and unknown trip or member id (404)?

**A.** I haven't thought about that. Your call. Just make sure every refusal carries a plain `message`.

**Q29.** Is it acceptable for the server to handle signups strictly serialised (a single process or simple locking) so that two simultaneous signups for the last place give exactly one the place, given about 200 members?

**A.** How you do it is up to you. What matters is that exactly one person gets the last place and the rest wait in order. A confirmed sign-up must survive the server being killed.

**Q30.** Is it acceptable to store data as plain files (e.g. JSON) under DATA_DIR with restrictive permissions and login tokens and sessions stored only as hashes? Roughly how many trips per year and how much growth or reporting do you expect?

**A.** How you store it is up to you. I haven't thought about numbers of trips or growth. Your call.

**Q31.** Should an audit log of organiser actions (trip changes, cancellations, member removals, on-behalf signups) be kept, with what contents and for how long?

**A.** Yes. Anything an organiser does for someone else, or to a trip, gets recorded with who and when. Organisers read it with `GET /log`. When a member says "I never dropped out", someone has to be able to check. I haven't thought about how long to keep it. Your call.

**Q32.** Do organisers need visibility into problems, such as a way to see sent or failed emails per member, and where should operational errors (failed writes, malformed data, email errors) be recorded? Is the outbox folder enough, and can old outbox files be cleaned up after some time?

**A.** If an email fails to send, the action still succeeds. The failed mail is kept, and organisers can list failures with `GET /mail/failures`. A sign-up mustn't be lost because the mail is down. I haven't thought about cleaning up old outbox files. Your call.

**Q33.** Can organisers list all members, edit a member's details (name, phone, email), see a member's own signups across trips (e.g. GET /members/{id}), restore a removed member, or revoke a member's sessions (e.g. lost phone)?

**A.** I haven't thought about that. Your call.

**Q34.** Should there be a simple way for a helper to back up or export all data (members, trips, signups) as one JSON download or file copy?

**A.** Yes. An organiser can take everything out as one JSON file with `GET /export`, and a new server started with `IMPORT_FILE` loads it. The club must be able to leave.

**Q35.** Should the API be versioned (e.g. a /v1 prefix) or keep the paths exactly as in the contract, and may extra fields (location, description, emergency contact) be added later without breaking existing clients?

**A.** That's up to you.

**Q36.** Do you expect other notification channels (SMS, push) or other login methods later, so sending and authentication should be pluggable?

**A.** Yes, both should be swappable by a setting. Mail sending is chosen with `MAIL_SENDER`, naming a module with `send(message)`, because the club will move to a mail service. Login is chosen with `AUTH=header`, which trusts `X-Member-Email`, because the national association plans one login for all clubs.

**Q37.** Are extra trip rules likely later (signup opening or closing times, per-member limits, guests, cost or payment, member levels) that I should leave room for?

**A.** Guests are already in: a member may bring one named guest per trip, sent as `guest_name`, and the guest takes a place. Partners come along, and more than one would crowd members out. I haven't thought about the rest. Your call.

**Q38.** When a member signs up with a guest but only one place is left, should the whole sign-up go to the waiting list, should the member get the place without the guest, or should it be refused? And when a waiting member with a guest is next in line but only one place has freed up, should they be skipped in favour of the next person who fits, or should the place be held until two are free?

**A.** I haven't thought about a member signing up with a guest when only one place is left. Your call. As for the waiting pair when one place frees: skip them. The next person who needs just one place gets it, and the pair stays first in line until two places are free. An empty seat is worse than a skipped turn.

**Q39.** Can a member add, change or remove their guest after signing up (for example by re-sending guest_name or dropping only the guest)? If a member drops out, does their guest go too, and does a waiting member's guest need a place when promoted?

**A.** I haven't thought about changing or removing a guest after signing up. Your call. If the member drops out, the guest goes too, because a guest never holds a place alone. And yes, a waiting member's guest needs a place when they move up, since the guest takes a place.

**Q40.** When a going member sees the other people going, should guests appear in that list (and how: guest's name, 'Mary O.'s guest', or not at all, and what if a name is a single word)? Should organisers see guests' full names?

**A.** I haven't thought about whether guests show in the members' list. Your call. A one-word name is shown whole. Organisers do see the guest's full name, as `guest_name` on the entry in their `going` and `waiting` lists.

**Q41.** What time zone is 'club time' for the 09:00 reminder (for example Europe/London), and should it follow daylight saving?

**A.** The club's own time zone, set once in `config.json` as `timezone`, an IANA name, with `Europe/London` if it's not set. It follows the clocks, because everyone is in one place and 9:00 has to mean 9:00.

**Q42.** Promotion from the waiting list is automatic, so should the `offered` status in `me` never be used (leaving only going, waiting and none), or is there a case where an organiser offers a place that the member must accept? Is `me` also shown for guest places?

**A.** `offered` is used. In the last 24 hours before a trip a freed place isn't given automatically: everyone waiting is emailed and the first to accept gets it, with `POST /trips/{id}/accept` and `{}`, which answers `{"status": "going"}`. Someone moved up an hour before might never see it, and the seat would go empty. I haven't thought about `me` for guest places. Your call.

**Q43.** When a trip's starts_at or title changes, should going and waiting members be emailed? If the reminder has already gone out and the new start is still in the future, should they get a second reminder? If the new reminder time is already past, should going members get the reminder immediately once? Is a trip starting exactly now counted as 'started' (sign-up refused)?

**A.** I haven't thought about any of that. Your call.

**Q44.** When someone moves up the waiting list but still has no place, should they be emailed their new position, or only be emailed when they actually get a place?

**A.** I haven't thought about emailing people who move up the queue without getting a place. Your call.

**Q45.** When a trip is cancelled, should further sign-ups and drop-outs be refused with a plain message, can an organiser un-cancel it, and should editing a cancelled trip be refused?

**A.** I haven't thought about that. Your call.

**Q46.** Are these rules acceptable: places is a whole number from 1 to 500, starts_at must be in the future on creation, and title is non-empty up to 200 characters? If places is lowered below the going count, should waiting members be promoted only once going falls below places? In AUTH=header mode, should an unknown or removed X-Member-Email give 401 and replace Bearer sessions and login endpoints entirely? Should the login-link limit (3/hour) be a rolling hour on the app clock, with a reply identical to a normal one? If a data file is corrupt or a template is missing, should the server keep running, log a readable line to stderr and use built-in default wording?

**A.** I haven't thought about those limits on places and titles. Your call. With places cut below the number going, yes, nobody moves up until the number going is below the places. With `AUTH=header`, the caller is whoever is in `X-Member-Email` and link requests are refused. I haven't thought about the status code for an unknown address. Your call. The login limit is 3 an hour and the reply looks the same; rolling or not is your call. I haven't thought about corrupt data files or missing templates. Your call.

**Q47.** When an email fails to send, should the server retry automatically (how often, for how long) or leave it for an organiser to resend by hand? How should organisers see which member and event a failure was for, and where can they see which emails were sent to a member (is the outbox folder enough, or do you want something like GET /mail)? May I blank out login tokens in failed-mail records and the audit log so organisers can see a login mail failed but not use the link?

**A.** I haven't thought about any of that. Your call.

**Q48.** Should organisers be able to list all members including removed ones (name, email, phone, organiser flag, status), correct a member's name, phone or email, and promote or demote organisers (for example PATCH /members/{id})? Can members edit their own phone number? May I refuse removing or demoting the last active organiser (including themselves) with 409? Should POST /members send a welcome email with a login link?

**A.** I haven't thought about that. Your call.

**Q49.** When a member is removed, should they be taken off waiting lists for future trips (with those behind moving up)? If their email is later wanted again, should an organiser reinstate the same member with their history, or create a new member with a clean history? If a removed member asks for their data to be erased, should organisers be able to anonymise them (wipe name, phone and email but keep 'Former member' in the history), or is data kept indefinitely?

**A.** I haven't thought about any of that. Your call.

**Q50.** If IMPORT_FILE is set but DATA_DIR already holds data, should the server refuse to start, ignore the import, or overwrite? After an import, should reminders already sent on the old server count as sent (with no emails sent because of the import)? Should the export include the audit log, failed-mail list and reminder-sent state, but not sessions or login links?

**A.** I haven't thought about an import into a `DATA_DIR` that already has data, or about reminders after an import. Your call. The export has to include the organiser log and the failed mail, because the club must be able to leave with everything. I haven't thought about sessions and login links. Your call.

**Q51.** What should GET /log show per entry, can it be filtered (by trip, member or date range), and is keeping entries forever fine? Should it include login-link requests or only organiser actions, record which organiser acted on someone's behalf, and be organiser-only (403 for members), as should GET /mail/failures?

**A.** Each entry has `at`, `by`, `action`, `member` and `trip_id`, with `by` being the organiser who acted. When a member says "I never dropped out", someone has to be able to check. Both `GET /log` and `GET /mail/failures` are for organisers only. I haven't thought about filtering, keeping entries, or logging link requests. Your call.

**Q52.** On email wording and privacy: should the login email say more than the link (valid for 7 days, what to do if they didn't ask for it)? Is a plain one-sentence `message` enough for each refused sign-up (full, started, cancelled, removed), or do you want specific wording? Is it acceptable that reply_to shows the trip contacts' email addresses to all going or waiting members, and should `contacts` be shown in trip data (names only, or names and emails)? When an organiser signs someone up or drops them out, should the member's email say it was done by the club without naming the organiser?

**A.** I haven't thought about the login email wording. Your call. One full plain sentence in `message` is what I want for every refusal, because the screens show it as it is. The exact wording is your call. Yes, replies going to the trip's contacts through `reply_to` is the point, because they reply to emails. I haven't thought about how `contacts` shows in trip data, or about naming the organiser in on-behalf emails. Your call.
