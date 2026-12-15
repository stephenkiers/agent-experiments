# Questions put to the client, and the client's answers

**Q1.** When someone drops out of a full trip and people are waiting, should the first waiting person automatically get the place (with an email), or must an organiser or the member approve or confirm it (for example an offer with a time limit)? Might this policy change later?

**A.** The first person waiting gets the place automatically and is emailed. It's fair and it's no work for the organiser. Whether that changes later, I haven't thought about that. Your call.

**Q2.** If an organiser reduces a trip's places below the number already going, should existing members keep their places (over-booked, nobody removed), should the last to sign up be moved to the top of the waiting list, or should the change be refused? Could this rule change?

**A.** Nobody is removed. The trip is just over-full and takes no more sign-ups, and the organiser sorts it out, because the tool doesn't throw anyone off a trip by itself. Whether that could change, I haven't thought about that. Your call.

**Q3.** When an organiser increases a trip's places, should waiting people be promoted automatically in order and emailed?

**A.** Yes. They move up by the normal rules and get an email.

**Q4.** How long should a login link and a session stay valid, and should a login link be single-use? May these be configurable (for example by environment variables) with sensible defaults, and might they change later (longer sessions, remembered devices)?

**A.** A login link works for 7 days and can be used more than once, and staying logged in lasts 90 days. Members open mail days late and click twice, and nothing here is worth stealing. As for making them configurable or changing them later, I haven't thought about that. Your call.

**Q5.** Should only members already added by an organiser be able to log in (no self-registration)?

**A.** Yes. Only people an organiser has added can log in or sign up, and adding them is `POST /members`, for organisers only. Open sign-up invites strangers on to trips.

**Q6.** Should POST /login/request reply identically (200, no email sent) whether or not the email belongs to a member, so outsiders cannot discover who is a member?

**A.** The reply should be identical, yes, the same status and body either way, so nobody can find out who's in the club. But a real member does get their link emailed. Only a stranger gets no mail.

**Q7.** Should the server rate-limit login requests per email and per client (for example one per minute or 5 per hour, with a 429 reply) to prevent email flooding and token guessing?

**A.** At most 3 login links per email address per hour, to stop someone filling a member's inbox. Don't send a 429, though. The reply looks exactly the same, it just sends no mail. Per client, I haven't thought about that. Your call.

**Q8.** How long before the trip should the reminder be sent (for example 24 or 48 hours), and should it go only to members who are going, not those waiting? Will there later be several reminders or per-member preferences, so the schedule should be configurable?

**A.** One reminder, 2 days before at 09:00 club time, and only to people with a place. It should say how to drop out, because two days gives time to fill a freed place. Yes, keep it configurable as `reminder_days` and `reminder_hour` in `config.json`. Several reminders or per-member preferences I haven't thought about. Your call.

**Q9.** If a reminder time has already passed (the clock jumped forward, the server was down, or a member signed up or was promoted after the reminder time) but the trip has not started, should a late reminder still be sent, exactly once per person per trip and never duplicated after a restart?

**A.** Yes. Each reminder goes out exactly once, even across restarts and clock jumps. Someone who gets a place after the reminder time is sent it at once, one time.

**Q10.** If a trip's start time is changed after reminders were sent or scheduled, should reminders be rescheduled to the new time, and should going and waiting members be emailed about the change?

**A.** I haven't thought about that. Your call.

**Q11.** When a trip is cancelled, should everyone going or waiting be emailed?

**A.** Yes, everyone signed up or waiting gets an email. A trip that changes without a word makes people phone.

**Q12.** Should GET /trips list past and cancelled trips for ordinary members, marked for example with a cancelled flag, or only upcoming active trips?

**A.** Cancelled trips stay in the list marked `"cancelled": true`, because a trip that vanishes makes people phone. Past trips are left out unless asked for.

**Q13.** When an organiser removes a member (DELETE /members/{id}), should their places on future trips be released (promoting waiting people), their sessions and login links be revoked immediately, and their past sign-up history be kept for reporting?

**A.** Switch them off, don't delete them. They can't log in, their places on future trips are freed and passed on to whoever is waiting, and past trips still show them. The club wants its trip history.

**Q14.** Which events should trigger an email: confirmed place, put on waiting list, promoted, dropped out, trip changed, trip cancelled, removed from a trip, login? Should any be left out, should organisers also get emails (trip full, late dropout, daily summary), should email wording or language be editable by non-developers (templates), and is email the only channel now or should sending be replaceable (SMS, push, real SMTP)?

**A.** The one that matters most is that someone moved up from the waiting list gets an email. Ask me about specifics. Emails to organisers like trip full or a daily summary, I haven't thought about, so that's your call. The wording should live in files under `templates/`, one per kind of mail, so the secretary can change it without touching code. Sending should be swappable by a setting, `MAIL_SENDER`, naming a Python module with `send(message)`, because we'll move to a mail service later.

**Q15.** Should signing up for a trip that has already started or been cancelled, signing up twice, dropping out when not signed up, or setting places below 1 be refused with a clear 4xx error? Should sign-up close at some point before the trip (a deadline), and should a repeat sign-up return an error or just the current status?

**A.** A trip that has started is refused. Signing up twice, or dropping out when you're not on the trip, isn't an error. It returns 200 with the current state, because they click twice and an error makes them phone. Cancelled trips, places below 1 and a sign-up deadline I haven't thought about. Your call.

**Q16.** Can organisers sign members up for, or remove them from, a specific trip on their behalf, or only manage trips and the members list?

**A.** Yes, an organiser can sign a member up or drop them out on their behalf, passing `member_id`, and the member is emailed. Some members phone.

**Q17.** Can organisers create other organisers (POST /members with organiser true) and promote or demote them via the API? Can an organiser delete themselves or the last remaining organiser (planned: refuse)? Will more roles be needed later (trip leader, read-only treasurer)?

**A.** I haven't thought about that. Your call.

**Q18.** Should regular members see who else is going or waiting on a trip (even just names), or only counts, with names, phones and emails visible to organisers only?

**A.** A member with a place sees the others going as first name and initial, like "Mary O.", in a `going` list. A member without a place sees only how many are going. Nobody but organisers sees the waiting list, full names or phone numbers, because phone numbers must not get around.

**Q19.** Should GET /trips and GET /trips/{id} include the caller's own status for each trip (going, waiting with position, or none) so screens can show 'my trips'?

**A.** Yes, on `GET /trips/{id}` a member gets `me` with a status of going, waiting, offered or none, plus their `position` when waiting. That way they can see where they stand. For the list call, I haven't thought about it. Your call.

**Q20.** Should organisers see members' email addresses on trips, or only name and phone as the contract lists? Should a GET /members call exist for organisers even though the contract does not list it?

**A.** I haven't thought about that. Your call.

**Q21.** What validation applies when creating trips: can the start time be in the past, can places be zero, what is the maximum number of places? Should a member be able to sign up for two trips that overlap in time, or should that be blocked or warned about?

**A.** I haven't thought about that. Your call.

**Q22.** If a member who dropped out signs up again, do they go to the back or the front of the waiting list, and does leaving the waiting list simply remove them and renumber the others?

**A.** They go to the back. Leaving just takes them off, and the others' positions close up with no gaps.

**Q23.** Should members be able to change their own name, phone or email, or see or delete their own data, or only organisers? Should a login email change be allowed at all?

**A.** I haven't thought about that. Your call.

**Q24.** Are email addresses compared ignoring case and surrounding spaces (Anna@x.org equals anna@x.org)? Can the same email be added twice, or re-added after the member was deleted?

**A.** Yes, compare them ignoring case and spaces. A second member with the same address is refused, because every member has their own. Re-adding after removal I haven't thought about. Your call.

**Q25.** Should phone numbers and names be validated (required, length limit, phone format) or stored exactly as given? Are overseas numbers expected?

**A.** I haven't thought about that. Your call.

**Q26.** Must trips, signups, waiting lists, sessions, login tokens and pending reminders all survive a restart or crash? Is it fine to hold the whole data set (about 200 members, a few dozen trips) in memory, persisted under DATA_DIR with atomic writes and a single lock so two people cannot take the last place?

**A.** A confirmed sign-up must survive the server being killed. If two people ask for the last place at once, exactly one gets it, because a double-booked seat or a lost sign-up strands someone. How you hold the data is up to you.

**Q27.** Which time zone and format should times in email text use (for example Europe/London, 'Saturday 3 May, 09:00')?

**A.** The club's own time zone, set once as `timezone` in `config.json` with `Europe/London` if it's absent, and times written as 24-hour HH:MM. Everyone's in one place, so 9:00 must mean 9:00.

**Q28.** Will another program pick up and delete the files in outbox/, or do they pile up? Is it OK to write each file atomically with names that sort in send order, and should I ever delete old ones myself?

**A.** I haven't thought about that. Your call.

**Q29.** How long should past trips, signups, old outbox emails, expired tokens and sessions be kept (indefinitely, or purged)?

**A.** I haven't thought about that. Your call.

**Q30.** What happens if ORGANISER_EMAIL changes on a later restart (add as an additional organiser or ignore)? What name and phone should the first organiser have? Is the fixed https://club.example base URL in login links correct, or should it be configurable?

**A.** I haven't thought about that. Your call.

**Q31.** If the clock moves backwards or now.txt is briefly missing or unreadable, should the server fall back to real system time and never send a reminder twice, or wait for the file to return?

**A.** I haven't thought about that. Your call.

**Q32.** Should the server keep a log of what it did, including failed email writes, and where should it go (planned: stderr and a file under DATA_DIR)?

**A.** If a mail fails, the action still succeeds and the failed mail is kept. Organisers can list failures with `GET /mail/failures`, because a sign-up mustn't be lost just because mail is down. Where your own log goes is up to you.

**Q33.** Who backs up DATA_DIR and how (copying while running, or stopping first)? Do organisers need an export of attendees, such as a CSV per trip?

**A.** Backups I haven't thought about. An organiser should be able to take everything out as one JSON file with `GET /export`, and a new server can start from it with `IMPORT_FILE`. The club must be able to leave.

**Q34.** Are there privacy rules (such as GDPR) requiring members' name, phone and email to be fully erased on deletion, or stricter than storing them unencrypted in DATA_DIR files and outbox emails?

**A.** A removed member is switched off, not erased, because the club wants its trip history. Beyond that, I haven't thought about it. Your call.

**Q35.** Will only one server process ever run against a DATA_DIR (should a second refuse to start)? Which Python 3 version is on the host, and does the machine stay on all the time so reminders and the 2-second timing work?

**A.** That's up to you.

**Q36.** Which trip rules are likely to change (sign-up deadline, maximum waiting list length, per-member limits, guests, trip types)? Will the front-end need extra fields on members or trips (location, cost, meeting point, dietary info), so I should keep rules configurable and store extra fields rather than a fixed schema?

**A.** Keep the club's numbers out of the code, in `DATA_DIR/config.json`: things like the late window, the guest limit and the reminder timing. They'll be argued about at the next committee meeting. Extra trip or member fields I haven't thought about. Your call.

**Q37.** Is storage likely to outgrow files under DATA_DIR (SQLite or a database, growth beyond about 200 members), and will the API need versioning (such as /v1), or should endpoints stay exactly as in CONTRACT.md?

**A.** That's up to you.

**Q38.** Your config mentions a 'late window'. What should it do when a member drops out inside it: refuse the drop-out, allow it but flag it to organisers, or allow it with a note? And how many hours or days is 'late' to start with?

**A.** None of those. The drop-out is allowed as normal, but inside the late window the freed place isn't handed out automatically. Everyone waiting is emailed and the first to accept gets it with `POST /trips/{id}/accept`, because someone moved up an hour before may never see the email and the seat goes empty. It starts at 24 hours, kept as `late_window_hours` in `config.json`.

**Q39.** You mentioned a 'guest limit'. Is it part of this first version? If so, can a member bring guests who take places, how many each, and how does a guest appear in signup, the going list and the waiting list? If not, can I leave guests out?

**A.** Yes, it's in. A member may bring one guest per trip, `guest_limit` 1 in the config, because partners come along and more than one would crowd members out. The guest is named with `guest_name` in the sign-up body and takes a place, so that booking counts 2 in `places_taken`. In an organiser's `going` and `waiting` lists the entry carries `guest_name`. Don't leave guests out.

**Q40.** Your `me` status includes 'offered', but promotion from the waiting list is automatic. Is there any case where a place is offered and the member must accept it (a time-limited offer), or should 'offered' never be used?

**A.** Yes, it's used. In the last 24 hours before a trip a freed place isn't given automatically. Everyone waiting is emailed and offered it, and the first to accept with `POST /trips/{id}/accept` gets it and is told `{"status": "going"}`. Someone moved up an hour before may never see it, and the seat would go empty.

**Q41.** Which events should email the affected member: their own confirmed sign-up, being put on the waiting list (with position), promotion from the waiting list, their own drop-out, removal from a trip by an organiser, and a change of trip title or start time? Should promotion (including when places are raised or a member is removed) use the same 'you now have a place' email, with the reminder sent at once if the reminder time has already passed?

**A.** Promotion gets an email, and that includes when places are raised or a removed member's place is passed on. When an organiser signs someone up or drops them out on their behalf, the member is emailed. Whether promotion uses one shared wording, and mails for your own sign-up, going on the waiting list, your own drop-out or a change of title or time, I haven't thought about. Your call. And yes, if someone gets a place after the reminder time, the reminder goes to them at once, one time.

**Q42.** Should organisers be emailed when someone drops out inside the late window, when a trip becomes full, or when a waiting-list member is promoted? Please answer yes or no to each, or say none for now.

**A.** I haven't thought about any of those three. Your call.

**Q43.** Who can see what? Should organisers see members' email addresses (on trips and via a GET /members list), or only name and phone as the contract lists? Can a member view or edit their own name, phone and email? Should the waiting 'position' be visible only to the member themselves, and should the going list for members show names in 'Mary O.' form without member ids? My plan: email only in organiser-only calls, members view only their own record and cannot edit it, organisers can edit anyone's, and no ids for members.

**A.** Phone numbers and full names are for organisers only, because phone numbers must not get around. On the specifics: yes, a waiting member sees only their own `position`, with no waiting count and no names, and organisers see the whole list. Yes, members with a place see the `going` list as names like "Mary O.". Whether ids appear, whether organisers see emails or get a `GET /members` list, and whether members can view or edit their own details, I haven't thought about. Your call.

**Q44.** Can organisers create other organisers via POST /members with organiser true, and can an organiser remove themselves or the last remaining organiser? If ORGANISER_EMAIL changes on a later restart, should the new address be added as an extra organiser or ignored? My plan: allow creating organisers, refuse removing the last one, add the new ORGANISER_EMAIL and never remove anyone automatically.

**A.** I haven't thought about that. Your call.

**Q45.** If an organiser re-adds a removed member's email, should the old record and history be reactivated rather than a duplicate created? And should an organiser be able to sign up or drop out a removed (switched-off) member on their behalf? My plan: reactivate, and refuse the on-behalf action.

**A.** I haven't thought about either of those. Your call.

**Q46.** Login security: should a login token be bound to one email and revoked when that member is removed? Can several login links be valid at once (my plan: yes, each valid 7 days), or should a new one invalidate older ones? Should the 3-per-hour limit apply to unknown emails too, silently and in the same way, so behaviour and timing cannot reveal who is a member?

**A.** Yes, a link gives that member's access and no more, and a removed member can't log in. Whether several links can be valid at once, I haven't thought about. Your call. Yes, requests for addresses that aren't members count toward the 3 an hour too, and the reply stays the same either way. As for timing, I haven't thought about that. Your call.

**Q47.** If IMPORT_FILE is set but DATA_DIR already holds data, should the server refuse to start, skip the import, or let the import overwrite the existing data? My plan: only import into an empty DATA_DIR and refuse otherwise.

**A.** I haven't thought about that. Your call.

**Q48.** Should GET /export (full dump with every member's name, phone and email) be organiser-only, and may I exclude sessions and login tokens from it, since a file with live tokens would let anyone holding it log in as any member?

**A.** Yes, `GET /export` is for organisers only. Whether to leave out sessions and login tokens I haven't thought about, so that's your call. It does need the organiser log and the failed mail in it, though.

**Q49.** If config.json or a template is edited while the server runs, should the change apply straight away or only after a restart? If either is missing or broken at start-up, should the server fall back to built-in defaults and carry on, or refuse to start with a clear error?

**A.** Only after a restart. The config and the templates are read at start. A missing config is fine, because every key is optional and has its default. A broken `config.json` or an unknown time zone means the server refuses to start, printing one plain line and exiting non-zero, and never quietly falling back. For a missing or broken template, I haven't thought about that. Your call.

**Q50.** When a mail can't be written, should the server retry it automatically later, or just keep it on the failures list for an organiser to deal with? Should GET /mail/failures be visible to organisers only, showing just recipient, subject, kind and time for failed login mails and not the token?

**A.** The failed mail is kept and organisers can list it with `GET /mail/failures`. Whether it's retried automatically I haven't thought about, so that's your call. Yes, organisers only. Leaving the token out of failed login mails I haven't thought about. Your call.

**Q51.** May the server store names, phones and emails unencrypted in DATA_DIR with owner-only permissions (0600/0700), and keep session tokens only as hashes? Should old outbox emails and expired sessions/tokens be purged automatically (for example 90 days for outbox, immediately for expired tokens), or kept indefinitely?

**A.** How you store it and protect the files is up to you. Purging old mail and expired tokens I haven't thought about. Your call.

**Q52.** Is it acceptable for the login link in emails to use a configurable base URL (default https://club.example) rather than a fixed one, so it can point at the real front-end later?

**A.** I haven't thought about that. Your call.
