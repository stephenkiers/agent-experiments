# Questions put to the client, and the client's answers

**Q1.** When a member drops out of a full trip and people are waiting, should the first person on the waiting list automatically get the place (and be emailed), or should an organiser decide? Is a dropout by someone who is not signed up a harmless 200 or an error?

**A.** Automatically. The first person waiting gets it and is emailed, because that's fair and it's no work for the organiser. Dropping out when you're not on the trip isn't an error: it succeeds with a 200 and shows the current state. They click twice, and an error makes them phone.

**Q2.** If an organiser raises the number of places on a trip with a waiting list, should waiting people be promoted automatically, in order, and emailed?

**A.** Yes. They move up by the normal rules, in order, and each one is emailed.

**Q3.** If an organiser lowers places below the number already going, should the change be refused, should existing members keep their places and only new signups stop, or should people be removed (and if so, who: the last to sign up, moved to the front of the waiting list)?

**A.** Nobody is removed and the change isn't refused. Everyone keeps their place, the trip is over-full and takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q4.** When a trip is cancelled, should everyone going or waiting be emailed? Should signup, dropout and editing then be refused, are sign-ups kept or cleared, is cancelling twice a harmless 200, and should the cancelled trip stay visible (e.g. in GET /trips)?

**A.** Yes, everyone going or waiting gets an email. The trip stays in the list marked `"cancelled": true`, because a trip that vanishes makes people phone. On refusing changes afterwards, keeping or clearing the sign-ups, and cancelling twice: I haven't thought about that. Your call.

**Q5.** If an organiser changes a trip's start time (or other details), should going and waiting members be emailed, and should the reminder move to the new time (never sent twice, never sent for the old time)?

**A.** I haven't thought about that. Your call.

**Q6.** How long before a trip should the reminder go out (e.g. 24 hours, 48 hours), and who gets it: only members who are going, or waiting people too?

**A.** One reminder, two days before at 09:00 club time, and only to people with a place. It should say how to drop out. Two days leaves time to fill a freed place before the last 24 hours start. The days and the hour are `reminder_days` and `reminder_hour` in the config.

**Q7.** If someone signs up, or is promoted from the waiting list, after the reminder time has already passed, should they still get a reminder (immediately), or only the confirmation/promotion email?

**A.** They get the reminder straight away, once.

**Q8.** If the server was down or the clock jumped past the reminder time, should a late reminder still be sent as long as the trip hasn't started? Never twice?

**A.** Yes. Each reminder goes out exactly once, whether the server restarts or the clock jumps past the reminder time.

**Q9.** Should signing up or dropping out be refused for a trip that has already started or been cancelled? Is there a cutoff before starts_at (e.g. no changes in the last 24 hours), and should a late dropout be treated differently (no promotion, flagged to organisers)?

**A.** Nobody can sign up for a trip that has started. Dropping out after the start is refused with a plain message saying the trip has started, and they still show as going. In the last 24 hours a freed place isn't handed out automatically: everyone waiting is emailed, and the first to accept with `POST /trips/{id}/accept` gets it. That's `late_window_hours` in the config. On cancelled trips and flagging late drop-outs to organisers: I haven't thought about that. Your call.

**Q10.** When a member signs up for a trip they are already going on or waiting for (e.g. double-click or client retry), should the call succeed and return their current status, or be refused with an error?

**A.** It succeeds with a 200 and returns their current state, waiting position included. They click twice, and an error makes them phone.

**Q11.** If a member drops out and signs up again, should they go to the back of the waiting list with no memory of their earlier position? Is there any limit on how often they can do this?

**A.** Yes, they go to the back. On limiting how often: I haven't thought about that. Your call.

**Q12.** Should members be able to see who else is going (names, phones), or only the count? Or should names and phones be visible only to organisers?

**A.** A member with a place sees the others going as first name and initial, like "Mary O." Full names and phone numbers are for organisers only. A member without a place sees only how many are going. Phone numbers must not get around.

**Q13.** Should a non-organiser member's GET /trips/{id} show their own status (going/waiting/position), or only the counts?

**A.** Their own state: going, waiting with their own position, offered, or none. Put it under `me`, with `status` and `position` when waiting. They aren't shown how long the waiting list is or who's on it. Organisers see all of it.

**Q14.** Should organisers be able to sign members up or remove them from a trip on their behalf (e.g. someone without email), or only members themselves?

**A.** Yes. An organiser can sign a member up or drop them out by sending `member_id` in the body, and the member is emailed. Some members phone.

**Q15.** Can organisers also sign up for trips as participants, or are they only administrators?

**A.** I haven't thought about that. Your call.

**Q16.** When an organiser deletes a member, should their places on upcoming trips and waiting spots be released (promoting and emailing waiting people), should the deleted member be emailed, and should their sessions and unused login links stop working immediately?

**A.** They're switched off, not deleted, so they can't log in any more. Their places on future trips are freed and passed on to the people waiting in the usual way. The removed member gets no mail.

**Q17.** When a member is deleted, should their signups and past records be kept (e.g. for attendance history) or removed, and should their phone and email be erased entirely for privacy reasons?

**A.** Kept. They're switched off, not deleted, and past trips still show them. The club wants its trip history.

**Q18.** Can an organiser create other organisers (organiser: true in POST /members), and can organisers promote or demote other members after creation? Can there be more than one organiser?

**A.** Yes, there are about six organisers, and any organiser can do anything on any trip. On creating organisers or promoting and demoting them: I haven't thought about that. Your call.

**Q19.** Can an organiser delete or demote themselves, and should the last remaining organiser (and the first one, ORGANISER_EMAIL) be protected from deletion so the club always has an organiser?

**A.** I haven't thought about that. Your call.

**Q20.** How long should a login link stay valid, and can it be used only once? What should happen on an expired or reused link, and should a new request invalidate earlier unused links for the same address?

**A.** Seven days, and it can be used more than once. Members open mail days late and click twice, and nothing here is worth stealing. On what an expired link says and whether a new request cancels old links: I haven't thought about that. Your call.

**Q21.** How long should a session last before the member has to log in again?

**A.** Ninety days.

**Q22.** If someone requests a login link for an email that isn't a member, should the server reply the same 200 and send nothing (so membership isn't revealed), or return an error?

**A.** The same reply and nothing sent. Otherwise anyone could find out who's in the club.

**Q23.** Should there be a limit on repeated login requests for one email, to stop someone flooding a member with emails?

**A.** Yes, at most three links per address per hour, and the reply looks the same after that. It stops someone filling a member's inbox.

**Q24.** What are the valid limits for places: is zero, negative or non-integer allowed, and is there a maximum number of places or waiting list length?

**A.** I haven't thought about that. Your call.

**Q25.** Should organisers be blocked from creating or editing a trip with a starts_at in the past?

**A.** I haven't thought about that. Your call.

**Q26.** Which events should trigger an email to a member (signup confirmed, put on waiting list, promoted, dropout confirmed, trip changed, trip cancelled, removed from club, places changed)? Any to leave out? Should organisers be notified of signups and dropouts, and is one email per person per change enough?

**A.** Every mail is plain text from a person, and replies go to the trip's contacts by name, never a no-reply address. They reply to emails, so a person must get it. Each mail carries a `reply_to` list. Ask me about specifics.

**Q27.** Should members be able to see or edit their own details (name, phone, email), or only organisers?

**A.** I haven't thought about that. Your call.

**Q28.** Can a member be signed up to several trips whose times overlap, and are there limits on a member's sign-ups (maximum trips at a time or per year)?

**A.** I haven't thought about that. Your call.

**Q29.** Should POST /members with an email that already belongs to a member be refused (409, case-insensitive match), or may two members share an email address?

**A.** Refused. Every member has their own address, compared ignoring case and spaces.

**Q30.** Must everything (members, trips, signups, waiting order, sessions, login tokens, sent-reminder markers) survive a server restart or crash without losing data or resending emails? Is writing to disk atomically the right approach?

**A.** A sign-up that's been confirmed must survive the server being killed, and each reminder goes out exactly once across restarts. How you write it to disk is up to you.

**Q31.** If two members try to take the last place at the same moment, is it fine to serialize so exactly one gets 'going' and the other 'waiting'? Can I assume a single server process?

**A.** Yes, exactly one gets the place and the rest wait in arrival order. A double-booked seat strands someone. Single process or not is up to you.

**Q32.** For malformed input (bad JSON, missing fields, unparseable time, unknown trip/member id, wrong role), I plan on 400/401/403/404 with a JSON `error` message. Does the other side expect any specific status codes?

**A.** Every refusal needs a field called `message`, not `error`, and it should be a full plain sentence a member could read. The screens show it as it is. The exact status codes are up to you.

**Q33.** Should GET /trips list past and cancelled trips by default, or only upcoming open ones? Should old trips be kept forever, archived or purged after some period?

**A.** Soonest first, with past trips left out unless asked for. Cancelled trips stay in the list, marked cancelled. On how long old trips are kept: I haven't thought about that. Your call.

**Q34.** Should we keep an audit log of organiser actions (who created, changed or cancelled trips, added or removed members), and for how long?

**A.** Yes. Anything an organiser does for someone else, or to a trip, is recorded with who and when, and organisers can read it at `GET /log`. When a member says "I never dropped out", someone has to be able to check. On how long it's kept: I haven't thought about that. Your call.

**Q35.** Should outbox emails be kept forever or cleaned up after some time, and should the server retry or track delivery? Will the real mail sender replace the outbox files later, so I should keep it as a clean swap point (e.g. a setting)?

**A.** Yes, keep it a clean swap point. `MAIL_SENDER` in the environment names a Python module with `send(message)`, and the default writes to the outbox. The club will move to a mail service later. On cleaning up old mail and retries: I haven't thought about that. Your call.

**Q36.** Which settings should be configurable by environment variable rather than fixed in code (e.g. reminder lead time, token lifetime, session length, base URL for login links, currently https://club.example)?

**A.** The club's values go in `DATA_DIR/config.json`, not environment variables: `club_name`, `timezone`, `reminder_days`, `reminder_hour`, `late_window_hours`, `guest_limit`, `empty_place_alert_hours`, `claim_hours` and `club_contact`. The numbers will be argued about at the next committee meeting.

**Q37.** Should the server log requests and errors (stdout or a file under DATA_DIR), and is there anything, such as emails or phone numbers, that must not be recorded?

**A.** I haven't thought about that. Your call.

**Q38.** Do you expect growth beyond roughly 200 members and a few dozen trips a year that would make file storage under DATA_DIR a problem? Is automatic migration of data files on startup (with a recorded format version) acceptable, and do you need backup or export (copying DATA_DIR while running, or an export endpoint)?

**A.** On growth: I haven't thought about that. Your call. Migration is up to you. Export, yes: an organiser can take everything out as one file with `GET /export`, and a new server started with `IMPORT_FILE` loads it. The club must be able to leave.

**Q39.** What would make you call this wrong on the first day: what is the one thing the organisers must absolutely get right (e.g. nobody double-booked, nobody missing a reminder, nobody seeing a phone number)?

**A.** An empty seat on a full trip is the worst thing it could do. After that, a member who thinks they're going and was never told otherwise.

**Q40.** What does `guest_limit` mean? Can a member sign up guests (non-members) on a trip, how many per member or per sign-up, does each guest take a place, do guests need a name or phone number, and how do they show in the going list, waiting list and dropouts?

**A.** A member may bring one named guest per trip, and the guest takes a place. That's `guest_limit`, 1 by default. The sign-up carries `guest_name`, the booking counts 2 in `places_taken`, and in an organiser's `going` and `waiting` lists the entry has `guest_name`. The guest leaves when the member drops out and never holds a place alone. On a phone number for guests: I haven't thought about that. Your call.

**Q41.** In the late window, when a freed place is offered, how long does the offer last (`claim_hours`)? If nobody accepts, what happens: is it offered again to everyone waiting, or does it open for anyone to sign up?

**A.** In the last 24 hours the offer has no time limit. It stays open to everyone waiting until the trip starts, and the first to accept gets it. On opening it to anyone else: I haven't thought about that. Your call.

**Q42.** While a late freed place is offered, may someone not on the waiting list take it, or is it held for the waiting people? If nobody is waiting, does the place open straight away? If two people accept at once, or someone accepts after the place has gone or lapsed, should they get a plain refusal and stay waiting (and is accepting with no offer refused)? Should the other waiting people be told it has gone, what does `me.status` show for someone holding an offer, and what happens if an organiser raises places or the place is freed again during an open offer?

**A.** If two accept, the first gets it. Anyone who accepts after the place has gone, or who wasn't waiting, is told plainly that the place has gone. As soon as it's taken, everyone else who was offered it gets an email saying so. Someone holding an offer shows `me.status` as `offered`. On someone outside the waiting list taking it, nobody waiting, staying on the list after a refusal, places being raised during an offer, or another place freeing up: I haven't thought about that. Your call.

**Q43.** What is `empty_place_alert_hours` for: who is alerted (organisers, the trip's contacts or waiting members), about which trips, how many hours before the start, once per trip or again if the number of free places changes?

**A.** It's for a freed place that nobody has accepted in the last 24 hours. If the place is still empty that many hours before the start, 6 unless changed, the trip's contacts get one email so they can sort it out. On whether it goes again if the number of free places changes: I haven't thought about that. Your call.

**Q44.** What defaults do you want for `club_name`, `timezone`, `reminder_days`, `reminder_hour`, `late_window_hours`, `guest_limit`, `empty_place_alert_hours`, `claim_hours` and `club_contact` if `config.json` is missing or leaves a key out (is Europe/London, 2 days, 09:00, 24 hours OK)? Should the server create the file with defaults, stop with a clear message on an invalid timezone, and re-read the file on every use so changes apply without a restart?

**A.** Yes: `timezone` Europe/London, `reminder_days` 2, `reminder_hour` 9, `late_window_hours` 24, `guest_limit` 1, `empty_place_alert_hours` 6, `claim_hours` 24. The file is read at start, not on every use. A broken config or an unknown time zone means the server refuses to start, prints one plain line and exits non-zero, never falling back quietly. On defaults for `club_name` and `club_contact`, and on creating the file: I haven't thought about that. Your call.

**Q45.** Who are 'the trip's contacts' for the `reply_to` list: the organiser who created the trip, a leader named per trip (so the trip needs a contact field), all organisers, or `club_contact` from config? Should name and address both be included, and whose name should emails be written in and signed with (the contact or `club_name`)?

**A.** Each trip has `contacts`, a list of organiser member ids that starts as the organiser who made the trip and can be changed with `PATCH /trips/{id}`. Replies go to all of them through the `reply_to` list, and if none are left they go to `club_contact`. On the names in it and who signs the mail: I haven't thought about that. Your call.

**Q46.** Which events should email organisers (signup, dropout, trip becoming full, late dropout, a member added by another organiser), or only the empty-place alert? Should trip cancellation and edits (title, start time) email going and waiting members, and may members switch off any emails?

**A.** Cancelling a trip emails everyone going or waiting. On organiser emails beyond the empty-place alert, emails about edits, and switching emails off: I haven't thought about that. Your call.

**Q47.** Who gets the reminder: only confirmed members, or also those waiting or holding an unaccepted offer? If a trip's start time is changed after a reminder was sent (or moved into the past or the late window), should a new reminder go out once for the new time and never again for the old one? Should reminders stop for a cancelled trip?

**A.** Only people with a place get it. Waiting members and anyone holding an unaccepted offer don't. On start-time changes and on cancelled trips: I haven't thought about that. Your call.

**Q48.** What rules apply to trips themselves: how many places may a trip have (is 0 allowed, is there a maximum such as 200)? After a trip is cancelled, should signup, dropout, accept and edits be refused with a plain message, and should cancelling twice return 200 without re-emailing everyone?

**A.** I haven't thought about that. Your call.

**Q49.** When an organiser signs a member up with `member_id` for a full trip, should the member join the waiting list as normal or may the organiser force a place and over-fill? Should a target member who is deleted, switched off or non-existent be refused with a message? When an organiser repeats an action that changed nothing (cancel twice, drop out someone not signed up), should it return a harmless 200, and should it be recorded in the audit log or emailed?

**A.** Dropping out someone who isn't on the trip succeeds with a 200 and shows the current state. On a full trip, members who are switched off or don't exist, cancelling twice, and logging or mailing actions that changed nothing: I haven't thought about that. Your call.

**Q50.** Should the server refuse to delete or demote the last remaining organiser (or the one in `ORGANISER_EMAIL`), what should happen if an organiser deletes themselves, and may organisers be created or promoted through `POST /members` and a PATCH on members?

**A.** I haven't thought about that. Your call.

**Q51.** If an email can't be written to the outbox or the custom `MAIL_SENDER` module fails to import or raises, should the signup or dropout still succeed with the mail kept queued and retried later, or should the whole action fail and roll back?

**A.** The sign-up or drop-out still succeeds. The failed mail is kept, and organisers can list failures at `GET /mail/failures`. A sign-up must not be lost because the mail is down. On retrying and on a module that won't import: I haven't thought about that. Your call.

**Q52.** What privacy and access rules apply? Should phone numbers, emails and login tokens stay out of server logs and out of emails to other members (log member ids instead)? What should others see for single-word names, and may members see and correct their own phone and name or only organisers? What should an expired, unknown or switched-off member's login link or session say, does a new link request cancel earlier ones (plan: no, valid 7 days), and should a deleted member's sessions stop immediately and old sessions and expired tokens be purged?

**A.** Phone numbers and full names are for organisers only, and other members see first name and initial, like "Mary O." A one-word name is shown whole. A removed member is switched off and can't log in. On logs, members editing their own details, what an expired link says, cancelling earlier links, and purging old sessions: I haven't thought about that. Your call.

**Q53.** How should data and time be handled? Is a single atomically written JSON state file plus append-only audit log fine for about 200 members, with a stored format version, automatic migration and refusal of newer data? Should the audit log and sent mail be kept forever? What should the export contain (no sessions or tokens), should `IMPORT_FILE` load only into an empty `DATA_DIR` (refuse, skip or overwrite otherwise; damaged or wrong-version files; re-send no mail), and if the clock moves backwards or `now.txt` is missing or malformed, should the server keep the last good time, fall back to real time or refuse, with sent reminders never repeating?

**A.** How you store it is up to you. The export holds everything, including the organiser log and the failed mail, and a server started with `IMPORT_FILE` and an empty `DATA_DIR` loads it. A bad import file means it refuses to start with a plain line. Each reminder goes out exactly once even if the clock jumps. On keeping the log and mail forever, sessions in the export, a non-empty `DATA_DIR`, and a missing or backward clock: I haven't thought about that. Your call.
