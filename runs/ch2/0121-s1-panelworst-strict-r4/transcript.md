# Questions put to the client, and the client's answers

**Q1.** When a place frees up (someone drops out, a member is removed, or places are increased), should people on the waiting list be moved to going automatically, in order, and emailed, or be offered the place and have to confirm within a time limit (and if so, how long)?

**A.** Automatically. The place goes to the first person waiting, and they get an email. It's fair, and it's no work for the organiser.

**Q2.** If an organiser reduces a trip's places below the number already going, should the change be refused, should the latest sign-ups move to the front of the waiting list, or should everyone keep their place and the trip stay over capacity?

**A.** Everyone keeps their place. The trip is over-full, takes no more sign-ups, and nobody moves up until it's back below the new number. The organiser sorts it out; the tool doesn't throw anyone off a trip by itself.

**Q3.** Can members sign up or drop out right up until the trip starts, or is there an earlier cut-off, and if so what is it?

**A.** There's no earlier cut-off. They can sign up right up to the start time, and nobody can sign up once the trip has started.

**Q4.** Does automatic promotion from the waiting list still happen close to the trip (say the night before), or is there a cut-off after which it stops and organisers fill places by hand?

**A.** It stops 24 hours before the start. After that a freed place isn't given automatically: everyone waiting is emailed, and the first to accept gets it with `POST /trips/{id}/accept`. Someone moved up an hour before might never see it, and the seat would go empty. The 24 hours is `late_window_hours` in the config.

**Q5.** Which changes should email people (new date or time, title, number of places, cancellation, promotion, being added or removed as a member), and do waiting-list members get the trip emails as well as those going?

**A.** The one I care most about is cancellation: everyone signed up or waiting gets an email, and the trip stays in the list marked cancelled. Ask me about specifics.

**Q6.** Should members get a confirmation email for things they did themselves (signing up, joining the waiting list, dropping out), or only about changes made by others or by the system?

**A.** I haven't thought about that. Your call.

**Q7.** How long before a trip should the reminder go out (for example 24 or 48 hours), is one reminder enough, and should it go only to people with a place or to those waiting too?

**A.** One reminder, two days before, at 09:00 club time, only to people with a place, and it says how to drop out. Two days leaves time to fill a freed place before the 24-hour rule starts. Put those in the config as `reminder_days` and `reminder_hour`.

**Q8.** If someone gets a place after the reminder time has passed but before the trip starts, should they get a reminder straight away?

**A.** Yes. They get the reminder at once, just the one time.

**Q9.** If an organiser moves a trip to a new date or time after reminders have gone out, should a new reminder be sent for the new time?

**A.** I haven't thought about that. Your call.

**Q10.** When an organiser removes a member, should they be logged out at once, have any login links stop working, and be taken off all upcoming trips and waiting lists, with their places passed to people waiting?

**A.** They're switched off, not deleted, so they can't log in. Their places on future trips are freed and passed on to whoever is waiting by the usual rules, and they don't get an email. Past trips still show them, because the club wants its history.

**Q11.** Should ordinary members see their own status on each trip (going, or waiting and at what position), and can they see who else is going (names only) or just the number of places taken?

**A.** Yes, they see their own state: going, waiting with their own position, offered, or none. Put that in `me` on the trip. A member who has a place sees the others going as first name and initial, like "Mary O.", in `going`. A member without a place sees only how many are going. Phone numbers and full names are for organisers only.

**Q12.** Should organisers be able to sign members up to a trip or remove them from it on their behalf, for example after a phone call?

**A.** Yes. Some members phone rather than click. The organiser's sign-up or drop-out carries `member_id`, and the member gets an email about it. A member can't do that for someone else.

**Q13.** Can organisers sign up for trips and take up places just like other members, under the same rules?

**A.** I haven't thought about that. Your call.

**Q14.** If someone drops out and later signs up again, do they go to the back of the queue like anyone else?

**A.** Yes, they go to the back.

**Q15.** Once a trip is cancelled or has started, should sign-ups, drop-outs and edits be locked, or do you ever need to reinstate or correct one (or create a trip with a past start time)?

**A.** Once a trip has started, nobody can sign up. Dropping out is refused with a plain message saying the trip has started, and they still show as going. Money and reservations are the organiser's business, not the tool's. I haven't thought about reinstating or correcting things.

**Q16.** How long should an emailed login link stay valid, and should it work only once?

**A.** Seven days, and it can be used more than once. Members open their mail days late and click twice, and nothing here is worth stealing.

**Q17.** How long should a member stay logged in before needing a new link: a day, a month, or until they log out or are removed?

**A.** Ninety days.

**Q18.** Should times in emails be shown in a particular local time zone (which one?), or is UTC acceptable?

**A.** The club's own time zone, set once, and used everywhere times are sent or shown. Everyone is in one place, so "9:00" has to mean 9:00. It's `timezone` in the config, `Europe/London` if it isn't set, and times are written as 24-hour HH:MM.

**Q19.** Should past and cancelled trips still appear in the trip list and trip pages, clearly marked, or be hidden from members?

**A.** Cancelled trips stay in the list marked cancelled, with `"cancelled": true`, because a trip that vanishes makes people phone. Past trips are left out of the list unless someone asks for them.

**Q20.** Should there be any limit on how many trips a member can be signed up or waiting for, including two that overlap in time?

**A.** I haven't thought about that. Your call.

**Q21.** Do you have an existing member list to import in bulk (in what format, and how clean is it), or will organisers add all 200 or so members one at a time?

**A.** I haven't thought about that. Your call.

**Q22.** Is email address each member's unique identity, ignoring capitals and surrounding spaces, or do some people (such as couples or families) share an address and need to be separate members?

**A.** Every member has their own address. Addresses are compared ignoring case and spaces, so a second member with the same address is refused.

**Q23.** Are name, phone and trip title all required or may some be left blank, including the name of the first organiser created from ORGANISER_EMAIL?

**A.** I haven't thought about that. Your call.

**Q24.** Should organisers be able to edit an existing member's details (such as email or phone) or make them an organiser, or stop them being one?

**A.** I haven't thought about that. Your call.

**Q25.** Should the system prevent removing or demoting the last organiser, including the first one set by ORGANISER_EMAIL?

**A.** I haven't thought about that. Your call.

**Q26.** What will actually send the files in DATA_DIR/outbox/ as real email, and does it delete, move or leave each file afterwards?

**A.** The club will move to a mail service later, so how mail is sent has to be swapped by a setting without touching the rest. `MAIL_SENDER` names a Python module with `send(message)`, and the default just writes to the outbox. I haven't thought about what happens to the files afterwards.

**Q27.** Will the server run unattended with automatic restarts, or might it be off for hours or days, and should a reminder missed while it was off be sent late on restart as long as the trip hasn't started?

**A.** Each reminder goes out exactly once, restart or not. I haven't thought about how it's run.

**Q28.** What will host this in real life: which operating system, which exact Python 3 version (the output of `python3 --version`), and is it a full install where `import sqlite3` works?

**A.** That's up to you.

**Q29.** Will the server only be reached through something on the same machine that provides HTTPS, or must it face the internet by itself?

**A.** That's up to you.

**Q30.** Is there an existing system or data this must stay compatible with, including the screens someone else is building (for instance, do they need browser cross-origin access)?

**A.** That's up to you.

**Q31.** If a removed member is added again with the same email, should their old record and history be restored or should they start as a new person?

**A.** I haven't thought about that. Your call.

**Q32.** Should a removed member's name and phone number stay visible in past trip records, or be erased completely?

**A.** They stay. A removed member is switched off, not deleted, and past trips still show them, because the club wants its trip history.

**Q33.** If someone who isn't a member asks for a login link, is it fine to show the same reply as for a member and send nothing, so nobody can check who belongs?

**A.** Yes. Same reply, same status and body, whether or not the address belongs to a member. Otherwise anyone could find out who's in the club.

**Q34.** Should organisers be emailed about anything, such as someone dropping out close to a trip or a trip becoming full?

**A.** I haven't thought about that. Your call.

**Q35.** Who will look after it when something breaks, and is copying the DATA_DIR folder an acceptable way to back it up and restore it?

**A.** What matters to me is that an organiser can take everything out as one JSON file with `GET /export`, and a new server can start from that file with `IMPORT_FILE`. The club must be able to leave. Beyond that, I haven't thought about it.

**Q36.** Is there any other information about a trip or member (such as meeting point, price or emergency contact) that you need recorded and would actually use?

**A.** I haven't thought about that. Your call.

**Q37.** Do you need a history of who signed up, dropped out or was moved and when, to settle disputes about places?

**A.** Yes, for anything an organiser does for someone else or to a trip: who, what and when, readable by organisers at `GET /log`. When a member says "I never dropped out", someone has to be able to check.

**Q38.** Should personal details and past trips be deleted after a certain period, or kept indefinitely?

**A.** I haven't thought about that. Your call.

**Q39.** If a member signs up twice, or drops out of a trip they aren't on, should that be an error or simply return their current status?

**A.** Not an error. It succeeds and returns their current state, with the same place or waiting position as before. They click twice, and an error makes them phone.

**Q40.** If someone asks for a second login link before using the first, should the first one stop working?

**A.** No. A link keeps working for its seven days and can be used more than once, because they read their mail late and click twice.

**Q41.** Inside the last 24 hours, if a place is free and being offered to the waiting list but not yet accepted, is it held for those waiting, or can someone not on the list take it by signing up normally?

**A.** I haven't thought about that. Your call.

**Q42.** Can an organiser using `member_id` do things a member can't, such as give someone a place in a full trip (over the limit or ahead of those waiting), or add or remove someone after the trip has started? Or do they join the waiting list like anyone else?

**A.** I haven't thought about that. Your call.

**Q43.** If nobody accepts an offered place, does the offer stay open until the trip starts, including for people who join the waiting list after the offer emails went out?

**A.** Yes, the offer stays open until the trip starts. If the place is still empty a set number of hours before the start, the organisers get an email; that's `empty_place_alert_hours` in the config, 6 unless changed. I haven't thought about people who join the waiting list after the offer went out.

**Q44.** If a trip with an open offer is moved to more than 24 hours away, should the free place go automatically to the first person waiting?

**A.** I haven't thought about that. Your call.

**Q45.** Besides cancellations and moves up from the waiting list, when a trip's date or time changes, should an email go to those going, those waiting, or both?

**A.** I haven't thought about that. Your call.

**Q46.** Is there anything in the way you currently run trips (such as a paid flag, trip description, meeting point or member-facing setting) that you expect to see but haven't mentioned? We'd otherwise leave out any field nothing uses.

**A.** Nothing comes to mind. Ask me about anything specific.

**Q47.** Should changes to a trip's title or number of places, or being added as a member, send their own email, apart from any email about getting a place or an offer?

**A.** I haven't thought about that. Your call.

**Q48.** If the mail service is down or errors, should the sign-up or change still succeed, with the email retried until it goes, accepting that a crash at the wrong moment could occasionally send a duplicate?

**A.** Yes, the sign-up or change still succeeds. A sign-up must not be lost because the mail service is down. The failed mail is kept, and organisers can list failures at `GET /mail/failures`. I haven't thought about retrying.

**Q49.** When a member says "I never dropped out", should `GET /log` also record members' own sign-ups, drop-outs and accepts, and the system's automatic promotions, as well as organiser actions?

**A.** What I've decided is the log covers anything an organiser does for someone else or to a trip, with who, what and when. Beyond that I haven't thought about it. Your call.

**Q50.** Should a new server started from the export carry on exactly where the old one left off, including settings, the activity log, waiting-list order, removed members and which reminders have already been sent?

**A.** Yes. Trips, members, places and waiting order have to come back the same, and so do the organiser log and the failed mail. The club must be able to leave.

**Q51.** If `IMPORT_FILE` is still set on a later restart and `DATA_DIR` already has data, should the file be ignored and the existing data kept, should startup fail with an error, or should the file replace or merge with the data?

**A.** I haven't thought about that. Your call.

**Q52.** Where should the settings (`timezone`, `late_window_hours`, `reminder_days`, `reminder_hour`) live: a file (what name, location and format?), environment variables (what names?), or somewhere organisers can change them while it's running? Will your tests set them?

**A.** In a file, `DATA_DIR/config.json`, read at start, not in code. All the keys are optional, with defaults: `timezone`, `late_window_hours`, `reminder_days`, `reminder_hour` and the rest. The numbers will be argued about at the next committee meeting.

**Q53.** Club time is meant to be used everywhere times are shown, but the contract sends UTC ISO 8601. Should `starts_at` in API replies stay UTC (with local time only in emails), or be given in club time, and if so in what format?

**A.** The club's time zone is what people should see everywhere. How `starts_at` is written in the API replies I haven't thought about. Your call.

**Q54.** What exact JSON shape should `me` have in a trip, for example `{"status": "waiting", "position": 2}`, with `status` being `going`, `waiting`, `offered` or `none`?

**A.** Yes, that's it: `me` has `status` as `going`, `waiting`, `offered` or `none`, plus `position` when they're waiting.

**Q55.** What exactly does `send(message)` receive (for example a dict with `to`, `subject`, `body`, `kind`), and how does it signal failure, such as by raising an exception?

**A.** It gets the same dict that would have been written to the outbox. If `send` raises, that counts as the mail failing.
