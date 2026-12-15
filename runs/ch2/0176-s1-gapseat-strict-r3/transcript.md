# Questions put to the client, and the client's answers

**Q1.** When a place frees up (someone drops out or an organiser raises the number of places), should waiting people be promoted automatically in order and emailed, or should an organiser confirm each promotion? Should a promoted person get a limited time to confirm?

**A.** Automatically, in order, and they're emailed. No confirming, it's fair and no work for the organiser. Raising the places works the same way: waiting people move up by the normal rules, with mail. The exception is the last 24 hours before a trip: then everyone waiting is emailed and the first to accept with `POST /trips/{id}/accept` gets it, because someone moved up an hour before may never see it.

**Q2.** When an organiser lowers places below the number already going, should existing members keep their places (trip is over-full until people drop out), should the most recent sign-ups move to the waiting list, or should the change be rejected?

**A.** Everyone keeps their place. The trip is over-full, takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q3.** If the server stops, restarts or crashes mid-request, must all trips, sign-ups, waiting lists, sessions, pending login tokens and queued/sent emails survive exactly, with reminders neither duplicated nor lost?

**A.** A sign-up that was confirmed must survive the server being killed, because a lost sign-up strands someone. Each reminder is sent exactly once, restart or no restart. Beyond that, sessions and tokens, I haven't thought about it. Your call.

**Q4.** What should happen if two people sign up for the last place at the same moment? Is it fine for the server to process requests one at a time so a trip is never over-filled?

**A.** Exactly one of them gets it and the other goes on the waiting list, in order. A double-booked seat strands someone. How you make that happen is up to you.

**Q5.** How long should a login link stay valid, and should it be single-use? If a member requests a new link while an earlier one is unused, should the earlier one stop working?

**A.** Seven days, and it can be used more than once. Members open mail days late and click twice, and nothing here is worth stealing. Whether an earlier link stops working when a new one is asked for, I haven't thought about that. Your call.

**Q6.** How long should a session last before the member must log in again?

**A.** 90 days. They shouldn't have to keep logging in.

**Q7.** Should POST /login/request for an email that is not a member return the same 200 reply and send nothing, so outsiders cannot learn who is a member?

**A.** Yes. Same reply whether or not they're a member, and a stranger's address gets no mail and no account. Otherwise anyone could find out who's in the club.

**Q8.** Should there be a limit on login-link requests per email or per client (e.g. 5 per hour) to stop email flooding?

**A.** At most 3 link requests per email address per hour, and addresses that aren't members count too. The fourth sends nothing but gets the same reply. Per client I haven't thought about. Your call.

**Q9.** Is signing up open from the moment a trip is created, or at a set opening time? Does sign-up/drop-out close at some point before the trip (a deadline), or stay open until it starts? Is a deadline likely to be added later?

**A.** It stays open until the trip starts. Nobody signs up for a trip that has started. I haven't thought about an opening time or a deadline. Your call.

**Q10.** Should signing up to a trip that has started or been cancelled, or that the member is already on, be refused with an error (or a harmless repeat for a duplicate)? Should dropping out of a trip you are not on be refused or quietly succeed?

**A.** Signing up to a trip that has started is refused. Signing up when you're already on it, or dropping out when you're not, just succeeds and gives back where they stand, with a 200. They click twice, and an error makes them phone. Cancelled trips I haven't thought about. Your call.

**Q11.** When a trip is cancelled, should everyone going or waiting be emailed, and should the cancelled trip stay visible to members, marked as cancelled?

**A.** Yes to both. It stays in the list with `cancelled: true`, and everyone signed up or waiting is emailed. A trip that vanishes makes people phone.

**Q12.** If an organiser changes a trip's start time, should going and waiting members be emailed, and should reminders be rescheduled (including a second reminder if one was already sent)?

**A.** I haven't thought about that. Your call.

**Q13.** How long before a trip should the reminder be sent (e.g. 24 or 48 hours), should it go to going members only, and might the lead time need to differ per trip or be configurable later?

**A.** One reminder, 2 days before at 09:00 club time, only to people with a place, and it says how to drop out. Two days gives time to fill a freed place before the last-24-hours rule starts. The days and hour are `reminder_days` and `reminder_hour` in `config.json`, because the committee will argue about them.

**Q14.** If a trip is created or moved so its start is already inside the reminder window, or someone signs up after the reminder time has passed, should they get a reminder immediately or only the confirmation email?

**A.** If someone gets a place after the reminder time has passed, they get the reminder at once, one time.

**Q15.** If the server was down when reminders came due, or the clock in now.txt jumps past several reminder times, should missed reminders be sent on the next tick as long as the trip has not started?

**A.** Yes. Each reminder is sent exactly once, whatever the restarts or clock jumps.

**Q16.** When an organiser removes a member (DELETE /members/{id}), should their places and waiting spots be released immediately (promoting waiting people), future sign-ups removed, sessions stop working, and the member be emailed?

**A.** They're switched off, not deleted, so they can't log in. Their places on future trips are freed and passed on the normal way. Past trips still show them. They get no mail.

**Q17.** Can organisers create other organisers (POST /members with organiser true) and remove other organisers? Should an organiser be blocked from deleting themselves or the last remaining organiser?

**A.** I haven't thought about that. Your call.

**Q18.** Can organisers also sign up for trips as ordinary members?

**A.** I haven't thought about that. Your call.

**Q19.** Can organisers sign up or remove a member from a trip on that member's behalf (e.g. people without email access)?

**A.** Yes. Some members phone. The organiser sends `member_id` in the sign-up or drop-out (and `guest_name` if needed), and the member is emailed. A member can't do that for someone else.

**Q20.** Should members see who else is going (names only), only counts, or nothing beyond places_taken, with names and phones organiser-only? Should a member see their own status (going / waiting with position / not signed up) in the trip reply?

**A.** A member with a place sees the others going as first name and initial, like "Mary O.", in a `going` list. A member without a place sees only how many are going. Full names and phone numbers are for organisers only, because phone numbers must not get around. And yes, they see their own state under `me`, with `status` going, waiting, offered or none, and `position` when waiting. They don't see how long the waiting list is.

**Q21.** Should past (already started) and cancelled trips appear in GET /trips for members, and do you want filters (upcoming only, by date) for the front-end?

**A.** Past trips are left out unless asked for, soonest first. Cancelled ones stay in the list marked cancelled. Filters beyond that, I haven't thought about. Your call.

**Q22.** Which events should trigger an email besides login and reminders (sign-up confirmed, waitlisted, promoted, waiting-position changes, drop-out confirmed, trip cancelled or changed, member removed, organiser notifications such as trip full or drop-out), and should these be easy to switch off per event type?

**A.** The one that matters is that anyone moved up from the waiting list gets an email, so nobody misses a place they've been given. Ask me about specifics.

**Q23.** If an email cannot be written (disk full or DATA_DIR unwritable), should the action still go through with the email retried later, or should the whole action fail?

**A.** The action still goes through. A sign-up must not be lost because mail is broken. The failed mail is kept and organisers can list them with `GET /mail/failures`.

**Q24.** What time zone should dates in emails use (e.g. Europe/London), is English-only fine, should the club be able to edit email wording without code changes (templates), and may I keep emails to minimal information (no phone numbers or other members' details)?

**A.** The club's own time zone, set once as `timezone` in `config.json`, `Europe/London` if not set, so 9:00 means 9:00. Wording goes in files under `templates/`, one per kind of mail, because the secretary will want to reword them. English and what goes in the emails, I haven't thought about. Your call.

**Q25.** When an organiser adds a member whose email is already on the list (ignoring case), should it be refused, and can a removed member's email be added again later as a new person?

**A.** Refused. Every member has their own address, compared ignoring case and spaces. Re-adding a removed member's address, I haven't thought about that. Your call.

**Q26.** Should a new member get a welcome email with a login link, or should an organiser just tell them to request one?

**A.** I haven't thought about that. Your call.

**Q27.** Can members edit their own name/phone or only organisers? Do organisers need calls to list all members or edit a member's details (e.g. a changed email)?

**A.** I haven't thought about that. Your call.

**Q28.** Is a logout call needed, and may one member be logged in on several devices at once?

**A.** I haven't thought about that. Your call.

**Q29.** What are valid trip values (can places be 0, is there a maximum, can a trip be created or moved into the past)? Is there any limit on how many trips a member can be signed up for, or a rule against overlapping trips?

**A.** I haven't thought about that. Your call.

**Q30.** Can members bring guests or friends (plus-ones) who take extra places, or is it always one place per member?

**A.** One guest per trip, named, and they take a place. Partners come along, and more than one crowds members out. Send `guest_name` with the sign-up, and that booking counts 2 in `places_taken`.

**Q31.** Can a cancelled trip be reinstated, and can an organiser permanently delete a trip or only cancel it so history stays?

**A.** I haven't thought about that. Your call.

**Q32.** If a member drops out and signs up again, should they go to the back of the queue with no memory of their earlier place?

**A.** Yes, back of the queue.

**Q33.** Do trips have a minimum number of people, with a warning or automatic cancellation if too few sign up?

**A.** I haven't thought about that. Your call.

**Q34.** Should organisers be able to see a trip's roster after it has finished or been cancelled, and should actual attendance or no-shows be recorded, or is that outside this service?

**A.** I haven't thought about that. Your call.

**Q35.** How long should member data (phone, email, trip history) and old data (outbox files, expired tokens/sessions) be kept, and is plain unencrypted storage under DATA_DIR acceptable? Should a deleted member's data be fully erased?

**A.** A removed member isn't erased. They're switched off, and past trips still show them, because the club wants its history. The rest I haven't thought about. Your call.

**Q36.** Do you want a log of server activity (requests, errors, emails queued) and an audit log of organiser actions (creating/deleting members, cancelling trips) that organisers can see?

**A.** Yes for organiser actions. Anything an organiser does for someone else or to a trip is recorded with who and when, readable at `GET /log`. When a member says "I never dropped out", someone has to be able to check. A server activity log is up to you.

**Q37.** Is the roster expected to grow beyond ~200 or move to a different store later, and might you want other notification channels (SMS, push) so the delivery channel should stay pluggable?

**A.** How mail is sent must be swappable by a setting: `MAIL_SENDER` names a Python module with `send(message)`, and the default writes to the outbox. The club will move to a mail service later. The rest I haven't thought about. Your call.

**Q38.** Will organisers need finer permissions later (per-trip organisers, read-only organisers), and should trips accept and store extra fields later (location, description, price, meeting point, gear list)?

**A.** No per-trip organisers. Any organiser can do anything on any trip. Each trip has `contacts`, chosen from the organisers, who get the replies. The rest I haven't thought about. Your call.

**Q39.** When a waiting person's booking needs 2 places (member plus guest) but only 1 is free, should they be skipped in favour of the next single person, should the queue hold until 2 places are free, should the booking be refused, or should the member go in alone? Does the same apply to a place accepted in the last 24 hours?

**A.** They're skipped, and the next person who needs one place gets it, because an empty seat is worse than a skipped turn. The pair stays first in line and moves up when two places are free. Inside the last 24 hours it's first to accept with `POST /trips/{id}/accept` instead.

**Q40.** Guests: when a member with a guest drops out, do both places go together, or can they drop only the guest and keep their own place? Can a member add or remove a guest after signing up without losing their queue position? Should guest names be visible to other members or only to organisers (and kept out of other members' emails)? Is the one-guest limit and 'guest counts 2' rule fixed, or should the guest limit be a setting?

**A.** The guest leaves when the member leaves, so both places go together, and a guest never holds a place alone. Dropping just the guest, and whether adding or removing one changes their place in the queue, I haven't thought about. Your call. Organisers see the guest as `guest_name` in their `going` and `waiting` lists. What other members see of guests I haven't thought about. Your call. The limit is a setting, `guest_limit` in `config.json`, 1 unless changed, because the committee will argue about it.

**Q41.** Last-24-hours accept flow: does an offer stay open until someone accepts or the trip starts, or does it expire after a set time? Should the others who were emailed be told when the place is taken, or just get a refusal when they try to accept? What happens to people already 'offered' by normal promotion before the window began, and does this flow apply to places freed by a drop-out and by raised places alike?

**A.** It stays open until the trip starts. If the place is still empty `empty_place_alert_hours` before the start, 6 unless changed, the trip's contacts are emailed. As soon as someone takes it, everyone else who was offered it is emailed that it's gone, and anyone who tries to accept after that is told plainly the place has gone. An offer already being held when the last 24 hours start gives way to the first-to-accept rule. Whether places freed by raising the number behave the same in the last 24 hours, I haven't thought about. Your call.

**Q42.** What exactly does `me.status` 'offered' mean: does every waiting person see 'offered' while a place is open, does it apply only to the last-24-hours accept flow, and does an offered person still count as waiting (with a position) until they accept?

**A.** 'Offered' means a place has been put to them and they can take it with `POST /trips/{id}/accept`. In the last 24 hours that's everyone waiting, because they're all emailed. Before that it's a member with a guest who is being held a single place. Whether an offered person still shows a position, I haven't thought about. Your call.

**Q43.** Is the 24-hour window a fixed number or a setting in config.json (like reminder_days)? Should the accept email contain a link or token that works without logging in, or must the member be logged in to call POST /trips/{id}/accept (the email would then just tell them to accept in the app)?

**A.** It's a setting, `late_window_hours` in `config.json`, 24 unless changed, because the numbers will be argued about. Whether the accept email works without logging in, I haven't thought about. Your call.

**Q44.** When an organiser changes a trip's start time, should going and waiting members be emailed, and should unsent reminders be rescheduled (with no second reminder if one was already sent, unless the new reminder time is later)? If the move makes the 24-hour rule apply to people already waiting, should they switch to first-to-accept mode with an email? When the start time moves or places are lowered while people are waiting and no one is on offer, is it fine to leave the waiting list as it is?

**A.** I haven't thought about that. Your call.

**Q45.** Who are a trip's `contacts`: are they a list of organiser member ids set at creation and editable via PATCH, is at least one required, what is the default if none are given, and which events (sign-ups, drop-outs, waiting-list changes) should be emailed to them?

**A.** `contacts` is a list of organiser member ids, set with `PATCH /trips/{id}`, and it starts as the organiser who made the trip. Replies to trip mail go to all of them. If none are left, replies go to the `club_contact` address in the config, so none are required. Which events they're emailed about, I haven't thought about. Your call.

**Q46.** When an organiser signs up or drops out a member on their behalf (member_id), should the same rules apply as for a member sign-up (a full trip means the waiting list), should the roster and GET /log record which organiser acted, and should the member's email say an organiser did it? Should a `guest_name`-only booking be possible for someone with no member account?

**A.** The same rules apply, so a full trip means the waiting list. It's recorded with who did it and when, readable at `GET /log`, because when a member says 'I never dropped out' someone has to be able to check. Whether the member's email says an organiser did it, I haven't thought about. Your call. No booking without a member: only members can be signed up, and a guest never holds a place alone.

**Q47.** Organisers: may an organiser remove or demote another organiser or themselves, and should removing the last remaining active organiser be refused? Can organisers also sign up for trips as ordinary members?

**A.** I haven't thought about either of those. Your call.

**Q48.** Removed members: should a removed member's email be allowed to be added again later as a brand-new member with no link to the old history, or refused with a reactivate call for the old record instead? Should removal immediately end their sessions and unused login links, and should login/request for their address then send nothing?

**A.** Re-adding a removed member's address, I haven't thought about. Your call. A removed member is switched off and can't log in from then on. A link request for their address gets the same reply as anyone else's.

**Q49.** Cancelled and past trips: should a cancelled trip reject further sign-ups, drop-outs and accepts with an error? Should organisers still see the full roster and phone numbers of cancelled and past trips (and see them in GET /trips by default), should members see past trips only through a query parameter (and what should it be called), and should members be unable to see anyone's details for trips they are not on?

**A.** What a cancelled trip does with sign-ups, drop-outs and accepts, I haven't thought about. Your call. The same goes for what organisers see of past and cancelled trips, and for the name of the setting that shows past trips. A member who isn't going on a trip sees only how many are going, never names or phone numbers.

**Q50.** Failed emails (unwritable outbox or MAIL_SENDER error): should they be retried automatically (e.g. every minute) or only listed in GET /mail/failures for an organiser to handle by hand? Who may read GET /mail/failures and GET /log, and may they hold email bodies? I assume organisers only, and that neither stores login tokens or links.

**A.** The failed mail is kept, and organisers can list it at `GET /mail/failures`. Retrying it, and what those lists hold, I haven't thought about. Your call. Both `GET /mail/failures` and `GET /log` are for organisers only.

**Q51.** Config and templates: if config.json or a template file is missing or broken (bad timezone, unparseable JSON, unknown placeholder), should the server refuse to start or fall back to built-in defaults? Should settings (reminder_days, reminder_hour, timezone) be reread each time and reschedule unsent reminders? May templates use simple named placeholders such as {trip_title}, {start_time}, {name}, and may I fix the mail `kind` words (e.g. 'promoted', 'signup', 'cancelled', 'removed') and name template files one-to-one after them?

**A.** A broken `config.json` or an unknown time zone means the server refuses to start. It prints one plain line and exits with a non-zero status, and it never quietly falls back. A missing file is fine, because every key is optional and has a default. Broken templates I haven't thought about. Your call. Settings are read at start. Placeholder style and the mail kind names, I haven't thought about. Your call.

**Q52.** Login and sessions: should a new login link request invalidate earlier unused links, or may all stay valid for their 7 days? May sessions work on several devices with a POST /logout call, and may I store login and session tokens only as hashes? Should a new member automatically receive a welcome email with a login link when an organiser adds them, or only when they request one?

**A.** Whether a new link stops the earlier ones, logout, several devices and a welcome email, I haven't thought about. Your call. Hashing the tokens is up to you.

**Q53.** Data and API shape: what are valid trip values (`places` a positive whole number, a maximum, starts_at in the future at creation, or trips moved into the past)? May I store and return extra fields on POST/PATCH /trips unchanged, keep the waiting list unlimited for now, and keep the audit log append-only with a free-form `details` object? May I add organiser-only GET /members and PATCH /members/{id} to the API? Is SQLite acceptable for storage, or do you want human-readable JSON files under DATA_DIR that the club can back up by copying? Is it fine that DATA_DIR is created with mode 0600/0700 and the server binds only to 127.0.0.1 with TLS left to a proxy?

**A.** Valid trip values, extra fields, the waiting-list limit, the log format and member list or edit calls, I haven't thought about. Your call. SQLite or JSON files is up to you, as long as an organiser can take everything out as one file with `GET /export`. File permissions and binding are up to you too.
