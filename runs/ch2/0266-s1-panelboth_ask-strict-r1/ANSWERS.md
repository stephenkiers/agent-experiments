# Questions put to the client, and the client's answers

**Q1.** When a going member drops out of a full trip and people are waiting, should the first waiting person automatically get the place and an email, or should they have to confirm it (within some time), or an organiser approve it?

**A.** Automatically. The first person waiting gets the place at once and is emailed. It's fair and it's no work for the organiser.

**Q2.** If an organiser increases a trip's places, should waiting people be promoted automatically in order and emailed?

**A.** Yes. They move up by the normal rules, in order, and each one is emailed.

**Q3.** If an organiser reduces a trip's places below the number already going, should the change be refused, or should the latest sign-ups be moved to the waiting list (with emails)?

**A.** Neither. Nobody is removed. The trip is just over-full and takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q4.** How long before a trip should the reminder be sent (e.g. 24 or 48 hours), is that the same for every trip or might organisers set it per trip, and should it go only to people going or also to those waiting?

**A.** Two days before, at 09:00 club time. That leaves time to fill a freed place before the last 24 hours. It's one club-wide setting, not per trip: `reminder_days` and `reminder_hour` in `config.json`. It goes only to people with a place, and it tells them how to drop out.

**Q5.** If someone signs up, or a trip is created or rescheduled, when the trip is already inside the reminder window (or the clock jumps past several reminder times), should a reminder be sent immediately (once only) or not at all?

**A.** If someone gets a place after the reminder time has passed, send them the reminder at once, one time. If the clock jumps, each reminder still goes out exactly once. I haven't thought about rescheduling. Your call.

**Q6.** When a trip is cancelled, should everyone going or waiting be emailed, and should further signups be refused?

**A.** Yes, everyone signed up or waiting gets an email. The trip stays in the list marked `"cancelled": true`, because a trip that vanishes makes people phone. I haven't thought about refusing sign-ups after that. Your call.

**Q7.** If an organiser changes a trip's start time or title, should going and waiting members be emailed, and should pending reminders move to the new time?

**A.** I haven't thought about that. Your call.

**Q8.** When an organiser removes a member, should their trip signups and waiting positions be removed (freeing places and promoting waiting people), their sessions and login links stop working immediately, and their personal data be erased, or should a record be kept?

**A.** Switch them off, don't delete them. They can't log in any more. Their places on future trips are freed and passed on, and past trips still show them, because the club wants its trip history.

**Q9.** How long should a login link stay valid and should it be single-use? How long should a session last before the member must log in again, and should these lifetimes be configurable?

**A.** A link works for 7 days and can be used more than once. Staying logged in lasts 90 days. Members open mail days late and click twice, and nothing here is worth stealing. I haven't thought about making those configurable. Your call.

**Q10.** If an email that is not a member asks for a login link, should the server reply 200 with the same response and send nothing (so membership can't be guessed), or report that the address is unknown?

**A.** Same reply, same status and body, and send nothing. Otherwise anyone can find out who's in the club.

**Q11.** Can members sign up for trips that have already started or been cancelled, or drop out after the trip has started? Should these be refused, and is there a cutoff before the start for signing up or dropping out (e.g. a late-dropout rule)?

**A.** Signing up after the start is refused. Dropping out after the start is refused too, with a plain message saying the trip has started, and they stay listed as going. I haven't thought about cancelled trips or a cutoff before the start. Your call.

**Q12.** Should cancelled and past trips appear in GET /trips (e.g. cancelled ones marked as cancelled), or only upcoming active ones? Should the list be filterable or paginated, and should members be able to see which trips they are on?

**A.** Cancelled trips stay in the list, marked `cancelled: true`. Trips are listed soonest first, and past ones are left out unless asked for. On any trip a member sees their own state under `me`. I haven't thought about filtering or paging. Your call.

**Q13.** Can organisers create other organisers (organiser true on POST /members) and demote or remove them, including themselves? Should the last organiser be protected from removal, can an organiser also sign up for trips as a member, and should any roles beyond member and organiser be anticipated?

**A.** I haven't thought about that. Your call.

**Q14.** Can members see who else is going on a trip (names and phones), or only organisers, or only the count of places taken?

**A.** A member who has a place sees the others going as first name and initial, like `{"name": "Mary O."}`. A member without a place sees only how many are going. Phone numbers and full names are for organisers only, so phone numbers don't get around.

**Q15.** Should members see their own status on a trip (going, waiting, waiting position), and should the position update when people ahead drop out?

**A.** Yes. A member sees their own state under `me`: going, waiting with their `position`, offered, or none. They aren't shown how long the waiting list is or who's on it. Organisers see all of it.

**Q16.** If a member signs up twice for the same trip, or drops out of a trip they are not signed up for, should that be a 4xx error or an idempotent 200 returning their current status?

**A.** A 200 with their current state, same as the first time, including waiting position. They click twice, and an error makes them phone.

**Q17.** Should a member who drops out be allowed to sign up again, and if so do they go to the back of the waiting list?

**A.** Yes, they can, and they go to the back.

**Q18.** Should email addresses be case-insensitive and unique across members, and what should happen on a duplicate POST /members?

**A.** Yes. Compare addresses ignoring case and spaces. A second member with the same address is refused with a plain message, because every member has their own address.

**Q19.** Should login requests be rate-limited per email address or per hour (e.g. about 5 per hour) to prevent mail-bombing, and what should happen when the limit is exceeded?

**A.** Three per email address per hour, not five. Requests for addresses that aren't members count too. Past that, no mail is sent, but the reply looks exactly the same.

**Q20.** If the server crashes or restarts, must all trips, signups, waiting lists, sessions, login tokens and pending reminders survive, and must a reminder never be sent twice or missed afterwards?

**A.** Yes. A sign-up that was confirmed must survive the server being killed, because a lost sign-up strands someone. Each reminder goes out exactly once, restart or not.

**Q21.** What validation is needed when creating or editing a trip: minimum or maximum places (e.g. at least 1), and must the start time be in the future?

**A.** I haven't thought about that. Your call.

**Q22.** Can organisers sign a member up for a trip or remove them from one on their behalf?

**A.** Yes, both. Some members phone. The organiser passes `member_id` in the body (and `guest_name` if wanted), and the member is emailed. A member can't do it for someone else.

**Q23.** Should members get a confirmation email when they sign up or join the waiting list, and an email when their waiting position changes?

**A.** I haven't thought about that. Your call.

**Q24.** Should anyone other than the member concerned receive emails, for example organisers being told about signups or dropouts, or is the attendee list enough?

**A.** I haven't thought about that. Your call.

**Q25.** If sending an email fails (e.g. the outbox folder is unwritable), should the signup still succeed and the email be retried later?

**A.** The sign-up still succeeds. It mustn't be lost because the mail is down. The failed mail is kept, and organisers can list failures at `GET /mail/failures`. I haven't thought about retrying. Your call.

**Q26.** Is 200 members and a single server process handling requests one at a time a safe expectation, including peaks such as when a popular trip opens? Could this grow to multiple clubs or higher load, which would affect how data is stored?

**A.** About 200 members is right. How it handles the load is up to you.

**Q27.** Is it fine for the server to bind only to 127.0.0.1, with TLS and the public https://club.example hostname handled by a proxy in front?

**A.** That's up to you.

**Q28.** Should members be able to see or change their own profile data, or only organisers?

**A.** I haven't thought about that. Your call.

**Q29.** How long should data about deleted members, past trips and outbox emails be kept, and should outbox files ever be cleaned up (e.g. keep trips and emails indefinitely except personal details on member deletion)?

**A.** I haven't thought about that. Your call.

**Q30.** Do you expect to add more member or trip fields later (such as meeting point, difficulty, cost or emergency contact), and should the API accept and return unknown extra fields?

**A.** I haven't thought about that. Your call.

**Q31.** Is the waiting-list rule strictly first-come-first-served, or might you later want priority for certain members, limits per member, or a cap on waiting list length?

**A.** First come, first served. That's how it should be, and plain to see. I haven't thought about priorities or caps. Your call.

**Q32.** Might the set of emailed events grow, such as new notification types or other channels like SMS?

**A.** I haven't thought about that. Your call.

**Q33.** Should email text be easily editable by non-developers (templates in files under DATA_DIR), or is keeping it in code fine?

**A.** Yes, editable without touching code, because the secretary will want to reword them. But put them in a `templates/` folder beside `server.py`, one file per kind of mail, not under DATA_DIR.

**Q34.** Should organisers be able to see or export full signup history, or is only the current going and waiting state needed?

**A.** An organiser can take everything out as one JSON file with `GET /export`, and a new server can start from it using `IMPORT_FILE`. The club must be able to leave.

**Q35.** Do you want a log of the server's actions (emails sent, signups, errors) kept under DATA_DIR, and how much history should be retained?

**A.** I haven't thought about that. Your call.

**Q36.** Can an organiser make another member an organiser or demote one (via PATCH /members/{id}), and may an organiser deactivate themselves? Should the last active organiser, including the first one from ORGANISER_EMAIL, be protected from removal or demotion so the club can never be locked out? I plan to allow promoting and to refuse removing or demoting the last active organiser.

**A.** I haven't thought about that. Your call.

**Q37.** When someone on the waiting list is promoted into a place, what should the email say? Should members also get a confirmation email when they sign up or join the waiting list? I plan a short email for each, and the promotion email says clearly 'you now have a place' and how to drop out.

**A.** I haven't thought about the wording or about confirmation emails. Your call.

**Q38.** Q1 says promotion from the waiting list is automatic with no confirmation, yet Q15 mentions an 'offered' state. Should 'offered' ever occur, or can I drop it and use only going, waiting and none?

**A.** Don't drop it. Moving up is automatic until the last 24 hours before a trip. Inside that window a freed place isn't given to anyone: everyone waiting is emailed and the first to accept gets it, with `POST /trips/{id}/accept`. Someone moved up an hour before may never see it, and the seat goes empty.

**Q39.** If an organiser changes a trip's time or title, should going and waiting members be emailed? Should the reminder move to the new time, and if a reminder was already sent, should it be sent again for the new time or only once per person per trip? Should reminders for trips that have been cancelled or have already started, including after the server was down for days, be skipped rather than sent late? I plan to email members, move the reminder, send it right away once if the new time has already passed but the trip has not started, and skip it otherwise.

**A.** I haven't thought about that. Your call.

**Q40.** What is 'club time' for the 09:00 reminder: a fixed timezone (e.g. Europe/London with daylight saving) or UTC? Should it be a `timezone` setting in config.json? Where should config.json live (beside server.py?), and if it is missing or invalid should the server fall back to defaults (2 days, 09:00) with a logged warning rather than refusing to start?

**A.** The club's own time zone, set once, used in everything sent and shown, so '9:00' means 9:00. It's `timezone` in `DATA_DIR/config.json`, an IANA name, `Europe/London` if absent, and any key that's left out takes its default. A broken config or an unknown time zone must not fall back quietly: the server prints one plain line and exits with a non-zero status.

**Q41.** When a member is switched off, should their name and phone stay visible to organisers on past trips (as you said history is kept), and be hidden from other members' going lists? Should they be unable to log in and stop receiving email, and may their email be reused by a new member later? I plan to keep their details for organisers only.

**A.** Past trips still show them, because the club wants its trip history, and they can't log in any more. I haven't thought about the rest. Your call.

**Q42.** Should the login email be the only secret, with the login link token a long random value stored hashed on disk? May I limit failed POST /login attempts per client (rolling hour window, count surviving a restart) to slow down guessing? I plan to do all of this.

**A.** How you store the token is up to you. I haven't thought about limiting failed logins. Your call.

**Q43.** Should failed emails be retried automatically (e.g. every 5 minutes until sent), and also be listed at GET /mail/failures for an organiser until sent, or only listed for an organiser to deal with?

**A.** The failed mail is kept and organisers can list it at `GET /mail/failures`. I haven't thought about retrying. Your call.

**Q44.** After a trip is cancelled, should sign-ups be refused with a plain message and dropping out still return 200? Should a trip need at least 1 place (whole number) and a start time in the future when created, with editing places to 0 refused? I plan to do all of this.

**A.** I haven't thought about that. Your call.

**Q45.** When an organiser signs someone up for a full trip, should that person go on the waiting list like anyone else, or should the organiser be able to force a place? I plan the waiting list like anyone else.

**A.** The waiting list, like anyone else. First come, first served.

**Q46.** Does GET /export (every member's email, phone and full signup history) require an organiser session, and should it omit login tokens and session secrets so an imported server makes everyone request a fresh login link? I plan to omit them.

**A.** Yes, `GET /export` is for organisers only. I haven't thought about leaving out the login tokens. Your call.

**Q47.** What is `guest_name` for: does a guest take a place of their own, and should it show in the going list? I plan one place for the member plus a label shown only to organisers; tell me if guests need extra places.

**A.** No, the guest takes a place of their own. A member can bring one named guest per trip, so a booking with `guest_name` counts 2 in `places_taken`. In an organiser's `going` and `waiting` lists the entry carries `guest_name`.

**Q48.** Should members be able to see their own name, email and phone, for example via a read-only GET /me, with only organisers able to change member details?

**A.** I haven't thought about that. Your call.

**Q49.** Storage and housekeeping: is it fine to store data as files under DATA_DIR written atomically (write then rename), with a daily snapshot copy there for the volunteer to back up? Is it fine to keep outbox files, trips and history indefinitely with no automatic cleanup for about 200 members, while silently purging expired login tokens and sessions? May I write a rotated log file (signups, emails, errors, no login tokens) under DATA_DIR/logs, kept about 90 days?

**A.** How you store it is up to you. I haven't thought about cleanup or a log file. Your call.

**Q50.** Startup rules: if IMPORT_FILE is set but DATA_DIR already holds data, should the server refuse to start, ignore the import, or overwrite? If the import file is malformed, should it refuse to start with a clear message? If ORGANISER_EMAIL is not set and no organiser exists yet, should it refuse to start with a clear error?

**A.** A bad `IMPORT_FILE` means refuse to start: print one plain line and exit non-zero. I haven't thought about an import into a `DATA_DIR` that already has data, or about a missing `ORGANISER_EMAIL`. Your call.

**Q51.** When the club or its volunteers change (a new secretary, a handover, or the club moving to another host or provider), who needs to be able to run and administer the server, and what must a successor be able to do without you (restore from backup or an export, change the time zone, reword templates, add an organiser, rotate secrets)?

**A.** The club must be able to leave: an organiser can take everything out as one JSON file with `GET /export`, and a new server can start from that file using `IMPORT_FILE`. Ask me about specifics.

**Q52.** If the screens built on top of this API are later replaced or a second client appears (a mobile app, a website on another domain, or another club's system), what must stay stable: should the API be versioned, should responses be allowed to gain new fields without breaking clients, and do browser clients on other origins need CORS?

**A.** I haven't thought about that. Your call.

**Q53.** If the club grows well beyond 200 members, or a second club or group wants to use the same service, should one server be able to hold several clubs with separate members, organisers, time zones and templates, or is one club per installation always the rule?

**A.** I haven't thought about that. Your call.

**Q54.** Might the club later want emails sent through a real mail service (SMTP or a provider) or other channels such as SMS or WhatsApp, and if so, should the outbox folder remain as a record, or should I design so that a separate sender can be plugged in without changing the sign-up logic?

**A.** Yes, the club will move to a mail service later, so how mail is sent has to be swappable by a setting with no change to the rest. `MAIL_SENDER` names a Python module with `send(message)`, and the default writes to the outbox. I haven't thought about SMS or WhatsApp. Your call.

**Q55.** Might members later sign themselves up (self-registration or a joining request that an organiser approves), pay for trips, or log in another way (for example a password or single sign-on), and should the member record and login design leave room for that?

**A.** No self-registration: only people an organiser has added can log in or sign up, because open sign-up invites strangers on to trips. I haven't thought about payment. Your call. For logging in another way, yes: the national association plans one login for all clubs, so how a member is identified is swappable by a setting, and `AUTH=header` trusts the `X-Member-Email` header and sends no links.

**Q56.** If a member asks the club to delete their personal data (a privacy request), or if the club must show what data it holds, what must be possible: should a deactivated member's name, email and phone be erasable while keeping their trip history as anonymous entries, and should members be able to download their own data?

**A.** I haven't thought about that. Your call.

**Q57.** Might the club want to see reports or connect other tools in future (attendance per member, trips per year, a calendar feed members can subscribe to, or a webhook when sign-ups change), and should the export format be documented and stable for that?

**A.** I haven't thought about that. Your call.

**Q58.** If the export and IMPORT_FILE are the way to leave or move, must an export taken from this version still import cleanly into a future version of the server (with a version number in the file), and should it include everything needed for a complete move, such as templates, config.json settings, sent and failed mail, and the history of who dropped out and when?

**A.** The export has to be everything, and that includes the organiser log and the failed mail, so a new server started from it has the same trips, members, places and waiting order. I haven't thought about version numbers, or about putting templates and config in it. Your call.

# The plan a developer sent the client, and what the client said

**1.** 1. A trip that is cancelled refuses new sign-ups with a plain message saying it is cancelled. Dropping out of it still answers 200, and accepting an offered place on it is refused.

**Client:** Fine.

**2.** 2. When an organiser changes a trip's title or start time, everyone going and everyone waiting gets an email saying what changed.

**Client:** Fine.

**3.** 3. Each person gets at most one reminder per trip. If the start time moves later before the reminder has gone, the reminder moves with it. If it has already gone, nobody gets a second one.

**Client:** Fine.

**4.** 4. If a trip is moved to a time that is already inside the reminder window but it hasn't started, the people going get the reminder at once, one time.

**Client:** Fine.

**5.** 5. A reminder is never sent for a trip that is cancelled or has already started, even if the server was down and is catching up.

**Client:** Fine.

**6.** 6. A trip needs a title, a whole number of places that is at least 1, and a start time in the future when it is created. Anything else is refused with a plain message.

**Client:** Fine.

**7.** 7. Editing a trip so the start time is in the past, or the places are 0 or not a whole number, is refused. Reducing places below the number going is allowed, as you said.

**Client:** Fine.

**8.** 8. Editing a trip that has already started or been cancelled is refused with a plain message.

**Client:** Fine.

**9.** 9. On an over-full trip, new sign-ups are refused with a plain message, and drop-outs don't promote anyone until the number going is below the places again.

**Client:** Not refused. On an over-full trip a new sign-up joins the waiting list like on any full trip. You're right that drop-outs move nobody up until it's below the places.

**10.** 10. A booking with a guest needs two places. If only one place is free, the whole booking waits, and it isn't split.

**Client:** Not quite. If one place is free and only member-plus-guest bookings are waiting, offer it to them in waiting order, one at a time, and each may take it without the guest. Each has `claim_hours` (24 unless changed) to claim it, and nobody else can take it while the offer is held. Inside the last 24 hours it's first to accept instead.

**11.** 11. The first waiting booking is never jumped. If it needs two places and only one is free, the people behind it keep waiting too.

**Client:** No. If one place frees and a pair is first in line, the single behind them gets it, and the pair stays first. An empty seat is worse than a skipped turn.

**12.** 12. A member can bring one guest. A second guest, or a guest name on a booking that already exists, changes nothing and just returns their current state.

**Client:** A second guest is refused, with a plain message. Adding a guest to an existing booking is a second `POST /trips/{id}/signup` with `guest_name`. It's refused with a plain message if the trip is full, because a guest never waits alone.

**13.** 13. Dropping out removes the member and their guest together.

**Client:** Fine.

**14.** 14. A blank guest_name counts as no guest.

**Client:** Fine.

**15.** 15. Inside the last 24 hours, someone who signs up when a place is free gets it only if nobody is waiting. Otherwise they go to the back of the waiting list.

**Client:** Fine.

**16.** 16. Inside the last 24 hours, when a place is freed, everyone waiting is emailed and sees `offered` under `me`. The first to accept gets the place, and the others stay waiting in their order.

**Client:** Fine.

**17.** 17. Accepting is refused with a plain message if the place has already gone, if the person isn't waiting, or if the trip has started.

**Client:** Mostly, but a repeat accept by the person who won the place succeeds with 200 `{"status": "going"}`. Everyone else is told plainly that the place has gone.

**18.** 18. Once the trip starts, nothing is promoted or offered any more.

**Client:** Fine.

**19.** 19. When an organiser adds places inside the last 24 hours, the waiting people are emailed an offer, the same as when someone drops out.

**Client:** Fine.

**20.** 20. A member gets an email when they get a place, when they join the waiting list, and when they drop out. The waiting email says their position.

**Client:** Fine.

**21.** 21. A person moving up the waiting list because someone ahead dropped out gets no email unless they get the place. Their position is just shown correctly next time they look.

**Client:** Fine.

**22.** 22. The promotion email says clearly 'you now have a place' and how to drop out.

**Client:** Fine.

**23.** 23. When an organiser signs someone up or removes them, that member is emailed and the email says an organiser did it.

**Client:** Fine.

**24.** 24. Organisers are not emailed about sign-ups or drop-outs. They look at the lists.

**Client:** Fine.

**25.** 25. Organisers cannot sign up or remove a member who is switched off.

**Client:** Fine.

**26.** 26. Someone switched off gets no more email. They are taken off every future trip's places and waiting list, with no email to them, and the freed places are passed on by the usual rules.

**Client:** Fine.

**27.** 27. A switched-off member's email address stays taken, so a new member can't be added with it.

**Client:** Fine.

**28.** 28. A switched-off member shows to organisers on past trips with their full details, and doesn't show in other members' going lists on those trips.

**Client:** Fine.

**29.** 29. Switching someone off ends their sessions and login links immediately. Their history is kept and nothing is erased.

**Client:** Fine.

**30.** 30. An organiser can make a member an organiser, or take that away, by changing the member. They can also change a member's name, phone and email.

**Client:** Fine.

**31.** 31. The last active organiser can't be switched off or have organiser taken away, whoever asks, including that organiser themselves. It is refused with a plain message.

**Client:** Fine.

**32.** 32. An organiser can sign up for trips like any member.

**Client:** Fine.

**33.** 33. A member can see their own name, email and phone, read-only, at `GET /me`. Only organisers can change them.

**Client:** Fine.

**34.** 34. A login link that is wrong, expired or for a switched-off member gets a 401 with the same plain message in every case.

**Client:** Fine.

**35.** 35. Logging in again doesn't end earlier sessions. Members stay logged in on their phone and their laptop.

**Client:** Fine.

**36.** 36. After 10 failed login attempts from one client in an hour, further attempts are refused with 429 and a plain message. The count survives a restart.

**Client:** Fine.

**37.** 37. Login tokens are stored only as hashes on disk.

**Client:** Fine.

**38.** 38. Replies to refused calls use these statuses: 400 for bad or missing details, 401 for no or bad login, 403 for a member doing an organiser's job, 404 for something that doesn't exist, and 409 for a clash such as a duplicate email or a trip that has started. Every reply has a plain `error` message.

**Client:** Call the field `message`, not `error`. It should be a full plain sentence a member could read, because the screens will show it as it is.

**39.** 39. A member asking for a trip or member that doesn't exist, or someone else's data, gets 404 or 403 and never any details.

**Client:** Fine.

**40.** 40. Past means the trip has started. `GET /trips` leaves past trips out unless the call asks for them with `include_past=true`. Trips with the same start time are listed by id.

**Client:** Fine.

**41.** 41. Extra fields in a request that this service doesn't know are ignored and not stored.

**Client:** Fine.

**42.** 42. Mail that failed to send is retried automatically every 5 minutes until it goes. It is listed at `GET /mail/failures` until then, and the sign-up it belongs to is never undone.

**Client:** Fine.

**43.** 43. Every email shows times in the club's time zone, and templates can use the name, trip title, trip time and how to drop out.

**Client:** Fine.

**44.** 44. If a template file is missing or broken, the server prints one plain line and exits with a non-zero status. It doesn't send half-written mail.

**Client:** Fine.

**45.** 45. Only one change is handled at a time, so two people grabbing the last place can't both get it.

**Client:** Fine.

**46.** 46. If `IMPORT_FILE` is set and `DATA_DIR` already holds data, the server prints one plain line and exits non-zero. It never overwrites.

**Client:** Fine.

**47.** 47. If there is no organiser yet and `ORGANISER_EMAIL` is missing, the server prints one plain line and exits non-zero.

**Client:** Fine.

**48.** 48. When starting from an import, the export's organisers are kept as they are, and `ORGANISER_EMAIL` is only added if there is no organiser.

**Client:** Fine.

**49.** 49. The export leaves out login links and sessions, so everyone asks for a fresh link after a move. It carries a version number.

**Client:** Fine.

**50.** 50. The export holds members, trips, who is going and the waiting order, who dropped out and when, the organiser log and the failed mail. It doesn't hold templates or config.json, which stay with the server.

**Client:** Fine.

**51.** 51. An export from this version imports cleanly into a later one, and a file with a newer version number than the server knows is refused to start with a plain line.

**Client:** Fine.

**52.** 52. Everything is saved to disk before the reply is sent, written to a temporary file and then renamed. A daily copy is kept under `DATA_DIR/backups`.

**Client:** Fine.

**53.** 53. Sent mail, trips and history are kept indefinitely. Expired login links and sessions are quietly cleared out.

**Client:** Fine.

**54.** 54. A log of sign-ups, emails and errors, with no login tokens, is kept under `DATA_DIR/logs` for about 90 days.

**Client:** Fine.

**55.** 55. With `AUTH=header`, a call whose `X-Member-Email` isn't an active member gets 401, and the login calls are not available.

**Client:** Fine.

**56.** 56. The server answers only on 127.0.0.1 and sets no cross-origin headers. The proxy in front deals with https and the public address.

**Client:** Fine.

**57.** 57. Reminders and offers to a booking with a guest go to the member only, as one email.

**Client:** Fine.

**58.** 58. If `MAIL_SENDER` names a module that can't be loaded, the server prints one plain line and exits non-zero.

**Client:** Fine.

**59.** 59. Changing the `places` of a trip with waiting people promotes them in order, until the places are full or the next booking doesn't fit. Each person who moves up is emailed.

**Client:** Don't stop when the next booking doesn't fit. Skip over it and give the place to the next booking that does fit. The pair keeps its place at the front.

**60.** 60. The organiser's `going` and `waiting` lists show the members' full names and phones, with `guest_name` on a booking that has a guest.

**Client:** Fine.

# The names a developer sent the client, and what the client said

**1.** SETTING PORT: environment variable, required, no default; if it is missing or not a whole number the server prints one plain line and exits non-zero.

**Client:** Fine.

**2.** SETTING DATA_DIR: environment variable, required, no default; if it is missing the server prints one plain line and exits non-zero.

**Client:** Fine.

**3.** SETTING AUTH: environment variable, values `link` or `header`, default `link`; any other value makes the server print one plain line and exit non-zero.

**Client:** Fine.

**4.** SETTING MAIL_SENDER: environment variable, a Python module name that provides `send(message)`, default unset, which means the built-in writer to DATA_DIR/outbox/; `message` is a dict with `to`, `subject`, `body`, `kind`; if `send` raises an exception the mail counts as failed.

**Client:** The `message` passed to `send` should be exactly the dict that would have been written to the outbox, so it has to carry `reply_to` as well. Replies must reach a person.

**5.** SETTING IMPORT_FILE: environment variable, path to an export file, default unset.

**Client:** Fine.

**6.** SETTING claim_hours: key in DATA_DIR/config.json (same file as timezone, reminder_days, reminder_hour), whole number of at least 1, default 24; it is how long a held single-place offer to a member-plus-guest booking lasts.

**Client:** Fine.

**7.** SETTING config.json validation: reminder_days is a whole number of 0 or more, reminder_hour is a whole number from 0 to 23, claim_hours is a whole number of 1 or more; a value of the wrong type or range makes the server print one plain line and exit non-zero, and unknown keys are ignored.

**Client:** Fine.

**8.** FIXED VALUES, not settings: login link lifetime is 7 days, session lifetime is 90 days, the offer window is the last 24 hours before a trip starts, failed mail is retried every 5 minutes, and login requests are limited to 3 per email address per hour; none of these has an environment variable or config key.

**Client:** The last-hours window shouldn't be fixed. It's `late_window_hours` in `config.json`, 24 unless changed, because the numbers will be argued about at the next committee meeting.

**9.** FAILED LOGIN LIMIT: a client is identified by the first address in the `X-Forwarded-For` header if present, otherwise by the socket address; the 10-failures-per-hour count is kept per client and is saved to disk.

**Client:** Fine.

**10.** MAIL KINDS besides `login` and `reminder`: `placed` (you now have a place, including after promotion), `waiting` (joined the waiting list, with position), `dropped` (you dropped out), `offer` (a place is free, accept it), `cancelled` (trip cancelled), `changed` (title or start time changed), `placed_by_organiser`, `removed_by_organiser`.

**Client:** Fine.

**11.** TEMPLATES: folder `templates/` beside server.py, one file per mail kind named `<kind>.txt` (login.txt, reminder.txt, placed.txt, waiting.txt, dropped.txt, offer.txt, cancelled.txt, changed.txt, placed_by_organiser.txt, removed_by_organiser.txt); the first line is `Subject: <text>`, then a blank line, then the body.

**Client:** Fine.

**12.** TEMPLATE PLACEHOLDERS: written as `{name}`; available are `{name}`, `{title}`, `{starts_at}` (shown in the club time zone), `{dropout_instructions}`, `{position}` (waiting.txt and offer.txt only), `{changes}` (changed.txt only) and `{login_link}` (login.txt only); an unknown placeholder counts as a broken template.

**Client:** Fine.

**13.** STORAGE: all state is in the single file DATA_DIR/data.json, written to a temporary file and renamed; a daily copy goes to DATA_DIR/backups/data-YYYY-MM-DD.json; logs go to DATA_DIR/logs/server-YYYY-MM-DD.log and files older than 90 days are deleted.

**Client:** Fine.

**14.** ENDPOINT PATCH /members/{id}: organiser only; body has any of `name`, `phone`, `email`, `organiser`; replies 200 with the member as described for GET /members; refused with 409 if it would remove organiser from the last active organiser or duplicate an email.

**Client:** Fine.

**15.** ENDPOINT GET /members: organiser only; replies 200 `{"members": [ ... ]}` ordered by id, each `{"id", "email", "name", "phone", "organiser", "active"}`, including switched-off members with `active` false.

**Client:** Fine.

**16.** ENDPOINT GET /me: any logged-in member, replies 200 `{"id", "email", "name", "phone", "organiser"}`.

**Client:** Fine.

**17.** POST /members: `email`, `name` and `phone` must be non-empty strings, `organiser` defaults to false if left out, and the reply is 201 `{"id": <whole number>}`; ids of members and trips are whole numbers.

**Client:** Fine.

**18.** DELETE /members/{id}: organiser only; replies 200 `{}` and the member stays in GET /members and in the export with `active` false; deleting an already switched-off member also replies 200 `{}`.

**Client:** Fine.

**19.** GET /trips/{id}/... bodies: replies that carry no data (PATCH /trips/{id}, POST /trips/{id}/cancel, DELETE /members/{id}, POST /trips/{id}/dropout) answer 200 `{}`; PATCH /trips/{id} answers 200 `{}` and not the trip.

**Client:** Fine.

**20.** EVERY TRIP now has `cancelled` (true or false, always present) in addition to `id`, `title`, `starts_at`, `places`, `places_taken`; `starts_at` is returned as UTC ISO 8601 with a trailing Z, like `2027-05-01T08:00:00Z`.

**Client:** Trip times should be in the club's own time zone, the `timezone` in `config.json`, not UTC. Everyone is in one place, and "9:00" must mean 9:00.

**21.** TRIP VALIDATION: `title` is a non-empty string of at most 200 characters, `places` is a whole number from 1 to 500 (not a boolean, not a string), `starts_at` is ISO 8601 UTC with the trailing Z; refusals are 400 with a `message`.

**Client:** Fine.

**22.** TRIP FIELD `me`: on every trip returned to a member (and to an organiser) there is `me`, shaped `{"status": "going" | "waiting" | "offered" | "none", "position": <whole number, only present for waiting and offered>, "guest_name": <string, only present if the booking has a guest>}`.

**Client:** Fine.

**23.** MEMBER VIEW of GET /trips/{id}: a member with a place also gets `going`, a list of `{"name": "Mary O."}` entries (first name and initial, switched-off members left out, guests not listed); a member without a place gets no `going` and no `waiting` key, only `places_taken`; `waiting` is never shown to members.

**Client:** Fine.

**24.** ORGANISER VIEW of GET /trips/{id}: `going` and `waiting` entries are `{"member_id", "name", "phone"}` plus `guest_name` only on a booking that has a guest; the organiser also gets `me` like any member; GET /trips (the list) carries no `going` or `waiting` for anyone.

**Client:** Fine.

**25.** POST /trips/{id}/signup: body `{}` or `{"member_id": n, "guest_name": "..."}`; `member_id` is allowed for organisers only (a member who sends someone else's id gets 403); the reply is 200 `{"status": "going"}` or `{"status": "waiting", "position": n}` and nothing else.

**Client:** Fine.

**26.** POST /trips/{id}/dropout: body `{}` or `{"member_id": n}` (organiser only for other members); reply 200 `{}`.

**Client:** Fine.

**27.** POST /trips/{id}/accept: member only, body `{}`; reply 200 `{"status": "going"}`; refusals are 409 with a `message` (place already gone, not waiting, trip started, trip cancelled).

**Client:** Fine.

**28.** REFUSAL BODY: every 4xx reply is exactly `{"message": "<one full plain sentence>"}` with no other keys and no `error` key; statuses are the ones the client listed (400, 401, 403, 404, 409) plus 429 for too many failed logins.

**Client:** Fine.

**29.** EXTRA STATUS: an unknown path or method answers 404 `{"message": ...}`, and a body that is not valid JSON answers 400 `{"message": ...}`.

**Client:** Fine.

**30.** POST /login/request reply: always 200 `{"message": "If that address belongs to a member, a login link has been sent."}`, the same whether the address is a member, unknown, or over the limit.

**Client:** Fine.

**31.** LOGIN TOKENS AND SESSIONS: the token in the link and the session string are 43-character URL-safe random strings; the token is stored only as a SHA-256 hash.

**Client:** Fine.

**32.** AUTH=header: every call except GET /health is identified by `X-Member-Email` (compared ignoring case and spaces), `Authorization` is not used, POST /login/request and POST /login answer 404, and an unknown or switched-off address gets 401.

**Client:** Fine.

**33.** GET /mail/failures: organiser only; replies 200 `{"failures": [ ... ]}` oldest first, each `{"id", "to", "subject", "body", "kind", "failed_at", "attempts"}`; an entry disappears from the list once a retry succeeds.

**Client:** Fine.

**34.** GET /export: organiser only; replies 200 with one JSON object `{"version": 1, "members": [...], "trips": [...], "organiser_log": [...], "failed_mail": [...]}`; members carry email, name, phone, organiser and active; trips carry their going and waiting bookings in order and the history of who dropped out and when; it holds no login tokens, sessions, templates or config.

**Client:** Fine.

**35.** ORGANISER LOG: there is no endpoint for it; it lives only in the export under `organiser_log`, as a list of `{"at": <UTC ISO time>, "by": <member id>, "action": <word>, "detail": <object>}`.

**Client:** Organisers need to be able to read it. When a member says "I never dropped out", someone has to check. Make it `GET /log`, organisers only, answering 200 `{"log": [{"at", "by", "action", "member", "trip_id"}]}`, with `by` and `member` as email addresses.

**36.** IMPORT_FILE behaviour: a file with `version` above 1, missing keys, or invalid JSON makes the server print one plain line and exit non-zero; ORGANISER_EMAIL is added as an organiser only if the imported file has no active organiser.

**Client:** Fine.

**37.** CASE AND SPACES: email addresses are stored trimmed and lower-cased, and the mail `to` field uses that stored form.

**Client:** Fine.

**38.** CLUB TIME: only email text uses the club time zone; every `starts_at` and other time in JSON replies is UTC with a trailing Z.

**Client:** Not only email. Every time, in what is sent and what is shown, is in the club's own time zone, so "9:00" means 9:00 everywhere.
