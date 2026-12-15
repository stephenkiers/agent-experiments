# Questions put to the client, and the client's answers

**Q1.** When a trip is full and someone who has a place drops out, should the first person on the waiting list automatically get the place (and an email), or should an organiser decide? Do they have to confirm the place, or just get it immediately?

**A.** It goes automatically to the first person waiting, and they get an email saying so. No confirming, they just have it. It's fair and it's no work for the organiser.

**Q2.** Should signing up for a trip that has already started or been cancelled be refused, and should dropping out be blocked close to the start time (e.g. within 24 hours)?

**A.** Yes, refuse a sign-up once the trip has started. I haven't thought about sign-ups to a cancelled trip, so that's your call. Don't block dropping out close to the start. Better they tell us, so someone else can have the seat.

**Q3.** If a member signs up when already going or waiting for the same trip, or drops out when not signed up, should that be an error (4xx) or a harmless no-op returning their current status? Can a member hold two places or two waiting spots on the same trip?

**A.** No error. Return 200 with their current state, same place and same waiting position as before. They click twice, and an error makes them phone the organiser. One place per member per trip, and never two waiting spots either.

**Q4.** If an organiser raises the number of places on a trip, should waiting people be promoted automatically in order? If places are lowered below the number already going, should the change be refused, or should someone be moved to waiting or removed (and who, e.g. the last to sign up)?

**A.** Raising the places: yes, the people waiting move up by the normal rules and get an email. Lowering below the number going: nobody is removed or moved to waiting. The trip is over-full, takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q5.** How long should a login link stay valid, should it be single-use, and how long should a session last before the member must log in again? (Suggestion: links valid 15 minutes and single-use, sessions 30 days.)

**A.** Seven days, and it can be used more than once. Staying logged in lasts 90 days. Members open the mail days late and click twice, and nothing here is worth stealing.

**Q6.** Should POST /login/request answer identically (200, and send mail only to known members) whether or not the email belongs to a member, so outsiders can't discover who is in the club, or return an error such as 404 for unknown addresses?

**A.** Identical, same status and same body. Otherwise anyone can find out who's in the club. An unknown address gets no mail and no member is created.

**Q7.** When an organiser deletes a member, should that person be removed from all trips they are going or waiting on (promoting waiting people into freed places), have their sessions and login links invalidated immediately, and have their personal data erased, or should past-trip history be kept?

**A.** Switch them off, don't delete them. They can't log in, and their places on future trips are freed and passed on to whoever is waiting. Past trips still show them, because the club wants its history. They get no email about it.

**Q8.** Can organisers create other organisers (POST /members with organiser true), and can an organiser remove another organiser or themselves? Should the last remaining organiser be protected from removal?

**A.** I haven't thought about that. Your call.

**Q9.** Can a member see other members' names, phone numbers or emails anywhere, or only organisers (members seeing just counts)? Should a member see only their own status (going/waiting/position) in GET /trips/{id}?

**A.** Phone numbers and full names are for organisers only. A member with a place sees the others going as first name and initial, like "Mary O.". A member without a place sees only how many are going. On the trip they also see their own status in `me`: going, waiting with their own `position`, offered, or none. They don't see how long the waiting list is or who is on it.

**Q10.** How long before the trip starts should the reminder be sent (e.g. 24 hours), and should it go only to members who are going, not those on the waiting list?

**A.** Two days before, at 09:00 club time, and only to people with a place. Two days gives time to fill a freed seat before the last-day rush. Put the numbers in the config as `reminder_days` and `reminder_hour`.

**Q11.** When an organiser changes a trip's start time or title, should going and waiting members be emailed about the change? Should reminders be rescheduled to the new time, or re-sent if already sent, or sent at most once per person per trip (including when the clock jumps past several reminder times at once)?

**A.** I haven't thought about emailing changes or rescheduling reminders. Your call. Each reminder goes exactly once per person, even if the clock jumps past it or the server restarts.

**Q12.** When a trip is cancelled, should everyone going and waiting get a cancellation email?

**A.** Yes, everyone going or waiting gets an email. The trip stays in the list marked `cancelled: true`, because a trip that vanishes makes people phone.

**Q13.** Should GET /trips list cancelled and past trips (marked as such) or only upcoming active ones, and what should the organiser-only trip view show for cancelled and past trips?

**A.** Cancelled trips stay in the list, marked `cancelled: true`. Past trips are left out unless asked for, soonest first. I haven't thought about the organiser view for those. Your call.

**Q14.** Should members be able to sign themselves up or drop out only for themselves, or should organisers also be able to sign up or remove members on their trips' behalf (e.g. someone phones in)? The contract has no such endpoint; do you want one? Can organisers also sign up as members?

**A.** Yes, an organiser can sign a member up or drop them out on their behalf, because some members phone. Use the normal sign-up and drop-out calls with `member_id` in the body. The member gets an email, and a member trying to do it for someone else is refused. I haven't thought about organisers signing themselves up. Your call.

**Q15.** When the server restarts (crash, deploy, reboot), must all trips, signups, waiting lists, sessions and pending reminders survive, and should a reminder that came due while the server was down still be sent on restart (once only)?

**A.** Yes, a sign-up we've confirmed must survive the server being killed. A lost sign-up strands someone. A reminder that came due while it was down gets sent on restart, exactly once.

**Q16.** Can several people sign up at the same moment for the last place? I'll serialise all changes so it never oversells; is it acceptable that requests are handled one at a time?

**A.** Exactly one of them gets the last place, and the rest join the waiting list in the order they came. How you make that happen is up to you.

**Q17.** Should the first organiser from ORGANISER_EMAIL be able to log in even though no member record exists yet (created automatically at first start)? If ORGANISER_EMAIL changes between starts, should a new organiser be added with the old one left as is?

**A.** I haven't thought about that. Your call.

**Q18.** Should trips be required to have a start time in the future and at least 1 place when created, or are there cases (e.g. unlimited places, 0 places) you want allowed?

**A.** I haven't thought about that. Your call.

**Q19.** Should emails to members (changes, reminders) contain only trip title and time, with no other members' details?

**A.** I haven't thought about that. Your call.

**Q20.** Should members get an email confirming their own signup or dropout, or only emails when something else changes for them (promotion from the waiting list, trip cancelled or changed, removal)?

**A.** I haven't thought about that. Your call.

**Q21.** Do you want members told when their waiting-list position changes because someone ahead of them dropped out, or only when they actually get a place?

**A.** I haven't thought about that. Your call.

**Q22.** If a waiting-list person is promoted close to or after the reminder time has already passed, should they still get a reminder (or an immediate one)?

**A.** Yes. If the reminder time has already passed when they get the place, send them the reminder at once, one time.

**Q23.** Should members be allowed to sign up for overlapping trips, or is there any limit on how many trips one member can join?

**A.** I haven't thought about that. Your call.

**Q24.** Is it fine to rate-limit login requests per email and per client (e.g. 5 per hour per email) to stop abuse and email flooding?

**A.** Yes. At most three login links per email address per hour, and count addresses that aren't members too. The reply stays exactly the same, just no more mail goes out. I haven't thought about per-client limits. Your call.

**Q25.** If writing an email to the outbox fails midway (disk full, crash), is it acceptable to retry on restart even if that risks a rare duplicate, or do you prefer never duplicating and risking a missed email?

**A.** Whatever happens, the sign-up or drop-out still succeeds. A sign-up mustn't be lost because the mail didn't go. Keep the failed mail and let organisers list failures at `GET /mail/failures`. Retrying against the risk of a duplicate I haven't thought about. Your call.

**Q26.** Is data under DATA_DIR (including phone numbers) acceptable stored unencrypted but with file permissions restricted to the server user?

**A.** I haven't thought about that. Your call.

**Q27.** May I log organiser actions (trip changes, member deletions) in an audit file under DATA_DIR, without including phone numbers?

**A.** Yes. Record anything an organiser does for someone else or to a trip, with who and when, and let organisers read it at `GET /log`. When a member says "I never dropped out", someone has to be able to check.

**Q28.** Should the server write logs (requests, errors, emails sent) to stdout or a file under DATA_DIR, and is there anything an operator needs to see when something fails?

**A.** That's up to you.

**Q29.** Is there an expected maximum data size or retention period, e.g. should old trips, outbox files, expired tokens and sessions be cleaned up after some time?

**A.** I haven't thought about that. Your call.

**Q30.** Which time zone is 'club time' for the 09:00 reminder (for example Europe/London, with daylight saving)? Or should it be a config value such as `club_timezone`?

**A.** One zone for the whole club, set once in `DATA_DIR/config.json` as `timezone`, not `club_timezone`. It takes an IANA name such as Europe/London, daylight saving included, and is Europe/London if it's left out. Everyone's in one place, so 9:00 has to mean 9:00.

**Q31.** Q9 mentions an 'offered' status in `me`, but promotion from the waiting list is automatic with no confirming. Is there any case where a member is 'offered' a place, or should `me` only be going, waiting or none?

**A.** Yes, there is a case. In the last 24 hours before a trip, a freed place isn't given out automatically. Everyone waiting is emailed, they show as `offered`, and the first to accept with `POST /trips/{id}/accept` gets it. Someone moved up an hour before the start may never see the email, and the seat goes empty.

**Q32.** If someone is on the waiting list and the organiser lowers the places and later raises them again, should the waiting order stay exactly as it was? (I assume yes.)

**A.** Yes. It's first come, first served, so the waiting order follows when people joined, with no gaps and nobody repeated.

**Q33.** Can a switched-off member be switched back on later, or can the same email address be reused for a new member? Should the history be kept in either case, or must the email stay blocked?

**A.** I haven't thought about that. Your call.

**Q34.** If an organiser changes a trip's start time after reminders were sent, should going members get a fresh reminder for the new time (once), or no second reminder?

**A.** I haven't thought about that. Your call.

**Q35.** If an organiser moves a trip's start time earlier than now or to a time that has already passed, should that be refused?

**A.** I haven't thought about that. Your call.

**Q36.** Is the club in the UK or EU, so that data-protection rules (GDPR) apply and I should keep stored personal data to the minimum the service needs?

**A.** I haven't thought about that. Your call.

**Q37.** Members' phone numbers are personal data and past trips keep showing switched-off members. If a former member asks for their data to be erased, should an organiser be able to wipe their name, phone and email while their past trip entries stay as an anonymous 'former member'?

**A.** I haven't thought about that. Your call.

**Q38.** If an email can't be written to the outbox, how many times and how often should I retry before leaving it in the failures list, and should an organiser be able to trigger a manual retry?

**A.** I haven't thought about that. Your call.

**Q39.** If the server finds corrupt or unreadable data files at startup, should it refuse to start with a clear error, or start with what it can read and report the problem?

**A.** I haven't thought about that. Your call.

**Q40.** How many days should I keep audit log entries, sent outbox files, and old trips before cleaning up, or should nothing ever be deleted?

**A.** I haven't thought about that. Your call.

**Q41.** Is it fine to keep the data as plain files under DATA_DIR, with restricted permissions (owner-only), and should an organiser be able to download a backup copy, or will you back up the folder yourself?

**A.** How you store it and the permissions are up to you. For backup, an organiser can take everything out as one JSON file with `GET /export`, and a new server started with `IMPORT_FILE` pointing at that file loads it. The club must be able to leave.

**Q42.** Should `GET /log` and `GET /mail/failures` be paged or limited (e.g. latest 200 entries), given they can grow over time?

**A.** I haven't thought about that. Your call.

**Q43.** Should the server write operational logs (errors, failed mails, startup/recovery summary) to stdout, a file under DATA_DIR, or both? Is stdout fine by default?

**A.** That's up to you.
