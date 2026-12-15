# Questions put to the client, and the client's answers

**Q1.** When a member drops out of a full trip and people are waiting, should the first waiting person automatically get the place (and be emailed), or should an organiser decide, or should the waiting person have a time window to confirm before it passes to the next?

**A.** The first person waiting gets the place automatically, and they're emailed. It's fair, and it's no work for the organiser.

**Q2.** When an organiser raises a trip's places and there is a waiting list, should waiting people be promoted automatically in order and emailed?

**A.** Yes. They move up by the normal rules, in order, and each one gets an email.

**Q3.** When an organiser lowers a trip's places below the number already going, should existing members keep their places (trip simply over-full), should the change be refused, or should the most recent signups be moved to the waiting list (and emailed)?

**A.** Nobody is removed. The trip is simply over-full and takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q4.** When a trip is cancelled, should everyone going or waiting be emailed, and should later signups, dropouts and reminders for it be refused or skipped?

**A.** Yes, everyone signed up or waiting is emailed. The trip stays in the list marked cancelled, with `"cancelled": true`, because a trip that vanishes makes people phone. As for refusing or skipping things on it afterwards, I haven't thought about that. Your call.

**Q5.** If an organiser changes a trip's start time or title, should going and waiting members be emailed, and should the reminder be rescheduled to the new time?

**A.** I haven't thought about that. Your call.

**Q6.** How long before a trip should the reminder go out (e.g. 24 or 48 hours), and should it go to going members only or also to those waiting?

**A.** One reminder, two days before at 09:00 club time, and only to people who have a place. It should say how to drop out. Two days leaves time to fill a freed place before the last 24 hours. The days and the hour go in the config as `reminder_days` and `reminder_hour`.

**Q7.** When an organiser removes a member, should their trip places be released (promoting people from the waiting list), their sessions and login links revoked immediately, and should the member be emailed?

**A.** They're switched off, not deleted, so they can't log in any more. Their places on future trips are freed and passed on to whoever's waiting, and past trips still show them. They don't get an email.

**Q8.** How long should a login link stay valid, and should it be usable only once?

**A.** Seven days, and it can be used more than once. Members open mail days late and click twice, and nothing here is worth stealing.

**Q9.** How long should a session last before the member must request a new login link?

**A.** 90 days.

**Q10.** If someone requests a login link with an email that is not a member, should the reply look identical to a known email (200, no email sent) so outsiders cannot discover who belongs?

**A.** Yes, exactly the same reply, same status and same body, whether or not the address belongs to a member. Otherwise anyone can find out who's in the club.

**Q11.** Should members be able to see who else is going on a trip (names, phones, emails), or only organisers, or only a count of places taken?

**A.** A member who has a place sees the others going as first name and initial, like `{"name": "Mary O."}` in a `going` list. A member without a place only sees how many are going. Full names and phone numbers are for organisers only, because the committee doesn't want phone numbers getting around.

**Q12.** Should a member see their own status on a trip (going, waiting with position, or not signed up) in GET /trips and GET /trips/{id}?

**A.** Yes. Reading a trip, a member sees their own state in `me`: `going`, `waiting` with their own `position`, `offered`, or `none`. They aren't shown how long the waiting list is or who's on it. Organisers see all of it.

**Q13.** Should signing up or dropping out be refused once a trip has started or passed?

**A.** Yes, both are refused once it's started. Signing up is refused, and so is dropping out: they get a plain message that the trip has started, and the record still shows them as going. Money and reservations are the organiser's business, not the tool's.

**Q14.** Should a trip's start time be allowed in the past when created or moved, and should zero places be allowed?

**A.** I haven't thought about that. Your call.

**Q15.** If someone signs up for a trip they are already going or waiting on, should that be an error or just return their current status?

**A.** Not an error. It just succeeds with a 200 and their current state, waiting position included. They click twice, and an error makes them phone.

**Q16.** When the server restarts (crash, deploy, reboot), must all trips, signups, waiting lists, sessions and pending emails/reminders survive, and must a reminder due while it was down still be sent once, and never twice?

**A.** Yes. A sign-up that was confirmed has to survive the server being killed. Each reminder goes out exactly once, whatever restarts or clock jumps happen around the reminder time.

**Q17.** Must two simultaneous signups for the last place be strictly safe (never overbooking), and is a single server process on one machine sufficient?

**A.** Yes, strictly safe: if two people ask for the last place at once, exactly one gets it, and the waiting order follows arrival. A double-booked seat strands someone. How many processes is up to you.

**Q18.** If an email cannot be written (disk full, bad DATA_DIR), should the triggering action still succeed or be refused so members are not silently left uninformed?

**A.** The action still succeeds. A sign-up mustn't be lost because the mail failed. Keep the failed mail, and let organisers list the failures at `GET /mail/failures`.

**Q19.** Which events should trigger an email to a member: signup confirmation, waiting-list placement, promotion, dropout confirmation, trip cancelled, time/title changed, removed from trip, waiting position changes?

**A.** The one that matters most is that someone who moves up from the waiting list gets an email telling them they're going. Ask me about specifics.

**Q20.** Is it fine for confirmation emails to go to the member who acted as well as to anyone affected?

**A.** I haven't thought about that. Your call.

**Q21.** What format and time zone (UTC or club local time) should trip times have in emails, and should they include title and start time in plain readable text?

**A.** Club local time, everywhere, set once as `timezone` in the config. Everyone's in one place, so 9:00 must mean 9:00. Write times as 24-hour HH:MM.

**Q22.** Can organisers create other organisers (organiser: true), can an organiser delete another organiser or themselves, and is the last remaining organiser protected from deletion? Is it okay for organisers to sign up for trips as ordinary participants?

**A.** I haven't thought about that. Your call.

**Q23.** Should organisers be able to promote or demote organisers and change a member's details after creation, or only create and delete?

**A.** I haven't thought about that. Your call.

**Q24.** Should organisers be able to add or remove a specific member from a trip on their behalf (e.g. a phone request), or is that out of scope for now?

**A.** Yes, an organiser can sign a member up or drop them out on their behalf, by putting `member_id` in the body. The member is emailed. Some members phone.

**Q25.** If an organiser creates a member with an email that already exists, should it be refused, and should email matching for login be case-insensitive?

**A.** Yes, refused. Every member has their own address. Compare addresses ignoring case and spaces, for login as well.

**Q26.** Should login-link requests be rate limited per email or per client (e.g. 5 per hour) to prevent email flooding?

**A.** Per email address: at most 3 links an hour, and addresses that aren't members count too. After that no mail is sent, but the reply looks the same. It stops someone filling a member's inbox.

**Q27.** Should GET /trips show past and cancelled trips, or only upcoming active ones?

**A.** Past trips are left out unless asked for, and the list runs soonest first. Cancelled trips stay in, marked `"cancelled": true`, so nobody wonders where they went.

**Q28.** Should a member be blocked from joining a trip that clashes with another trip they are going on, or is there any limit on how many trips they can join?

**A.** I haven't thought about that. Your call.

**Q29.** Should there be a cut-off before a trip after which dropping out is refused or flagged to organisers as a late dropout?

**A.** I haven't thought about that. Your call.

**Q30.** Should a member who drops out and signs up again go to the back of the waiting list as a new signup?

**A.** Yes, they go to the back.

**Q31.** When a member is deleted, should their past signups and history be kept (anonymised or not) or erased entirely (e.g. for privacy requests), and how long should past trips, attendance history and departed members' data be kept?

**A.** Don't erase them. They're switched off, and past trips still show them, because the club wants its trip history. How long things are kept, I haven't thought about. Your call.

**Q32.** Is there any retention or size limit for the outbox folder, stored tokens and logs, and is it fine to log requests and errors to stdout/stderr without tokens or personal details?

**A.** I haven't thought about that. Your call.

**Q33.** What scale should I plan for (roughly how many members, trips running at once, and concurrent signups on popular trips, now and in two years)?

**A.** About 200 members and six or so organisers. Beyond that, I haven't thought about it. Your call.

**Q34.** Will real email sending replace the outbox files later (should the outbox remain a queue with delivery status), and might different reminder timings or other channels (SMS, push) be wanted?

**A.** Yes, the club will move to a mail service later. How mail is sent should be swappable by a setting: `MAIL_SENDER` names a Python module with `send(message)`, and the default writes to the outbox. Other channels I haven't thought about. Your call.

**Q35.** Will more than one club or other kinds of events ever share this service, and should the data model leave room for extra trip details (meeting place, difficulty, cost), payments or attendance recording?

**A.** I haven't thought about that. Your call.

**Q36.** Do you need an audit trail of who changed what (organiser edits, removals), and for how long should it be kept?

**A.** Yes. Anything an organiser does for someone else, or to a trip, is recorded with who and when, and organisers can read it at `GET /log`. When a member says "I never dropped out", someone has to be able to check. How long to keep it, I haven't thought about.

**Q37.** Should the API be kept stable or versioned since another person is building screens on it?

**A.** I haven't thought about that. Your call.

**Q38.** Will the data need to be exportable or migratable to another database or host later, and who will operate backups?

**A.** Yes, the club must be able to leave. An organiser takes everything out as one JSON file from `GET /export`, and a new server started with `IMPORT_FILE` comes back from it whole. Who does backups, I haven't thought about.

**Q39.** Is it always one email address per member, and should members be able to change their own email, name or phone, or is that organiser only?

**A.** Yes, one address per member, and no two members share one. Who can change their details, I haven't thought about. Your call.

**Q40.** Should organisers be able to revoke a member's sessions without deleting them?

**A.** I haven't thought about that. Your call.

**Q41.** In `me`, what does `offered` mean? Promotion from the waiting list is automatic, so is there ever a pending offer a member must accept, or can I never return `offered`?

**A.** You do return it. In the last 24 hours before a trip, a freed place isn't given out automatically. Everyone waiting is emailed, and the first to accept with `POST /trips/{id}/accept` and `{}` gets it, which answers 200 `{"status": "going"}`. Someone moved up an hour before may never see the email, and then the seat goes empty.

**Q42.** When a reminder's time (two days before at 09:00) has already passed, should it be sent immediately, skipped, or sent only if the trip hasn't started? This covers someone promoted from the waiting list late, a trip created or moved inside the window, and the server being down when the reminder came due.

**A.** Someone who gets a place after the reminder time has passed gets the reminder at once, one time. If the server was down when it came due, it still goes out exactly once. A trip created or moved inside the window I haven't thought about. Your call.

**Q43.** When an organiser moves a trip's start time, should the reminder move to the new time and be sent again even if one was already sent (or does 'exactly once' mean never again), and should going and waiting members get an email about the change?

**A.** I haven't thought about that. Your call.

**Q44.** If an organiser lowers the places below the number going and someone later drops out, should a waiting person be promoted only once the going count falls below places, rather than on every dropout?

**A.** Yes. On an over-full trip a drop-out moves nobody up until the number going is below the places. Then the normal rules apply.

**Q45.** Which emails should members get: confirmations for their own actions (sign-up, waiting-list placement, drop-out), or only for things done to them or changes they didn't cause? Should promotion because an organiser removed a member or raised the places use the same 'you're going' email as a normal dropout?

**A.** Confirmations for a member's own actions I haven't thought about, so that's your call. Whether promotion after a removal or a rise in places uses the same email as a normal drop-out is also your call. Either way, the person who moves up must be emailed that they're going.

**Q46.** When mail fails and is kept in GET /mail/failures, should the server retry it automatically (how often, how many times), or only list it for organisers to deal with?

**A.** Keep the failed mail and let organisers list it at `GET /mail/failures`. Retrying I haven't thought about. Your call.

**Q47.** Can organisers promote or demote other organisers (or only by creating or editing a member), may an organiser remove themselves, and should removing the last active organiser be refused?

**A.** I haven't thought about that. Your call.

**Q48.** When a member is removed (switched off), should their sessions and unused login links stop working immediately, should they stop getting reminders and cancellation emails, should they stay shown as going on trips already started or past (with only future trips freeing their place), and if they rejoin later with the same email, can an organiser reactivate the old record to keep their history?

**A.** They can't log in any more once they're switched off. Their places on future trips are freed and passed on, and past trips still show them. The rest I haven't thought about. Your call.

**Q49.** What can members see of each other? Is email visible to organisers only? Should the `going` list show exactly 'First L.' (just the single name if there is no surname) with no member_id or phone? Should all organisers see every member's full details?

**A.** A member with a place sees the others going as first name and initial, like `{"name": "Mary O."}` in the `going` list. A one-word name is shown whole. Phone numbers and full names are for organisers only, and organisers see everything. Where email addresses fit in I haven't thought about. Your call.

**Q50.** Should GET /export, GET /log and GET /mail/failures be organiser-only? Should the export exclude session and login tokens (and the outbox, failed mail and audit log, or include only members, trips, signups and config)? Should IMPORT_FILE be allowed only at startup on an empty data folder and never through the API?

**A.** Yes, all three are organiser-only. The export is everything, and that includes the organiser log and the failed mail. Whether tokens go in is your call. `IMPORT_FILE` is read when a server starts with an empty `DATA_DIR`; I haven't thought about doing it through the API.

**Q51.** Should login and session tokens be stored hashed, should outbox files and login emails (which contain live tokens) be treated as sensitive with an owner-only (0700) folder, and should login requests and wrong-token attempts be rate limited per client address?

**A.** Login links are limited per email address, at most 3 an hour. Hashing, folder permissions and limits per client address I haven't thought about. Your call.

**Q52.** Can members edit their own name, phone or email, or is that organiser-only for now? Can organisers edit a member's details?

**A.** I haven't thought about that. Your call.

**Q53.** What should the audit log (GET /log) record: only successful trip edits and actions done on behalf of members, or also member creation and removal, login events, and failed or refused actions? How long should log entries, old outbox mail and expired tokens be kept?

**A.** Anything an organiser does for someone else, or to a trip, is recorded with who and when. Beyond that, and how long things are kept, I haven't thought about it. Your call.

**Q54.** How should cancelled trips behave: refuse sign-ups and drop-outs with a plain message, skip reminders, keep going and waiting lists visible to organisers, and keep the trip details visible to members who never joined? Also, are zero places allowed, may a trip be created or moved to a start time in the past, should organiser-made sign-ups and drop-outs be refused after the trip has started, and can an organiser sign up as an ordinary participant?

**A.** How cancelled trips behave beyond staying in the list marked `"cancelled": true`, I haven't thought about. Zero places and past start times are your call. Nobody signs up or drops out once a trip has started, including through an organiser, because nobody joins part-way. Organisers signing up themselves I haven't thought about. Your call.

**Q55.** Operational settings: where should `reminder_days`, `reminder_hour` and `timezone` live (file in DATA_DIR or environment variables, with what defaults)? Should a corrupted data file stop startup with a clear error rather than starting empty? Should the server log per-request lines without personal details or tokens? How should clients ask for past trips (e.g. `?include_past=true`)?

**A.** The club's values live in `DATA_DIR/config.json`, all optional: `timezone` defaults to `Europe/London`, `reminder_days` to 2 and `reminder_hour` to 9. The numbers will be argued about at the next committee meeting. A corrupted data file, request logging and how past trips are asked for I haven't thought about. Your call.
