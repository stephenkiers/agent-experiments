# Questions put to the client, and the client's answers

**Q1.** When a member drops out of a full trip and people are waiting, should the first waiting person automatically get the place (and be emailed), or should an organiser decide?

**A.** Automatically. The first person waiting gets the place and is emailed. It's fair and it's no work for the organiser.

**Q2.** If an organiser raises a trip's places, should waiting people be promoted automatically, in order, and emailed?

**A.** Yes. They move up by the normal rules and get an email, same as when someone drops out.

**Q3.** If an organiser lowers a trip's places below the number already going, should the change be refused, should nobody be removed (only new signups blocked), or should the most recent signups be moved to the waiting list (and be told)?

**A.** Nobody is removed. The trip is just over-full and takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q4.** When an organiser removes a member (DELETE /members/{id}), should their places be freed (promoting and emailing waiting people), should they be removed from waiting lists, should they be emailed, should their sessions and unused login links stop working immediately, and what should happen when the id is unknown or already deleted (404 or 200)?

**A.** Their places on future trips are freed and passed on by the normal rules. They get no email. They're switched off, so they can't log in any more. Taking them off waiting lists and what to return for an unknown id I haven't thought about. Your call.

**Q5.** When a member is removed, should their past signups, trip history and sent-email records be kept (anonymised or marked inactive) or fully erased?

**A.** Kept. They're switched off, not deleted, and past trips still show them. The club wants its trip history.

**Q6.** When a trip is cancelled, should everyone going or waiting get one email, should reminders be skipped, should signup and dropout be refused with an error, and should a repeated cancel be a harmless 200 that sends no second round of emails?

**A.** Yes, everyone signed up or waiting gets an email, and the trip stays in the list with `cancelled: true`. A trip that vanishes makes people phone. Skipping reminders, refusing sign-ups and a repeated cancel I haven't thought about. Your call.

**Q7.** If an organiser changes a trip's start time, should going and waiting members be emailed, should the reminder move to the new time, and should a new reminder be sent if the old one already went out?

**A.** I haven't thought about that. Your call.

**Q8.** Can members sign up for, or drop out of, a trip that has already started or is cancelled? Is there a deadline (e.g. N hours before the start) after which signup or dropout is refused, and what should happen if they try?

**A.** Once a trip has started, nobody can sign up and nobody can drop out. If they try, they get a plain message saying the trip has started, and they still show as going. I haven't thought about cancelled trips or any earlier deadline. Your call.

**Q9.** How long before a trip should the reminder be sent (e.g. 24 or 48 hours), should it go only to people going or also to those waiting, and should the lead time be a setting the club can change without code changes?

**A.** Two days before, at 09:00 club time, only to people with a place, and it says how to drop out. Two days gives time to fill a freed place. Yes, put it in `config.json` as `reminder_days` and `reminder_hour`, because the committee will argue about the numbers.

**Q10.** Should a reminder be sent at most once per person per trip, even after a restart? And should one still be sent if its time has already passed (the server was down, a member was promoted or signed up late, or the trip was moved)?

**A.** Exactly once per person, restart or not. If the server was down, or the clock jumped past the time, it still goes once. If someone gets a place after the reminder time, send it to them straight away, once. A trip being moved I haven't thought about. Your call.

**Q11.** How long should a login link stay valid, should it be usable only once, what should happen when it is expired or already used, and should requesting a new link invalidate earlier unused ones?

**A.** Seven days, and it can be used more than once. Members open mail days late and click twice, and nothing here is worth stealing. Whether a new link cancels older ones I haven't thought about. Your call.

**Q12.** How long should a session last before the member must log in again, and should demoting or deleting a member end their sessions immediately?

**A.** Ninety days. A removed member can't log in any more. Demoting I haven't thought about. Your call.

**Q13.** If someone who is not a member requests a login link, should the system answer 200 and send nothing (so outsiders can't discover who is a member), or return an error?

**A.** The same reply whether they're a member or not, same status and same body, and nothing is sent to a stranger. Otherwise anyone can find out who's in the club.

**Q14.** Which events should send emails (signup confirmed, waitlisted, promoted, moved up the waiting list, dropout confirmed, trip changed, trip cancelled, member removed, anything else)? Should organisers get any notices, and what tone, language and club name should the emails use?

**A.** Plain text mail, with replies going to the trip's contacts by name, never a no-reply address. They reply to emails, so a person has to get it. Ask me about specifics.

**Q15.** Should member emails be editable by the club in templates (wording and subjects) without code changes?

**A.** Yes. One text file per kind of mail in a `templates/` folder beside `server.py`, read at start. The secretary will want to reword them.

**Q16.** Can there be more than one organiser (can POST /members create organisers, can members be promoted or demoted), and may an organiser remove or demote themselves, the last remaining organiser, or the initial ORGANISER_EMAIL person? I suggest refusing to remove the last organiser.

**A.** Yes, there are about six organisers, and any organiser can do anything on any trip. Whether POST /members makes organisers, and removing the last one, I haven't thought about. Your call.

**Q17.** If ORGANISER_EMAIL is already a member in saved data at restart, or is changed to a different address on a later start, should I keep existing data and just ensure that address is an organiser, without removing the old one?

**A.** I haven't thought about that. Your call.

**Q18.** Can an organiser also sign up for trips and appear in the going list, or do organisers only manage trips?

**A.** I haven't thought about that. Your call.

**Q19.** When a member views a trip, should they see only counts, or also the names of those going and waiting? Should organisers see names and phones, as in the contract?

**A.** A member who has a place sees the others going as first name and initial, like "Mary O.". A member without a place sees only how many are going. Full names and phone numbers are for organisers only, because phone numbers mustn't get around.

**Q20.** Should members see their own status on a trip (going, waiting and position) when they fetch it, so the screens can show it?

**A.** Yes. Give them `me` with a `status` of going, waiting, offered or none, plus their `position` when waiting. They aren't shown how long the waiting list is or who is on it.

**Q21.** Who may see members' phone numbers (only organisers, as in the contract)? Can organisers list all members, and can names, emails and phones be edited by organisers or by members themselves?

**A.** Only organisers see phone numbers. Listing and editing members I haven't thought about. Your call.

**Q22.** If a member signs up twice for the same trip (e.g. a double-click or client retry), or drops out when not signed up or repeats a dropout, should it be a harmless no-op returning current status (with no second promotion or email), or an error?

**A.** Harmless. It returns 200 with the current state, including any waiting position, and no second place is taken. They click twice, and an error makes them phone.

**Q23.** When a member on the waiting list drops out, should the positions of those behind close up, and should anyone be emailed?

**A.** Yes, the positions close up, with no gaps. Emailing anyone about it I haven't thought about. Your call.

**Q24.** If a member drops out and signs up again, should they go to the back of the waiting list if the trip is full?

**A.** Yes, they go to the back.

**Q25.** Should GET /trips show past trips (already started) and cancelled trips, with a cancelled flag, to members and organisers, or only upcoming active ones?

**A.** Soonest first, and past trips are left out unless asked for. Cancelled trips stay in the list, marked `cancelled: true`.

**Q26.** What input is valid when creating or editing trips and members: places (zero, negative, maximum, non-integer), missing title, starts_at format and whether it must be in the future, malformed JSON? Should all invalid input get a 4xx with a JSON error message and nothing changed?

**A.** Every refusal carries a `message` a member could read, as a full plain sentence, because the screens show it as it is. Ask me about specifics.

**Q27.** Must member emails be unique, compared ignoring case and surrounding spaces, and what should happen if an organiser adds a member with an existing email?

**A.** Yes, every member has their own address, compared ignoring case and spaces. Adding a second member with the same address is refused.

**Q28.** Should a non-organiser get 403 on organiser calls, and a missing or invalid session get 401, with nothing changed in either case?

**A.** Members are refused the organiser calls. The exact codes I haven't thought about. Your call.

**Q29.** Can a member go to two trips that overlap in time, or be on the waiting list for several trips, or should overlaps be refused or warned about?

**A.** I haven't thought about that. Your call.

**Q30.** Should the waiting list have a maximum length, or may it grow without limit?

**A.** I haven't thought about that. Your call.

**Q31.** If the server restarts or crashes, must all members, trips, signups, waiting lists, sessions and pending emails and reminders survive intact, and should unsent emails and reminders be picked up on restart without duplicating those already sent? Is it OK to treat the saved data as the source of truth?

**A.** Yes. A sign-up that was confirmed must survive the server being killed, because a lost sign-up strands someone. Each reminder still goes exactly once across a restart. How you store it is up to you.

**Q32.** If two members sign up for the last place at the same moment, is it acceptable that exactly one gets 'going' and the other 'waiting', with places never exceeded (I plan to serialise all changes)? Is a single process with one data store under DATA_DIR acceptable for about 200 members?

**A.** Yes. Exactly one gets the place, the other waits, and the order is kept. Places must never be exceeded. One process or not is up to you.

**Q33.** Should a record (audit log) be kept of organiser actions (creating or cancelling trips, changing places, removing members) and who did them?

**A.** Yes. Anything an organiser does for someone else, or to a trip, is recorded with who and when, and organisers can read it at `GET /log`. When a member says "I never dropped out", someone has to be able to check.

**Q34.** Who will run this service day to day (a volunteer with little technical skill?), and is simple backup and restore of DATA_DIR acceptable, such as copying the folder while the server is stopped?

**A.** What matters is that an organiser can take everything out as one JSON file with `GET /export`, and a new server can start from it with `IMPORT_FILE`. The club must be able to leave.

**Q35.** How long should outbox email files, login tokens and old trip and signup history be kept, and is there any privacy or data-deletion expectation for members' phone numbers and emails?

**A.** I haven't thought about that. Your call.

**Q36.** Should the server write a plain-text log of requests and errors (to stdout or a file under DATA_DIR), and is there a log retention preference?

**A.** That's up to you.

**Q37.** Beyond PORT, DATA_DIR and ORGANISER_EMAIL, do you expect later configuration such as real SMTP sending, a base URL for login links or the club name, so email delivery should be a replaceable piece with settings read from the environment?

**A.** Yes, the club will move to a mail service later. Make the sender swappable with a `MAIL_SENDER` setting naming a Python module with `send(message)`, and by default write to the outbox.

**Q38.** What would make you call this wrong in the first week: what is the worst thing that could go wrong for your members or organisers, such as someone wrongly left off a trip, a missed or duplicated email, or a phone number leaking?

**A.** An empty seat on a full trip is the worst thing. Close behind is a member who thought they were going and was never told otherwise. Ask me about specifics.

**Q39.** The client said a member offered a place has status 'offered': is there an offer step where a promoted person must accept, or does the first waiting person simply get the place at once? If there is an offer, how long do they have to accept and what happens when it runs out?

**A.** Normally there's no offer step. The first person waiting simply gets the place and is emailed. In the last 24 hours before a trip it's different: everyone waiting is emailed, and the first to accept with `POST /trips/{id}/accept` gets it. Someone moved up an hour before might never see it, and the seat would go empty. How long an offer stays open I haven't thought about. Your call.

**Q40.** Which timezone is the 09:00 'club time' for reminders (for example Europe/London), and should it follow daylight saving? If system tz data is unavailable, is a fixed UTC offset in config.json acceptable? If a trip's start moves, should the reminder still go at 09:00 club time two days before the new start?

**A.** The club's own zone, set once as `timezone` in `config.json` with an IANA name, `Europe/London` if absent, so it follows the clocks. 9:00 has to mean 9:00 to everyone. If the time zone can't be worked out, the server should refuse to start with one plain line rather than quietly fall back to something else, so no fixed offset. A trip being moved I haven't thought about. Your call.

**Q41.** Which events should email whom (for example signup confirmed, waitlisted with position, promoted, dropout confirmed, trip changed, trip cancelled, member removed freeing places)? Should organisers also get any notices, which events should NOT email, and is a short plain note for each fine or do you want specific wording? If an email can't be sent (the MAIL_SENDER module fails), should the signup or change still stand, with the email retried until it goes out?

**A.** Plain text mail, with replies going to the trip's contacts by name, never a no-reply address. Ask me about specifics on which events. Organiser notices and which events stay quiet I haven't thought about. Your call. A short plain note is fine to start, because the wording lives in the `templates/` files and the secretary will reword them. If sending fails, the sign-up or change still stands. The failed mail is kept and organisers can list it at `GET /mail/failures`. Retrying I haven't thought about.

**Q42.** Who are the 'trip's contacts' that replies go to by name: the organiser who created the trip, all organisers, named people set when the trip is created, or a club address from config.json? Should the trip carry a contact field the contract doesn't have yet?

**A.** Each trip has `contacts`, a list of organiser member ids that starts as the organiser who made it and can be changed with `PATCH /trips/{id}`. Replies go to all of them. If none is left, replies go to `club_contact` in the config.

**Q43.** When an organiser changes a trip's start time (for example to a later date after the reminder went out), should everyone going or waiting be emailed, and should people who already had a reminder get a fresh one for the new time, or should only those who haven't had one get a reminder?

**A.** I haven't thought about that. Your call.

**Q44.** What should GET /export contain (members, trips, signups, waiting order, audit log, sent-reminder records, and also phones, emails, sessions and login tokens) so a new server starting from IMPORT_FILE won't re-send reminders or lose anyone's place? Who may read GET /export and GET /log, and should they show phone numbers and emails in full? Should IMPORT_FILE be used only when DATA_DIR is empty (refuse to start, or replace data, if it isn't), and should a damaged or incomplete import file stop the start with a clear error and change nothing?

**A.** Everything, as one JSON file, including the organiser log and the failed mail, so a new server started with `IMPORT_FILE` has the same trips, members, places and waiting order. The club must be able to leave. Only organisers can read `GET /export` and `GET /log`. A bad import file means the server prints one plain line and exits with a non-zero status, never a silent fallback. Showing phones in full, sessions and tokens, and a `DATA_DIR` that isn't empty I haven't thought about. Your call.

**Q45.** Can organisers sign up for trips and appear in going lists like any member (for example when they lead the walk)? Should an organiser also be able to sign a member up or drop them out on the member's behalf, since the log mentions things organisers do for someone else?

**A.** Organisers signing up themselves I haven't thought about. Your call. Yes, an organiser can sign a member up or drop them out on their behalf by sending `member_id` in the body, and the member is emailed. Some members phone. A member can't do that for someone else.

**Q46.** What are the smallest and largest number of places a trip may have (can it be 0, is there a cap such as 100)? May an organiser create a trip with a start time already in the past, or move a start to a past time? If an organiser's screen sends the same new trip twice (same title and start time), should the second be refused as a duplicate?

**A.** I haven't thought about that. Your call. Whatever you refuse just needs a plain-sentence `message`.

**Q47.** When an organiser removes a member: if the trip has already started, is their record kept as is, and should they be silently taken off waiting lists of future trips (positions closing up)? Should they lose login links and sessions at once, and should an organiser be able to bring a member back (same id and history, without old places)?

**A.** They're switched off, not deleted, so past trips still show them as they were. They can't log in any more, links and sessions included. Taking them off waiting lists and bringing someone back I haven't thought about. Your call.

**Q48.** When a trip is cancelled, should reminders stop, signup and dropout be refused with a clear message, and a repeated cancel be a harmless 200 with no second round of emails? Should a trip cancelled by mistake be restorable? Which status codes should refused actions use (I propose 409 for a started trip, 401 for unauthenticated, 403 for a member calling organiser calls)?

**A.** I haven't thought about any of that, the status codes included. Your call. Every refusal does need a `message` a member could read.

**Q49.** Should members be able to view or edit their own name, phone and email, and may organisers list all members (with phones) and edit them? Can POST /members create another organiser, can an organiser demote or remove another (refusing the last remaining organiser), and should a demoted organiser keep their session but lose organiser rights immediately?

**A.** Only organisers see phone numbers. The rest of that I haven't thought about. Your call.

**Q50.** A member without a place sees only a count of those going: should that count, and places_taken, include the member themselves, and may a waiting member see places_taken and places so they know the trip is full?

**A.** A member without a place isn't going, so they're not in that count. Whether a waiting member sees `places_taken` and `places` I haven't thought about. Your call.

**Q51.** Is there a limit on how many login links can be requested for one email address (for example 5 per hour), what should happen after that, and should the response look the same to strangers? Also, what club name and sign-off should emails use (or should I use a placeholder in a template), and should the login email mention that the link lasts seven days?

**A.** At most 3 links per address per hour, counting requests for addresses that aren't members too. After that, no mail is sent, but the reply looks exactly the same, to members and strangers alike. It stops someone filling a member's inbox. The club name is `club_name` in `config.json`. The sign-off and mentioning the seven days I haven't thought about. Your call.
