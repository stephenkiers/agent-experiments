# Questions put to the client, and the client's answers

**Q1.** When a place opens up on a full trip (someone drops out, places are increased, or a member is removed), should the next waiting person be promoted automatically, in order and with an email, or should an organiser decide?

**A.** Automatically. The place goes to the first person waiting, and they get an email. That's fair, and it's no work for the organiser. The same applies whether the place came from a drop-out, extra places, or a removed member.

**Q2.** If an organiser lowers a trip's places below the number already going, should the change be refused, should the extra people stay going, or should the most recent sign-ups be moved to the waiting list (and notified)?

**A.** Nobody is removed, so the extra people stay going. The trip is over-full and takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q3.** Is the waiting list strictly first-come-first-served, and if a member drops out and signs up again do they go to the back of the queue? Might priority rules (e.g. for people who missed out before) be needed later?

**A.** Yes, first come, first served. If someone drops off the waiting list and signs up again, they go to the back. I haven't thought about priority rules. Your call.

**Q4.** If the next waiting person is skipped or removed when a place opens, should we simply move on to the following person in order, with no time limit for anyone to confirm?

**A.** Yes. The place just goes to the next person in order and they're emailed. Nobody has to confirm anything.

**Q5.** Can members sign up for (or drop out of) a trip that has already started, is in the past, or is cancelled? Proposed: refuse these.

**A.** Refuse sign-ups once a trip has started. Dropping out after the start is refused too, with a plain message saying the trip has started, and they still show as going. I haven't thought about cancelled trips. Your call.

**Q6.** If a member who is already going or waiting signs up again, should it be an error or just return their current status? Same question for dropping out when not signed up.

**A.** Not an error. It succeeds with a 200 and gives back their current state, including waiting and position. They click twice, and an error makes them phone.

**Q7.** How long should a login link stay valid, and is it single-use? How long should a session last before the member needs a new link?

**A.** Seven days, and it can be used more than once. Staying logged in lasts 90 days. Members open mail days late and click twice, and nothing here is worth stealing.

**Q8.** If someone who is not a member requests a login link, should we send nothing and return the same 200 reply as for a member (so membership isn't revealed), or tell them they're not a member?

**A.** Send nothing and give exactly the same reply as for a member. Otherwise anyone can find out who's in the club.

**Q9.** Should login-link requests and failed token attempts be rate-limited per email/IP (e.g. a few per hour) to prevent mail flooding and token guessing, and what limit?

**A.** At most 3 login links per email address per hour, and requests for non-members count too. After that no mail goes out, but the reply looks the same. I haven't thought about failed token attempts or limits by IP. Your call.

**Q10.** Can organisers create other organisers and demote them? Can an organiser delete themselves, the first organiser (from ORGANISER_EMAIL) or the last remaining organiser?

**A.** I haven't thought about that. Your call.

**Q11.** Can organisers sign members up for, or remove them from, a trip on their behalf (e.g. someone who phones in)? Can organisers also sign up as ordinary members?

**A.** Yes. Some members phone, so an organiser can sign them up or drop them out by passing `member_id`, and the member gets an email. I haven't thought about organisers signing up as ordinary members. Your call.

**Q12.** When a member is deleted, should they be removed from all upcoming trips (with waiting people promoted), should their sessions and login links stop working immediately, and should their past history be kept or their personal data erased?

**A.** Don't delete them. Switch them off so they can't log in. Their places on future trips are freed and passed on to people waiting, and past trips still show them. They don't get an email about it. I haven't thought about erasing their personal data. Your call.

**Q13.** Which events should trigger an email to a member: signup confirmed, put on waiting list, promoted from waiting list, dropped out (confirmation to the person who dropped), trip cancelled, trip time changed, places reduced, removed by organiser? Any to add or leave out?

**A.** The one that matters most is when someone is moved up from the waiting list. They must get an email, or they won't know they're going. Ask me about specifics.

**Q14.** When a trip is cancelled, should everyone going or waiting be emailed?

**A.** Yes, everyone signed up or waiting gets an email. The trip stays in the list marked `cancelled: true`, because a trip that vanishes makes people phone.

**Q15.** Should GET /trips include past and cancelled trips (cancelled ones marked as such) or only upcoming ones, and will filters or paging be needed later?

**A.** Soonest first, and past trips are left out unless asked for. A cancelled trip stays in the list marked as cancelled. I haven't thought about filters or paging. Your call.

**Q16.** How long before a trip should the reminder go out (e.g. 24 hours), and should it go to waiting-list people as well as those going?

**A.** One reminder, 2 days before at 09:00 club time, only to people who have a place. It should say how to drop out. Two days gives time to fill a freed place. Put those in the config as `reminder_days` and `reminder_hour`.

**Q17.** If an organiser changes a trip's start time, should everyone going and waiting be emailed, should the reminder move to the new time, and should a reminder already sent be sent again?

**A.** I haven't thought about that. Your call.

**Q18.** Must trips, signups, waiting lists, sessions, pending reminders and queued emails survive a server restart, with a reminder never sent twice or missed across it?

**A.** Yes. A confirmed sign-up has to survive the server being killed, and each reminder goes out exactly once, even across a restart. A lost sign-up strands someone.

**Q19.** If the server was down or the clock jumped past one or more reminder times, should the missed reminders still be sent, and what if the trip has already started?

**A.** Yes, each reminder still goes out exactly once. I haven't thought about what to do if the trip has already started. Your call.

**Q20.** Can ordinary members see who else is going on a trip (names only), or only counts, with names and phone numbers visible to organisers only?

**A.** A member who has a place sees the others going as first name and initial, like "Mary O." A member without a place sees only how many are going. Phone numbers and full names are for organisers only.

**Q21.** Should members see their own status (going/waiting and waiting position) on each trip in GET /trips, and have a 'my trips' view across trips?

**A.** Yes. A member reading a trip sees their own state under `me`: going, waiting with their own `position`, offered, or none. They're not shown how long the waiting list is or who is on it. I haven't thought about a 'my trips' view. Your call.

**Q22.** Should members be able to view or edit their own name, phone or email, or ask for their data to be deleted through the API, or is that organiser-only?

**A.** I haven't thought about that. Your call.

**Q23.** Should email addresses be unique across members and case-insensitive, and what validation is needed on email, phone, places (>= 0 or >= 1) and starts_at (not in the past)?

**A.** Yes. Every member has their own address, and addresses are compared ignoring case and spaces, so a second member with the same address is refused. I haven't thought about the other validation. Your call.

**Q24.** Is there any limit on how many trips a member can join, whether overlapping trips can be joined freely, or a cutoff before the trip for dropping out?

**A.** I haven't thought about that. Your call.

**Q25.** What should happen if writing an email to the outbox fails (disk full, permissions): should the action still succeed with the email retried, or should the action fail?

**A.** The action still succeeds. A sign-up mustn't be lost because the mail failed. Keep the failed mail, and let organisers list the failures at `GET /mail/failures`.

**Q26.** Is it acceptable for emails to contain only the trip title/time and no other members' personal details?

**A.** I haven't thought about that. Your call.

**Q27.** Is storing data as JSON files under DATA_DIR, unencrypted but with owner-only permissions (login tokens hashed), acceptable, and will the server only ever be a single process on that DATA_DIR?

**A.** That's up to you.

**Q28.** What is the expected scale (about 200 members, how many trips per year) and growth, and should old trips, outbox files, expired tokens and sessions ever be cleaned up?

**A.** About 200 members. I haven't thought about trips per year or cleaning things up. Your call.

**Q29.** Should there be an audit log of who signed up, dropped or changed which trip that organisers can check when members dispute what happened?

**A.** Yes, for things an organiser does on someone's behalf or to a trip. Record who did what and when, and let organisers read it at `GET /log`. When a member says "I never dropped out", someone has to be able to check.

**Q30.** Is there a need for backup or export, e.g. an organiser endpoint to download all members and signups?

**A.** Yes. An organiser can take everything out as one JSON file with `GET /export`, and a new server started with `IMPORT_FILE` loads it. The club must be able to leave.

**Q31.** Do you foresee other trip attributes soon (location, price, difficulty, signup deadline, guests/+1, per-trip waiting-list limits), so the trip record should accept extra fields?

**A.** Guests, yes, already. A member may bring one named guest per trip, sent as `guest_name`, and the guest takes a place. I haven't thought about the other fields. Your call.

**Q32.** Should notification emails be easy to turn on or off or have their wording edited, and might you later want multiple reminders or per-member preferences?

**A.** The wording should be easy to change. Put it in files under `templates/`, one per kind of mail, so the secretary can reword them without touching code. I haven't thought about turning mails off or per-member preferences. Your call.

**Q33.** Do you expect other notification channels later (SMS, push), so that sending should be pluggable?

**A.** How mail is sent should be swappable by a setting, `MAIL_SENDER`, naming a module with `send(message)`. The club will move to a mail service later. I haven't thought about SMS or push. Your call.

**Q34.** Might login later need other methods (passwords, SSO), or is the email link the long-term approach?

**A.** Login should be swappable by a setting. The national association plans one login for all clubs, so `AUTH=header` should trust the `X-Member-Email` header and send no links.

**Q35.** When a member signs up with a guest and only 1 place is free, what should happen: refuse them, put both on the waiting list, or give the member the place without the guest? And when a place opens and the next waiting person needs 2 places (member plus guest), should they be skipped for someone behind who fits, should the queue hold until 2 places are free, or should they be promoted without the guest?

**A.** If they sign up with a guest and only one place is free, I haven't thought about that. Your call. When a place opens and the pair at the front needs two, the person behind who needs one goes ahead, and the pair stays first in line until two places are free. An empty seat is worse than a skipped turn.

**Q36.** Can a member add, change or remove their guest after signing up (for example by signing up again with a different guest_name), and can they remove just the guest while keeping their own place? When a member drops out, does the guest always go too?

**A.** Adding, changing or removing just the guest I haven't thought about. Your call. But yes, when a member drops out the guest always goes too. A guest never holds a place on their own.

**Q37.** Promotion from the waiting list needs no confirmation, so should the 'offered' state be dropped, leaving `me` as only going, waiting (with position) or none?

**A.** No, keep `offered`. In the last 24 hours before a trip a freed place isn't given automatically. Everyone waiting is emailed, and the first to accept with `POST /trips/{id}/accept` gets it. Someone moved up an hour before may never see it, and the seat goes empty.

**Q38.** Which emails should members get? I propose one each for: signup confirmed, put on the waiting list, promoted from the waiting list, dropped out (including when an organiser did it for them), trip cancelled, and trip start time changed (to both going and waiting people), with its own template each. Places reduced and members removed would get no email. Please say yes or no to each, and add or remove any.

**A.** Yes to promoted, yes to dropped out when an organiser did it for them, and yes to cancelled. No to removed members; they get no mail. Signup confirmed, put on the waiting list, your own drop-out, time changed and places reduced I haven't thought about, so your call. Each kind gets its own file under `templates/`.

**Q39.** What is 'club time' for the 09:00 reminder (for example Europe/London, with daylight saving, so it goes out at 09:00 local time even when clocks change)? What defaults should I use for reminder_days and reminder_hour? Which settings (reminder_days, reminder_hour, MAIL_SENDER, AUTH, token lifetimes, rate limit) go in environment variables and which in a config file, and where should that file live?

**A.** Club time is the club's own zone, set once as `timezone` in `DATA_DIR/config.json`, `Europe/London` if absent, so 09:00 means 09:00 local even when the clocks change. Defaults are `reminder_days` 2 and `reminder_hour` 9, and those live in that config file. `MAIL_SENDER` and `AUTH` are environment settings. Token lifetimes and the rate limit, that's up to you.

**Q40.** If the reminder time has already passed when a trip is created or moved, or when someone is promoted from the waiting list, should the reminder go out immediately (if the trip hasn't started), be skipped, or should only the promotion email be sent? When an organiser moves a trip's start time, should the reminder move to the new time, and if one was already sent should another go out for the new time or never twice?

**A.** If someone gets a place after the reminder time has passed, they get the reminder at once, one time. Trips created or moved after the reminder time, and whether the reminder moves with a new start time, I haven't thought about. Your call.

**Q41.** For AUTH=header, the server trusts X-Member-Email. Will it only ever run behind the national association's proxy, which strips that header from outside requests? If so, should I also require a shared secret setting (e.g. AUTH_PROXY_SECRET) from the proxy, or is trusting the header from 127.0.0.1 enough? Should this mode also accept the same Bearer sessions? Should an unknown email (someone who isn't an active member) be refused (403) or created automatically as a member? Should the first organiser still come from ORGANISER_EMAIL in this mode?

**A.** An email that isn't an active member is refused, never created. Only people an organiser has added can get in. The proxy, a shared secret, Bearer sessions in this mode and `ORGANISER_EMAIL`, I haven't thought about. Your call.

**Q42.** Should a cancelled trip refuse sign-ups and drop-outs with a clear message, and should members who were going get no reminder for it?

**A.** I haven't thought about that. Your call.

**Q43.** Can organisers promote or demote other organisers (organiser flag on members)? Should the server refuse to demote, deactivate or delete the last remaining organiser, and should the ORGANISER_EMAIL person be protected from demotion or deletion by other organisers?

**A.** I haven't thought about that. Your call.

**Q44.** Can an organiser sign themselves up as an ordinary member for trips, and do organisers who are going count toward the places like anyone else?

**A.** I haven't thought about that. Your call.

**Q45.** Can an organiser add a new member with the same email as a switched-off member, which would reactivate them, or should that be refused?

**A.** Refused. Every member has their own address, and a switched-off member is still a member on the record. Reactivating someone I haven't thought about. Your call.

**Q46.** If the MAIL_SENDER module's send(message) fails (raises an exception), should I keep the mail for GET /mail/failures and also retry automatically in the background (and how often), or only list it for an organiser to deal with?

**A.** Keep it so it shows in `GET /mail/failures`. Whether to also retry in the background, and how often, I haven't thought about. Your call.

**Q47.** When IMPORT_FILE is given and DATA_DIR already has data, should the import be refused, merged, or overwrite it? Should the import and export format carry a version number for future compatibility, and should an import include sessions, pending reminders, the sent-reminder record and the audit log, or only members, trips and signups?

**A.** The export is everything, including the organiser log and the failed mail, so the club can leave with it whole. What to do when `DATA_DIR` already has data, and version numbers, I haven't thought about. Your call.

**Q48.** Should members be able to read and update their own name and phone (but not email or organiser flag) through the API? Are you happy for me to decide field validation (email format, non-empty name, places as an integer >= 0, starts_at in the future on create)?

**A.** I haven't thought about members editing their own details. Your call. Validation is your call too.

**Q49.** Are you happy with these operational defaults: a limit of 10 failed login-token attempts per hour per client IP (answered with 429, no lockout of the member's account); keeping the audit log (GET /log) and failed-mail list for a fixed period (what length?); and leaving old trips, sessions and outbox files uncleaned since there are only about 200 members?

**A.** I haven't thought about those. Your call.
