# Questions put to the client, and the client's answers

**Q1.** When a member drops out of a full trip and people are waiting, should the first person on the waiting list automatically get the place and be emailed straight away (even if the trip is about to start), or should an organiser decide? Should people who move up the list also be emailed about their new position, or only when they get a place?

**A.** Yes. The first person waiting gets the place automatically and is emailed, because it's fair and it's no work for the organiser. The exception is the last 24 hours (`late_window_hours`). Then nobody is moved; everyone waiting is emailed, and the first to `POST /trips/{id}/accept` gets it, because someone moved up an hour before might never see it. I haven't thought about emailing people when their position changes. Your call.

**Q2.** When an organiser raises a trip's places, should waiting members be promoted automatically in order and emailed? When places are lowered below the number already going, should anyone be removed or moved to the waiting list (e.g. the latest sign-ups), should existing members keep their places, or should the change be refused?

**A.** When places go up, waiting people move up by the normal rules and get an email. When places are cut below the number going, nobody is removed. The trip is over-full and takes no more sign-ups until it's back under, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q3.** Should the waiting list always be served strictly in order, even if a new signup arrives just after a place was freed? If a member drops out and signs up again, do they go to the back of the waiting list or take a free place if one is open?

**A.** Yes, strictly in order. A freed place goes straight to the first person waiting, so a newcomer can't slip in ahead. If a waiting member drops out and signs up again, they go to the back.

**Q4.** How long should a login link stay valid, and should it be single-use? If a member requests a new link while an earlier one is unused, should the earlier link stop working?

**A.** Seven days, and it can be used more than once. Members open mail days late and click twice, and nothing here is worth stealing. I haven't thought about whether a new link should cancel an old one. Your call.

**Q5.** How long should a session last before the member must log in again? Should members be able to log out, and can they be logged in on several devices at once?

**A.** Ninety days logged in. I haven't thought about logging out or several devices. Your call.

**Q6.** If someone requests a login link for an email that isn't a member, should the server still answer 200 and send nothing (to avoid revealing who is a member), or return an error?

**A.** Answer exactly the same, same status and same body, and send nothing. Otherwise anyone could find out who's in the club.

**Q7.** When an organiser cancels a trip, should everyone going or waiting be emailed and pending reminders dropped? Should a cancelled trip still appear in GET /trips (marked cancelled) or be hidden, and to whom? Can a cancelled trip be signed up for or edited afterwards?

**A.** Everyone going or waiting gets an email. The trip stays in the list marked `"cancelled": true`, because a trip that vanishes makes people phone. I haven't thought about the reminders, who sees it, or signing up or editing afterwards. Your call.

**Q8.** When an organiser changes a trip's start time, should everyone going or waiting be emailed and the reminder rescheduled to follow the new time? If only the title changes, should people be emailed?

**A.** I haven't thought about that. Your call.

**Q9.** How long before a trip should reminders be sent (e.g. 24 hours), how many per trip, and is the lead time club-wide or per trip? Should reminders go only to people going or also to the waiting list? If someone signs up inside the lead time, should they get a reminder immediately, or none?

**A.** One reminder, two days before at 09:00 club time, only to people with a place, and it says how to drop out. Two days leaves time to fill a freed place before the last-24-hours rule starts. The days and hour are club-wide in the config, as `reminder_days` and `reminder_hour`. If someone gets a place after the reminder time has passed, they get the reminder at once, one time.

**Q10.** When an organiser deletes a member, should that member be removed from all trips they are going to or waiting for (promoting waiting people and sending emails), have their sessions revoked and future reminders cancelled, and should their data be fully erased or kept for history?

**A.** Switch them off, don't delete them. They can't log in, and their places on future trips are freed and passed on by the usual rules. Past trips still show them, because the club wants its history. They get no mail about it.

**Q11.** Can organisers create other organisers (POST /members with organiser true) or change a member's organiser status later? Is there any restriction on removing or demoting organisers, including the last one or themselves?

**A.** I haven't thought about that. Your call.

**Q12.** Should members be able to see who else is going or waiting (names, phone numbers), or only organisers? Is it right that members see just the counts and their own status?

**A.** Not quite. A member with a place sees the others going as first name and initial, like "Mary O.". A member without a place sees only how many are going. Phone numbers and full names are for organisers only, because phone numbers mustn't get around.

**Q13.** Should past trips (starts_at already passed) refuse signups and dropouts, and should they still be listed in GET /trips (or marked/hidden for non-organisers)?

**A.** Yes, both are refused once it has started. A drop-out after the start gets a plain message saying the trip has started, and they still show as going. Past trips are left out of the list unless asked for.

**Q14.** Should signups close at a deadline before the trip starts (e.g. 24 hours before), or can members sign up until the start?

**A.** Until the start. There's no earlier deadline.

**Q15.** Should there be a cut-off for dropping out (e.g. no dropping out within X hours of the start), or can members drop out any time before the start?

**A.** Any time before the start. Once it has started it's too late.

**Q16.** Can organisers sign other members up or remove them from a trip on their behalf, or is that out of scope for now?

**A.** Yes. An organiser can sign a member up or drop them out by passing `member_id`, and the member is emailed. Some members phone rather than use it.

**Q17.** Do organisers also go on trips themselves, so should they be able to sign up, drop out and be put on waiting lists like any member?

**A.** I haven't thought about that. Your call.

**Q18.** How should signing up twice, dropping out when not signed up, or signing up for an unknown or cancelled trip be answered (error status vs. harmless 200 returning current status)? Can a member sign up to two trips that happen at the same time?

**A.** Signing up twice, or dropping out when not on the trip, just succeeds with a 200 and the current state, including the place in the queue. They click twice, and an error makes them phone. I haven't thought about unknown or cancelled trips, or two trips at the same time. Your call.

**Q19.** If two people try to take the last place at the same moment, is it fine to serialize all changes so there is never overbooking, even if slightly slower?

**A.** Yes. Exactly one gets the last place and the rest wait in the order they arrived. A double-booked seat strands someone.

**Q20.** If the server is stopped, restarted or crashes, must all trips, signups, waiting lists, sessions and pending reminders survive, and must a reminder never be sent twice or missed if its time passed while the server was down?

**A.** Yes. A sign-up that was confirmed must survive the server being killed. Each reminder is sent exactly once, whatever happens with restarts or the clock.

**Q21.** What time zone should times in emails use (e.g. the club's local time rather than UTC)? Should the server accept trip times with non-UTC offsets (such as +02:00) and convert them, or only UTC with a Z?

**A.** The club's own time zone, set once as `timezone` in the config, written as 24-hour HH:MM. Everyone is in one place, so 9:00 must mean 9:00. Accepting other offsets I haven't thought about. Your call.

**Q22.** Should there be limits on places (minimum 1, any maximum), and should a starts_at in the past be rejected when creating a trip?

**A.** I haven't thought about that. Your call.

**Q23.** Should emails be plain text in English with the trip title and time, and is there any wording, club name or signature you want? Should the wording be fixed, or should organisers be able to edit templates later?

**A.** Plain text. Replies go to real people, the trip's contacts in `reply_to`, never a no-reply address. The wording goes in files under `templates/`, one per kind of mail, because the secretary will want to reword them. The club name comes from `club_name` in the config.

**Q24.** Should members be able to view or edit their own profile (name, phone, email), or is that organiser-only?

**A.** I haven't thought about that. Your call.

**Q25.** Is it acceptable that member email addresses are unique and compared case-insensitively, with duplicates refused with a 409?

**A.** Yes. Every member has their own address, compared ignoring case and spaces, and a second member with the same address is refused.

**Q26.** Should phone numbers be required and any format enforced? Do you need extra member details for safety (emergency contact, medical notes, signed waiver) before they can sign up?

**A.** I haven't thought about that. Your call.

**Q27.** How will the first 200 members get into the system: one by one through an organiser, or do you need a bulk import from a spreadsheet?

**A.** I haven't thought about that. Your call.

**Q28.** Should an organiser be able to see a member list (GET /members) with names, emails and phones, even though the contract doesn't list it? I'm assuming not needed for now.

**A.** I haven't thought about that. Your call.

**Q29.** Should organisers be able to export or review who attended past trips, or only see the list for an upcoming trip?

**A.** An organiser can take everything out as one JSON file with `GET /export`, and a new server can start from it with `IMPORT_FILE`. The club must be able to leave.

**Q30.** Are emails sent to organisers about changes (e.g. signups), or only to the affected member?

**A.** I haven't thought about that. Your call.

**Q31.** Should members be able to opt out of some emails, such as reminders, or must everyone always receive every email?

**A.** I haven't thought about that. Your call.

**Q32.** How should abuse be limited, such as repeated login requests for one address or token guessing (e.g. a few requests per hour per address and per IP, and long random tokens)?

**A.** At most three login links per address per hour, counting addresses that aren't members too, and the reply looks the same either way. It stops someone filling a member's inbox. The rest is up to you.

**Q33.** Is it OK that stored data (including phone numbers) and outbox email files are saved unencrypted on disk, readable only by the server's user, with login tokens only in the email (never in the API response) and tokens and sessions stored hashed?

**A.** That's up to you.

**Q34.** What should happen if an email can't be written to the outbox (e.g. disk full): retry later, or just log it and carry on?

**A.** The action still succeeds. The failed mail is kept, and organisers can list failures with `GET /mail/failures`. A sign-up mustn't be lost because the mail is down.

**Q35.** Should an audit or action log (signups, cancellations, organiser changes, deletions, emails sent) be kept for organisers to review, and is it OK to keep it under DATA_DIR?

**A.** Yes, for things an organiser does for someone else or to a trip: who, what and when, readable by organisers at `GET /log`. When a member says "I never dropped out", someone has to be able to check. Where it's kept is up to you.

**Q36.** Should the login link domain stay fixed at https://club.example, or be configurable via an environment variable for real deployment?

**A.** I haven't thought about that. Your call.

**Q37.** Is roughly 200 members and a few dozen trips the expected scale, with simple file-based storage, or should I plan for a later switch to a database? Is there a maximum for places, trips or waiting list length, and should past trips be kept forever or cleaned up?

**A.** About 200 members, yes. Storage is up to you. Limits and clearing out old trips I haven't thought about.

**Q38.** Are there likely future needs I should keep the design open for, such as other notification channels (SMS, push), guests (multiple places per signup), or trip details like location, price or description?

**A.** Guests aren't a future need. A member can bring one named guest now with `guest_name`, and the guest takes a place. How mail is sent must be swappable by the `MAIL_SENDER` setting, because we'll move to a mail service. SMS and trip details I haven't thought about.

**Q39.** Will the club run repeating trips, such as weekly walks, so that organisers need to create a series of trips in one step?

**A.** I haven't thought about that. Your call.

**Q40.** When a member signs up with a guest (guest_name) they need two places. If only one place is free, should I refuse the sign-up, put the member and guest on the waiting list together, or give the member the one place without the guest?

**A.** Put them on the waiting list together as one booking. The guest takes a place, and I'd rather they wait as a pair than be split up without asking.

**Q41.** When the first person waiting has a guest and needs two places but only one is free, should they stay first in line and wait for a second place, or should the next person who fits take it?

**A.** They stay first in line, and the next person who needs only one place takes it. An empty seat is worse than a skipped turn.

**Q42.** Can a member add, change or remove their guest after signing up (keeping their own place), or must they drop out and sign up again? Can the guest be dropped separately from the member?

**A.** They can add a guest after signing up by signing up again with `guest_name`; they don't have to drop out first. I haven't thought about changing or removing the guest, or dropping the guest separately. Your call.

**Q43.** How should the last 24 hours before a trip work? When a place is freed, is the 'places free' email sent to everyone waiting (and again for each later freed place), and does the place stay open to the first accept until the trip starts, with no promotion at all? If a member signs up inside that window and the trip is full, do they join the waiting list as normal, and if a place is free but people are waiting, can a new signup take it directly or must they use accept like everyone else? Should the email contain only instructions and no link or token?

**A.** In the last 24 hours (`late_window_hours`) nobody is moved up. Everyone waiting is emailed, and the first to accept gets it. The offer stays open until the trip starts, and if the place is still empty `empty_place_alert_hours` before the start (6 unless changed), the trip's contacts are emailed. A late sign-up on a full trip joins the waiting list as normal. I haven't thought about whether a newcomer can take a free place directly in that window, about a second mail for each later freed place, or about links in the mail. Your call.

**Q44.** What exactly does POST /trips/{id}/accept do? Does it require the trip to be inside the last 24 hours with a free place and the caller to be on the waiting list, and what should it return if the place has already been taken (an error such as 409, or a 200 with status waiting)?

**A.** It takes a place you've been offered, with `POST /trips/{id}/accept` and `{}`, and answers 200 with `{"status": "going"}`. If the place has already gone, or you weren't offered it, you're refused with a plain message saying the place has gone. If the winner accepts again, that just succeeds.

**Q45.** Should organisers be able to hand out places by hand, for example signing a waiting member up past the queue, or must they always follow the waiting-list order? When an organiser signs up or drops another member, should the log record the organiser's id and the member's email say an organiser did it?

**A.** I haven't thought about organisers handing out places past the queue, or whether the member's email should say an organiser did it. Your call. The log records who did it, what and when at `GET /log`, with `by` and `member` as email addresses rather than ids.

**Q46.** What may each kind of user see on GET /trips/{id}? Should non-organiser members see only first name + initial for those with a place (and counts otherwise), with a waiting member seeing no names, only their own status and queue position (and in which field)? Should places_taken count members plus guests, who may see guest names (I plan organisers only), and should going entries for organisers include guest_name?

**A.** A member with a place sees the others going as first name and initial in `going`, like `{"name": "Mary O."}`. A member without a place sees only how many are going. A member's own state is in `me`: `{"status": "going" | "waiting" | "offered" | "none"}`, with `position` when waiting, and no waiting list or count. `places_taken` counts the guest, so a pair counts 2. Organisers' `going` and `waiting` entries carry `guest_name`. Whether members see guest names I haven't thought about. Your call.

**Q47.** How should member management work? Can organisers promote or demote other organisers (POST /members with organiser true or a later change), and should the system prevent an organiser deactivating themselves or the last remaining organiser? When a member is switched off, should their sessions and unused login links stop working immediately, and should their email stay reserved or be reusable? May members edit their own name and phone, or is profile editing organiser-only (my plan)?

**A.** I haven't thought about promoting or demoting organisers, or protecting the last one. Your call. A switched-off member can't log in at all. Whether their address can be reused, and profile editing, I haven't thought about. Your call.

**Q48.** What are the club's real settings and where do they live (config.json in the repo root or DATA_DIR)? I need timezone (e.g. Europe/London), club_name, reply_to, late_window_hours, reminder_days and reminder_hour, or may I use defaults (Europe/London, 'Walking Club', 24, 2, 9) and placeholders you change before going live? Also, where does a trip's reply_to contact come from: set per trip (e.g. a contacts list in POST /trips) or one club-wide address in the config?

**A.** They live in `DATA_DIR/config.json`, read at start, and every key is optional. Use the defaults: `timezone` Europe/London, `late_window_hours` 24, `reminder_days` 2, `reminder_hour` 9, `guest_limit` 1, `empty_place_alert_hours` 6, `claim_hours` 24, plus `club_name` and `club_contact`. Placeholders are fine. Replies go to the trip's `contacts`, a list of organiser ids that starts as whoever made the trip and is changed with `PATCH /trips/{id}`. If none are left, replies go to `club_contact`.

**Q49.** Should the organiser list of past trips show who actually went so the club can check attendance, or is the going list on each past trip enough? For GET /trips, what query parameter should show past trips (e.g. ?include_past=true), and should past cancelled trips be hidden by default?

**A.** I haven't thought about attendance beyond the going list. Your call. Past trips are left out of `GET /trips` unless asked for. The parameter name, and how to treat past cancelled trips, are your call.

**Q50.** How should trip times be handled? When a trip's start time is moved, should I reschedule the reminder and send a 'trip changed' email to everyone going or waiting, and if the new time makes the reminder time already past, send the reminder at once to people going who haven't had one? Should the server reject non-UTC offsets and times without a Z with a 400, or accept offsets and convert to UTC (my plan)?

**A.** I haven't thought about what happens when a trip's time is moved. Your call. Accepting other offsets I haven't thought about either; your plan is your call.

**Q51.** How should mail sending be configured and handled on failure? What is MAIL_SENDER's expected value (a built-in name such as outbox, or a Python module path providing send(to, subject, body, reply_to)) and its default? If sending fails (outbox unwritable), should I retry failed mails automatically every few minutes or only list them at GET /mail/failures for an organiser to deal with?

**A.** Not quite. `MAIL_SENDER` is an environment setting naming an importable Python module with `send(message)`. `message` is the same dict that would have been written to the outbox. Without it, mail goes to the outbox. Failed mail is kept and listed at `GET /mail/failures`. I haven't thought about automatic retries. Your call.

**Q52.** Who may see GET /log and GET /mail/failures (all organisers?), what should they return (JSON lists with fields such as time, actor, action, target), and do they need paging or filters? I plan to keep member emails and phones out of the log and use member ids only.

**A.** Organisers, any of them. `GET /log` returns 200 `{"log": [{"at", "by", "action", "member", "trip_id"}]}`, and `by` and `member` are email addresses, not ids, so someone can check who did what. `GET /mail/failures` returns 200 `{"failures": [ ... ]}`. Paging and filters I haven't thought about. Your call.

**Q53.** For login and abuse protection: is it fine that a new login link does not cancel earlier unused ones (all valid 7 days), and that sessions work on several devices with logout ending only the current session? Should login rate limiting also apply per IP beyond three per address per hour, and should wrong or expired tokens at POST /login be limited too? Should the login link base URL be configurable (e.g. LOGIN_URL_BASE, defaulting to https://club.example)? May I cap request body size (e.g. 64 KB) and field lengths and reject oversized input with a 4xx?

**A.** A new link cancelling old ones, sessions on several devices and logout are your call. The limit I care about is three links per address per hour; per-IP limits and limits on bad tokens are up to you. A configurable link address and size caps I haven't thought about. Your call.

**Q54.** What format should GET /export use and what should IMPORT_FILE restore (members, trips, signups, waiting lists, log)? Should sessions and login tokens be left out so everyone must request a fresh link (my plan), and should IMPORT_FILE apply only when DATA_DIR is empty (first start) and be ignored on later starts?

**A.** One JSON document from `GET /export` with everything: members, trips, places, waiting order, the organiser log and the failed mail. A server started with `IMPORT_FILE` and an empty `DATA_DIR` loads it and comes back the same. Leaving out sessions and links, and ignoring the file on later starts, I haven't thought about. Your call.
