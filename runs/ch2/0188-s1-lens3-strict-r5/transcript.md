# Questions put to the client, and the client's answers

**Q1.** When a member drops out of a full trip and people are waiting, should the first person on the waiting list automatically get the place (and be emailed), or should an organiser decide?

**A.** Automatically. The first person waiting gets the place and is emailed. It's fair, and it's no work for the organiser.

**Q2.** If an organiser increases a trip's places, should waiting members be promoted automatically in order (and emailed)?

**A.** Yes. They move up by the normal rules, in order, and each one is emailed.

**Q3.** If a trip's places are reduced below the number already going, should the most recently signed-up members be moved to the waiting list (and told), should the reduction be refused, or should existing people simply stay in?

**A.** Existing people simply stay in. The trip is over-full and takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q4.** Should members be blocked from signing up for a trip that has already started, been cancelled, or is in the past (my default: refuse with an error)?

**A.** Yes, nobody can sign up once a trip has started, and that covers past trips too. A cancelled trip I haven't thought about. Your call.

**Q5.** When a trip is cancelled, should everyone going or waiting be emailed?

**A.** Yes, everyone going or waiting gets an email. The trip also stays in the list marked `cancelled: true`. A trip that just vanishes makes people phone.

**Q6.** If a trip's start time is changed (PATCH), should going and waiting members be emailed, and should the reminder move to the new time (and be re-sent if it was already sent)?

**A.** I haven't thought about that. Your call.

**Q7.** How long before a trip should the reminder be sent (e.g. 24 hours), and should it go only to members who are going, or also to those on the waiting list?

**A.** One reminder, two days before at 09:00 club time, and only to people with a place. It should say how to drop out. Two days gives time to fill a freed place.

**Q8.** If the server restarts, must all data (members, trips, signups, waiting lists, sessions, pending and already-sent reminders) survive, and must reminders never be sent twice even across a restart?

**A.** Yes. A sign-up that was confirmed has to survive the server being killed, and each reminder goes out exactly once, restart or not.

**Q9.** How long should a login link stay valid, should it be single-use, and how long should a session last before the member has to log in again?

**A.** The link works for seven days and can be used more than once. Staying logged in lasts 90 days. They open mail days late and click twice, and there's nothing here worth stealing.

**Q10.** Should /login/request for an email that isn't a member behave identically to a real one (200, no email sent) so outsiders can't discover who belongs, or return an error?

**A.** Identical, with the same status and the same body. Otherwise anyone can find out who's in the club.

**Q11.** Can ordinary members see who else is going on a trip (names, phones, emails), or only organisers (as the contract implies, and as I plan)?

**A.** Not only organisers. A member who has a place sees the others going as first name and initial, like "Mary O.". A member without a place sees only how many are going. Phone numbers and full names are for organisers only, because phone numbers mustn't get around.

**Q12.** When an organiser removes a member (DELETE /members/{id}), should their trip places be freed and waiting people promoted, should the removed member be emailed, and should their personal data be erased?

**A.** They're switched off, not deleted, so don't erase anything. Their places on future trips are freed and passed on to whoever's waiting, and past trips still show them. They get no email. The club wants its trip history.

**Q13.** Should a removed member's login links and sessions stop working immediately?

**A.** Yes. Once they're removed they can't log in.

**Q14.** Can an organiser make other people organisers (POST /members with organiser true), and may an organiser remove or demote another organiser or themselves? Should the last organiser be protected from removal (my plan: yes)?

**A.** I haven't thought about that. Your call.

**Q15.** If a member signs up twice for the same trip, or drops out of a trip they aren't signed up for, should it be an error (4xx) or a harmless repeat that returns their current status?

**A.** A harmless repeat. Return 200 with their current state, the same as the first time, including waiting and position. They click twice, and an error makes them phone.

**Q16.** Should an organiser be able to sign someone up for a trip or remove someone from a trip on their behalf?

**A.** Yes, an organiser can do either. Put `member_id` in the body (and `guest_name` if wanted), and the member gets an email. Some members phone rather than use it.

**Q17.** Can organisers also sign up for trips as members?

**A.** I haven't thought about that. Your call.

**Q18.** Can a member see their own status on a trip (going/waiting/position) in GET /trips/{id} and in the list (my default: yes, a 'my_status' field)?

**A.** Yes, on the trip view, but call it `me` rather than `my_status`. It has a `status` of going, waiting, offered or none, plus `position` when they're waiting. For the list I haven't thought about it, so that's your call.

**Q19.** Should GET /trips by default hide past and cancelled trips or list everything, and should a cancelled trip stay visible with a status field marking it as cancelled?

**A.** Past trips are left out unless asked for, and the list runs soonest first. A cancelled trip stays in the list with `cancelled: true`.

**Q20.** Should there be a sign-up cutoff or a drop-out cutoff before the trip (e.g. no dropping out in the last 24 hours), or can people drop out any time until it starts?

**A.** Any time until it starts, with no cutoff before that. An empty seat is worse than a late drop-out.

**Q21.** Should waiting list members be emailed when their position changes, or only when they are promoted to a place?

**A.** I haven't thought about that. Your call.

**Q22.** Are zero places or a trip with no places limit valid, and is there a maximum number of places?

**A.** I haven't thought about that. Your call.

**Q23.** Should login-link requests be rate limited per email or per client (e.g. 5 per hour) to prevent inbox spamming and token guessing?

**A.** Per email address: at most three links an hour. Requests for addresses that aren't members count too, and the reply doesn't change when the limit is hit. It stops someone filling a member's inbox.

**Q24.** Should members be allowed to edit their own name/phone, or only organisers?

**A.** I haven't thought about that. Your call.

**Q25.** Is there any limit on how many trips a member can be signed up to, or any rule about overlapping trips?

**A.** I haven't thought about that. Your call.

**Q26.** Is it acceptable that phone numbers and emails are stored unencrypted as plain files under DATA_DIR, with owner-only file permissions?

**A.** That's up to you.

**Q27.** Should organiser actions (creating/deleting members, changing trips, cancelling) be recorded in an audit log, and who may read it?

**A.** Yes. Anything an organiser does for someone else or to a trip is recorded with who and when, and organisers can read it at `GET /log`. When a member says "I never dropped out", someone has to be able to check.

**Q28.** Is it okay for the server to log requests to a file under DATA_DIR for troubleshooting (without logging login tokens)?

**A.** That's up to you.

**Q29.** Is there any need for backup or export of the data beyond the files in DATA_DIR?

**A.** Yes. An organiser can take everything out as one JSON file from `GET /export`, and a new server started with `IMPORT_FILE` pointing at it loads it all back. The club must be able to leave.

**Q30.** Q18 lists a `me` status of "offered" besides going, waiting and none, but Q1 says freed places go automatically to the first person waiting. Is there ever an offer the member must accept (with a time limit), or should "offered" be dropped and the person promoted straight to going?

**A.** Keep "offered". In the last 24 hours before a trip a freed place isn't given out automatically: everyone waiting is emailed and the first to accept gets it, with `POST /trips/{id}/accept` and `{}`. Someone moved up an hour before may never see it, and the seat goes empty.

**Q31.** When an organiser signs someone up with `guest_name`, is the guest an extra person who takes a place of their own under that member's account, or just a label on the member's own place? Can a member bring several guests?

**A.** The guest is a real extra person who takes a place of their own, so a booking with `guest_name` counts 2 in `places_taken`. A member can bring one guest per trip, not several. Partners come along, but more than one crowds members out.

**Q32.** Should the places-taken count and the full/waiting logic include organiser-added guests and people over the limit after a reduction (Q3), so that a trip with 12 going and 10 places takes no sign-ups until it drops below 10?

**A.** Yes. A guest counts as a place, and a trip with 12 going and 10 places is over-full and takes no more sign-ups. Nobody moves up until it's below 10. The organiser sorts out the extra people, not the tool.

**Q33.** What is "club time" for the 09:00 reminder: which time zone (e.g. Europe/London with daylight saving)? And if the reminder time has already passed (a place gained, or a trip created or moved, inside the two-day window, or the server was down), should the reminder be sent straight away or skipped?

**A.** Club time is the club's own time zone, set once as `timezone` in `config.json`, `Europe/London` if it isn't set, and it's used in everything sent and shown. If someone gets a place after the reminder time has passed, they get the reminder straight away, once. If the server was down, each reminder still goes out exactly once. A trip created or moved inside the window I haven't thought about. Your call.

**Q34.** If a trip's start time is changed after its reminder was sent, should a new reminder go out for the new time (exactly once more), or should the reminder never be re-sent?

**A.** I haven't thought about that. Your call.

**Q35.** When a member is shown the going list as 'Mary O.', should members who have no place on that trip (e.g. waiting) see only the count, as non-going members do? Should a guest_name entered by an organiser be visible only in the organiser view and never to other members?

**A.** Yes. A member without a place, including someone waiting, sees only how many are going. Whether other members see a guest's name I haven't thought about. Your call.

**Q36.** Should organisers be able to make other members organisers via POST /members, and may an organiser remove or demote themselves or the last remaining organiser (my plan: organisers can create organisers, but the last active organiser can't be removed)?

**A.** I haven't thought about that. Your call.

**Q37.** When an organiser removes a member, should their login links and sessions be refused immediately, even mid-request? May the same email later be re-added, reactivating the old record and history, or must it be a new member record (or stay reserved)?

**A.** Once they're removed they can't log in. Mid-request I haven't thought about, and the same for re-adding the email later. Your call.

**Q38.** Should the emails for a change (promotion, cancellation, removal of a place) be queued in the same step as the change is saved, so a crash can't lose them or send them twice, even if that means a rare duplicate rather than a missing mail?

**A.** I haven't thought about that. Your call.

**Q39.** Roughly how many trips per year and sign-ups per trip do you expect, and is it fine for the server to handle one request at a time (single-threaded, simple) given about 200 members?

**A.** I haven't thought about the numbers beyond about 200 members. How the server handles requests is up to you.

**Q40.** How should IMPORT_FILE behave if DATA_DIR already has data, or the file is malformed or from a different version: refuse to start, or overwrite/merge? And if the data folder is unwritable or full, or a data file is corrupted at startup, should the server refuse to start with a clear error or carry on in a degraded way?

**A.** If the import file is bad, the server refuses to start. It prints one plain line and exits with a non-zero status, and it never falls back silently. Importing over existing data, and an unwritable or corrupted data folder, I haven't thought about. Your call.

**Q41.** Should login tokens and session tokens be stored hashed on disk, and should GET /export and IMPORT_FILE exclude sessions and login tokens so a leaked export or reading DATA_DIR can't be used to log in (members request fresh links after an import)? Should import also carry sent-reminder records and the audit log?

**A.** Hashing the tokens is up to you. The export carries the organiser log, because "everything" means everything. Sessions, login tokens and sent-reminder records I haven't thought about. Your call.

**Q42.** Should GET /log and GET /export be organiser-only, and should the log record only member ids rather than phone numbers and emails? Should the audit log, export and old outbox files be kept forever or cleaned up, and do you want a request/error log under DATA_DIR (never containing tokens or phone numbers) with a size cap or rotation?

**A.** Yes, both are organiser-only. The log records `by` and `member` as email addresses, not just ids, so someone can see who it was. How long things are kept I haven't thought about, and a request log is up to you.

**Q43.** Should the server cap request body size and field lengths (my plan: 64 KB body, names 100 chars, titles 200 chars) and reject malformed emails? Should error replies avoid revealing whether a trip or member id exists to people without permission (403 for non-organisers on organiser endpoints regardless of id, 404 only after the permission check)?

**A.** I haven't thought about that. Your call.

**Q44.** Should a member be able to view or change their own name and phone, or only organisers (my plan: members can see their own record but only organisers can change it)?

**A.** I haven't thought about that. Your call.
