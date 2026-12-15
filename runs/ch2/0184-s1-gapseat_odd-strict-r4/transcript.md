# Questions put to the client, and the client's answers

**Q1.** When a place frees up (a member drops out, or an organiser raises the number of places), should waiting people be promoted automatically in order and emailed, or should an organiser decide?

**A.** Automatically. The place goes to the first person waiting and they're emailed. It's fair and it's no work for the organiser. If an organiser raises the places, people move up by the same rules, with mail.

**Q2.** If an organiser lowers the number of places below the number already going, what should happen: refuse the change, keep everyone and just stop new signups, or move the latest signups to the waiting list?

**A.** Keep everyone. The trip is over-full, takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q3.** When a member is deleted, should their trip places be released (with the waiting list promoted), should their login links and sessions stop working immediately, and should their personal data be erased entirely or kept as history?

**A.** Switch them off, don't delete them. They can't log in any more, and their places on future trips are freed and passed on to whoever is waiting. Past trips still show them, because the club wants its history.

**Q4.** Can organisers create other organisers (via POST /members with organiser true), and can an organiser remove themselves or another organiser, including the first one, or must there always be at least one?

**A.** I haven't thought about that. Your call.

**Q5.** How long should a login link stay valid, and should it be single-use (default suggestion: single-use, 15 minutes)?

**A.** Seven days, and it works more than once. Members open mail days late and click twice, and nothing here is worth stealing.

**Q6.** If someone requests a login link for an email that is not a member, should the reply be the same 200 with no email sent (so outsiders cannot discover who belongs), or an error?

**A.** The same reply either way, and no mail goes out for a non-member. Otherwise anyone can find out who's in the club.

**Q7.** How long should a session last before the member has to log in again (default suggestion: 30 days)?

**A.** 90 days. I don't want them logging in again more than they have to.

**Q8.** Should signup and dropout be refused for trips that have started or been cancelled, and should cancelled and past trips remain visible in GET /trips or only upcoming ones be listed by default?

**A.** Nobody can sign up once a trip has started. Dropping out after the start is refused with a plain message saying the trip has started, and they stay listed as going. A cancelled trip stays in the list marked `cancelled: true` so nobody phones asking where it went. Past trips are left out unless asked for. Signing up to a cancelled trip I haven't thought about, so that's your call.

**Q9.** When an organiser cancels a trip, should everyone going or waiting get a cancellation email and should reminders stop?

**A.** Yes, everyone signed up or waiting gets an email. A trip that just vanishes makes people phone. Whether the reminders stop I haven't thought about, so that's your call.

**Q10.** When a trip's start time is changed after people have signed up, should that be allowed, should those going and waiting be notified, and should the reminder be rescheduled to the new time?

**A.** I haven't thought about that. Your call.

**Q11.** Who should be able to see who is going on a trip: only organisers (names and phones) with members seeing only counts, or can members see names too?

**A.** A member with a place sees the others going as first name and initial, like "Mary O.", in a `going` list. A member without a place sees only how many are going. Full names and phone numbers are for organisers only, because phone numbers must not get around.

**Q12.** Should members see their own status on a trip (going, waiting and position) in GET /trips/{id} and the trip list, so the screens can show it?

**A.** Yes. A member reading a trip sees their own state in `me`, with `status` going, waiting, offered or none, plus their `position` when waiting. They aren't shown how long the waiting list is or who's on it. The trip list I haven't thought about, so that's your call.

**Q13.** Should organisers be able to sign a member up or remove them from a specific trip on the member's behalf (e.g. for people without email access)?

**A.** Yes. Some members phone. The organiser's call carries `member_id`, and the member is emailed.

**Q14.** When should the reminder be sent: a fixed number of hours before the start (e.g. 24 or 48) or at a set clock time such as 6pm the evening before? Should it be configurable per trip or club, or allow several reminders?

**A.** One reminder, two days before, at 09:00 club time. It's set club-wide in the config as `reminder_days` and `reminder_hour`, not per trip. Two days gives time to fill a freed place before the last 24 hours.

**Q15.** Who should receive the reminder: only those going, or also those on the waiting list? What about people who join after the reminder time, for example when promoted from the waiting list?

**A.** Only people with a place. Someone who gets a place after the reminder time gets the reminder at once, one time.

**Q16.** If the reminder time has already passed when the server starts or when a trip is created or signed up to late, should the reminder be sent immediately, skipped, or sent only to those who were going at the time?

**A.** Each reminder goes out exactly once, so a missed one isn't skipped and isn't sent twice either. Someone who gets a place after the reminder time is sent it straight away.

**Q17.** Which events should trigger an email (signup confirmed, waitlisted, promoted, waiting-list position changes, dropout confirmed, trip changed, trip cancelled, member removed), including emails for a member's own actions, and do you expect to add or reword these templates later?

**A.** Yes, the secretary will want to reword them. Keep the wording of each kind of mail in its own file under `templates/`, so it can be changed without touching code. Ask me about specifics.

**Q18.** If a member drops out and signs up again, should they go to the back of the waiting list or get a place if one is free, and is there a limit on repeats? Should signing up twice for the same trip, or dropping out when not signed up, be an error or just return the current status?

**A.** A waiting member who drops out and signs up again goes to the back. Signing up twice, or dropping out when not on the trip, just succeeds and returns where they stand, not an error. They click twice, and an error makes them phone. A limit on repeats I haven't thought about, so that's your call.

**Q19.** Should duplicate email addresses be refused when creating members, and should email matching be case-insensitive?

**A.** Yes. Every member has their own address, so a second member with the same one is refused. Compare addresses ignoring case and spaces.

**Q20.** Is the expected scale (about 200 members, a handful of trips, a few simultaneous signups) right, and must simultaneous signups for the last place be strictly safe so a trip is never overbooked?

**A.** About 200 members, yes. And it must be strictly safe: two people asking for the last place at once, exactly one gets it. A double-booked seat strands someone.

**Q21.** Is it fine to keep data as plain files under DATA_DIR with login tokens and sessions stored only as hashes, and must all trips, signups, sessions and unsent reminders survive a server restart?

**A.** How you store it is up to you. But yes, anything confirmed must survive the server being killed. Reminders must go out exactly once across a restart.

**Q22.** Who backs up DATA_DIR, and how much data loss would be acceptable after a crash or full disk, for example a signup lost from the last minute?

**A.** Once someone has been told their sign-up went through, it must not be lost, even if the server is killed. Who does backups I haven't thought about, so that's your call.

**Q23.** Should login requests be rate-limited per email and per client to stop email flooding or token guessing (default suggestion: a few per hour per address)?

**A.** At most 3 login links per email address per hour, counting addresses that aren't members too. It stops someone filling a member's inbox. Per client I haven't thought about, so that's your call.

**Q24.** Is it acceptable for emails (login links, change notices) to contain only the member's name and trip details, with no phone numbers or other members' information?

**A.** I haven't thought about that. Your call.

**Q25.** Which time zone do the club and its trips use (for example Europe/London), and should times in emails be shown in that zone, including across daylight-saving changes?

**A.** Every time is in the club's own zone, set once as `timezone` in the config, `Europe/London` if not set. That goes for what's sent and what's shown, through daylight-saving changes too, so "9:00" always means 9:00.

**Q26.** What will pick up the files in DATA_DIR/outbox/ later, does it need anything beyond to, subject and body (from address, reply-to, HTML, encoding), should old outbox files ever be deleted, and may all emails for a large cancellation be written at once or spaced out for rate limits?

**A.** The club will move to a mail service later, so make the sender swappable with a `MAIL_SENDER` setting naming a Python module with `send(message)`. Mail is plain text, no HTML. Each mail carries `reply_to` with the trip's contacts, because members reply to emails and a person must get it. Deleting old files and spacing them out I haven't thought about, so that's your call.

**Q27.** Where will this run (which machine, which Python version), and what restarts it after a crash or reboot? Is a few minutes of downtime acceptable?

**A.** That's up to you.

**Q28.** Will real login links point to a different domain than club.example (so the link base should be configurable), will the service sit behind a web proxy providing HTTPS and passing on the client address, and will the screens be served from a different address so CORS is needed?

**A.** That's up to you.

**Q29.** Do you already have a list of the 200 members (spreadsheet, CSV), and do you want a one-off import or is adding them one by one through the API enough?

**A.** I haven't thought about that. Your call.

**Q30.** How long should past trips and their attendee lists be kept, is the club bound by GDPR-style rules (copy or deletion of a member's data), and will you later store sensitive data (emergency contact, medical or dietary notes) that must stay out of emails and visible only to organisers?

**A.** Past trips keep their lists, because the club wants its history. The rest I haven't thought about, so that's your call.

**Q31.** How do members correct their own name, phone or email, given the contract has no member edit call, and should a changed email be verified first?

**A.** I haven't thought about that. Your call.

**Q32.** Do memberships lapse each year so inactive members should be disabled automatically after some date, or are members only added and removed by hand?

**A.** I haven't thought about that. Your call.

**Q33.** Do organisers need to export the going list (CSV or printable sheet for the trip leader), and should it include phone numbers?

**A.** I haven't thought about that. Your call.

**Q34.** Should organisers also get emails, for example when a trip fills up, when someone drops out close to the start, or when a trip is cancelled?

**A.** I haven't thought about that. Your call.

**Q35.** Should members be able to switch off reminders or other notices, and should emails carry a club name, signature or contact address for questions?

**A.** Switching notices off I haven't thought about, so that's your call. On contact: replies go to the trip's contacts, never a no-reply address. If a trip has no contacts left, they go to the `club_contact` address in the config.

**Q36.** Do members need to log out or have all their sessions revoked (e.g. after using a shared computer), and can one member be logged in on several devices at once?

**A.** I haven't thought about that. Your call.

**Q37.** Should organiser actions (removing members, cancelling or changing trips, signing people up) be recorded in a history that organisers can look at later?

**A.** Yes. Anything an organiser does for someone else, or to a trip, is recorded with who and when, and organisers can read it at `GET /log`. When a member says "I never dropped out", someone has to be able to check.

**Q38.** Where should operational logs (errors, failed email writes, reminder activity) go (stdout only, or also a file under DATA_DIR), and who looks at problems such as bounced emails, mistyped member addresses or an outbox that stops being collected, and how should the service make them visible?

**A.** If sending a mail fails, the action still succeeds. The failed mail is kept, and organisers can list failures at `GET /mail/failures`, so a sign-up is never lost because the mail is down. The rest I haven't thought about, so that's your call.

**Q39.** Which trip rules are likely to vary or be added later (priorities on the waiting list, guests, member limits, signup deadlines, dropout cutoffs, minimum numbers, recurring trips or copying a past trip), so I leave room for them in the trip model?

**A.** The numbers will be argued about at the next committee meeting, so they live in `DATA_DIR/config.json`, not in code. Ask me about specifics.

**Q40.** Do you expect to outgrow the file-based store or move to real SMTP mail, add other login methods (password, SSO) or roles beyond member/organiser, or need more endpoints and fields (a member's own signups, listing members, trip description/location/cost), so I should keep storage and mail behind swappable interfaces and records open to extra fields?

**A.** Mail, yes: the club will move to a mail service, so it's swappable with `MAIL_SENDER`. Login, yes: the national association plans one login for all clubs, so `AUTH=header` should trust the `X-Member-Email` header and send no links. Storage and extra fields are up to you. Other roles I haven't thought about, so that's your call.

**Q41.** Where do a trip's contacts for reply_to come from: the organiser who created the trip, all organisers, or an optional `contacts` list of email addresses that organisers set on each trip (via POST/PATCH /trips, defaulting to the creating organiser)? Are you also happy for those addresses to be shown to every member who receives a mail?

**A.** Each trip has a `contacts` list, but of organiser member ids, not email addresses. It starts as the organiser who made the trip and is changed with `PATCH /trips/{id}`. Replies go to all of them, and if none are left they go to the `club_contact` in the config. Whether those addresses showing to members is fine, I haven't thought about that. Your call.

**Q42.** For `AUTH=header`, should a request from an email that is not an active member be refused outright rather than the person being added as a member automatically?

**A.** Refused. Only people an organiser has added as members can get in, and nobody registers themselves. The club knows its members.

**Q43.** Does `me.status` 'offered' mean a promoted person must accept a freed place within some time, or is it never used because promotion from the waiting list is automatic and immediate (so 'offered' can be dropped)?

**A.** Keep it. Promotion is automatic, except in the last 24 hours before a trip. Then a freed place isn't given out: everyone waiting is emailed, and the first to accept with `POST /trips/{id}/accept` gets it. Someone moved up an hour before might never see it, and the seat would go empty.

**Q44.** For `AUTH=header`, is it acceptable that the server only honours `X-Member-Email` when it comes with a shared secret from an `AUTH_PROXY_SECRET` setting (or from a configured trusted proxy address), and refuses it otherwise, so nobody reaching the port directly can act as any member or organiser?

**A.** I haven't thought about that. Your call.

**Q45.** When an organiser signs a member up for a trip that is already full, should the member go on the waiting list like anyone else, or may the organiser force a place so the trip goes over its number of places?

**A.** They go on the waiting list like anyone else and are told their position. First come, first served.

**Q46.** With AUTH=header, should the Bearer session and login links be switched off completely in that mode?

**A.** Login links, yes: in that mode `POST /login/request` is refused and no links are sent. Bearer sessions I haven't thought about, so that's your call.

**Q47.** When a mail fails to send, should the server retry automatically (say every few minutes until it works) or stay failed until an organiser acts, and should a failed reminder still count as sent exactly once?

**A.** The action still succeeds. The failed mail is kept, and organisers can list failures at `GET /mail/failures`, so a sign-up is never lost because the mail is down. Retrying, and whether a failed reminder counts as sent, I haven't thought about. Your call.

**Q48.** If the server was down at a trip's reminder time and comes back after the trip has already started, should the late reminder still be sent or dropped?

**A.** I haven't thought about that. Your call.

**Q49.** Do you want to give me the wording for each kind of email now (signup, waiting list, promotion, dropout, trip change, cancellation, reminder, login link), or should I write plain default wording in `templates/` for the secretary to edit later?

**A.** I haven't got wording for you. Write plain default text, one file per kind of mail under `templates/`, and the secretary will reword it.
