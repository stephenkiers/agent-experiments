# Questions put to the client, and the client's answers

**Q1.** When a member drops out of a full trip and people are waiting, should the first person on the waiting list be given the place automatically (and emailed), or should the member confirm or an organiser approve it?

**A.** Automatically. The first person waiting gets the place and is emailed. It's fair, and it's no work for the organiser.

**Q2.** When an organiser raises a trip's places, should people on the waiting list be promoted automatically in order and emailed?

**A.** Yes. They move up by the normal rules and get an email, same as when someone drops out.

**Q3.** When an organiser lowers a trip's places below the number already going, who loses their place: should the latest sign-ups be moved to the top of the waiting list (and emailed), or should the change be refused or everyone keep their place?

**A.** Nobody loses their place. The trip is just over-full and takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q4.** Should members be refused sign-up for a trip that has already started or been cancelled, and should there be a sign-up cut-off before the start?

**A.** Yes, once a trip has started nobody can sign up for it. I haven't thought about cancelled trips or a cut-off before the start. Your call.

**Q5.** Can members drop out after the trip has started, or within a short cut-off before it?

**A.** Not after it has started. That's refused with a plain message saying the trip has started, and they still show as going. I haven't thought about a cut-off before the start. Your call.

**Q6.** If a member who is already going or waiting signs up again (or drops out twice), should that be an error or just return their current status as a harmless no-op?

**A.** No error. It succeeds and returns 200 with their current state, the same place or waiting position as before. They click twice, and an error makes them phone.

**Q7.** Does a member who drops out and later signs up again go to the back of the waiting list queue?

**A.** Yes, they go to the back.

**Q8.** When a trip is cancelled, should everyone going or waiting be emailed, should the trip remain visible in GET /trips marked as cancelled, and should its reminders be dropped?

**A.** Yes, everyone going or waiting is emailed. The trip stays in the list marked `cancelled: true`, because a trip that vanishes makes people phone. I haven't thought about the reminders. Your call.

**Q9.** When an organiser changes a trip's start time (or title), should everyone going or waiting be emailed, and should reminders be rescheduled to the new time?

**A.** I haven't thought about that. Your call.

**Q10.** When an organiser removes/deletes a member, should their places be freed (promoting waiting people), their sign-ups on future trips removed, their sessions stop working immediately, and should the member be emailed?

**A.** They're switched off, not deleted, so they can't log in any more. Their places on future trips are freed and passed on by the normal rules. The removed member gets no email.

**Q11.** When a member is deleted, should their personal data (name, phone, email) be erased entirely (e.g. for privacy/GDPR), or should past trip history and attendance be kept (anonymised or deactivated) so past trips still show who went?

**A.** Keep it. They're switched off, not deleted, and past trips still show them, because the club wants its trip history.

**Q12.** How long before a trip should the reminder go out (e.g. 24 hours), and should it go only to people with a confirmed place or to people on the waiting list too?

**A.** Two days before, at 09:00 club time, and only to people with a place. That gives time to fill a freed place before the last 24 hours. Those are `reminder_days` and `reminder_hour` in the config.

**Q13.** Should the reminder timing and other club-specific settings be configurable without code changes, might different trips want different reminder times, and might there later be more than one reminder per trip?

**A.** Yes, the club's numbers go in `DATA_DIR/config.json`, not in code, because they'll be argued about at the next committee meeting. I haven't thought about per-trip reminder times or more than one reminder. Your call.

**Q14.** If a trip is created, or its start is moved, so that the reminder time has already passed, should a reminder still be sent or be skipped?

**A.** I haven't thought about that. Your call.

**Q15.** If the server restarts or crashes (or is down when a reminder is due), must all trips, sign-ups, waiting lists, sessions, pending login tokens and unsent reminders survive exactly, with missed reminders sent on startup if the trip hasn't started, and never sent twice? Must it run for two years with no technical person handling restarts?

**A.** A sign-up that was confirmed must survive the server being killed. Each reminder goes out exactly once, restart or not. I haven't thought about the two-years-unattended part. Your call.

**Q16.** How long should login links stay valid, and should a login link be single-use (I plan 15 minutes, single-use)?

**A.** No, seven days, and it can be used more than once. Members open the email days late and click twice, and nothing here is worth stealing.

**Q17.** How long should a session last (e.g. 30 days), and should sessions be invalidated when the member is deleted?

**A.** Ninety days. Members aren't deleted, they're switched off, and a switched-off member can't log in.

**Q18.** If someone not in the member list requests a login link, should the reply (200) be identical to that for a real member, with no email sent, so membership isn't revealed?

**A.** Yes. The reply is the same whether or not the address is a member's, and a stranger gets no mail and no member record. Otherwise anyone can find out who's in the club.

**Q19.** Should login requests be rate-limited per email address (e.g. max 5 per hour) to prevent email flooding of members?

**A.** Yes, but three an hour per address, not five. Requests for addresses that aren't members count too.

**Q20.** Can organisers create other organisers (organiser: true in POST /members), promote or demote existing members, and may the last remaining organiser be deleted or demoted (I'd block that)?

**A.** Organisers are the ones who add members. Nobody registers themselves. Beyond that, I haven't thought about it. Your call.

**Q21.** Can organisers sign members up or remove them from a trip on their behalf, or only members do it for themselves, and should that trigger emails?

**A.** Yes, an organiser can sign a member up or drop them out on their behalf, by passing `member_id`. The member is emailed. Some members phone rather than use it.

**Q22.** Can organisers create trips with a start time in the past, and should places of 0 or negative be refused (e.g. places must be at least 1)?

**A.** I haven't thought about that. Your call.

**Q23.** Can members see who else is going or waiting (names only), or only counts, with names and phones visible to organisers only? Who besides organisers may see phone numbers?

**A.** A member with a place sees the others going as first name and initial, like "Mary O.". A member without a place sees only how many are going. Phone numbers and full names are for organisers only, so the numbers don't get around.

**Q24.** Should members see their own status on a trip (going, waiting, position) via a field such as 'my_status' in GET /trips or GET /trips/{id}, and is a 'my trips' list needed for the screens?

**A.** Yes, but call it `me`, not `my_status`. It holds their status (going, waiting, offered or none), plus `position` when they're waiting. I haven't thought about a 'my trips' list. Your call.

**Q25.** Should GET /trips list cancelled and past trips, or only upcoming active ones? Should past and cancelled trips stay visible indefinitely, or be filtered/archived with date/status filters as the list grows?

**A.** Soonest first, with past trips left out unless asked for. Cancelled trips stay in the list, marked cancelled. Anything beyond that is your call.

**Q26.** Which events should trigger an email to a member (promotion from waiting list, cancellation, time change, bumped by reduced places, removal as member, own sign-up/drop-out confirmation, waiting-position changes when someone ahead leaves)?

**A.** Moving up from the waiting list and cancellation both get an email. Nobody gets bumped when places are cut, and a member who is removed gets no mail. I haven't thought about the others. Your call.

**Q27.** Is it fine that emails to members contain only the trip title and time, with no phone numbers or other members' details?

**A.** I haven't thought about that. Your call.

**Q28.** Should the email wording be easy for organisers to edit later, and should members be able to choose which emails they get?

**A.** Yes. The wording of each kind of mail sits in its own file under `templates/`, so it can be changed without touching code, because the secretary will want to reword them. I haven't thought about members choosing their emails. Your call.

**Q29.** Do you want a record of history and organiser actions (who added/deleted members, signed up, dropped out, waitlist moves, changed or cancelled trips, who/when) kept append-only, without tokens, so that in two years you can answer 'who attended what' or 'why was this person bumped'?

**A.** Yes. Anything an organiser does for someone else, or to a trip, is recorded with who and when, and organisers can read it at `GET /log`. When a member says "I never dropped out", someone has to be able to check.

**Q30.** Will the screens developer need further endpoints (edit member, list members, promote/demote organisers, trip history), and should I add them proactively in the same style?

**A.** That's up to you.

**Q31.** Should members be able to change their own details (name, phone, email)? Might members have more than one email or change addresses, and should login links and history be tied to a member id rather than the email?

**A.** I haven't thought about that. Your call.

**Q32.** Should the sending and login mechanisms be kept swappable, in case of later other login methods or notification channels (SMS, WhatsApp, a real SMTP server, digests, newsletters)?

**A.** Yes, both. How mail is sent is swapped with the `MAIL_SENDER` setting, because we'll move to a mail service later. How a member is identified is swapped with `AUTH=header`, because the national association plans one login for all clubs.

**Q33.** Is a single organiser role enough, or might there later be finer roles (e.g. trip leaders who manage only their own trips, or read-only)?

**A.** One role is enough. Any organiser can do anything on any trip. I haven't thought about finer roles later.

**Q34.** Might trips later need extra features (member-only/guest places, plus-ones, price/payments, sign-up deadline, minimum numbers, location/meeting point, notes, difficulty levels, groups)? Which are most likely, so room can be left for them?

**A.** Plus-ones are wanted now: a member can bring one named guest per trip, sent as `guest_name`, and the guest takes a place. I haven't thought about the rest. Your call.

**Q35.** Should waiting-list promotion be strictly first-come-first-served, or might you later want different rules (e.g. priority for members who missed out before)?

**A.** First come, first served. It's fair and plain to see. I haven't thought about other rules later.

**Q36.** Is about 200 members and a few trips at a time the expected scale for the next two years, so simple JSON files on a single small server are acceptable, or might it grow (1,000+ members) or need a database later?

**A.** That's up to you.

**Q37.** Should data be stored in an easily exportable form with a documented layout and schema version, and who will handle backups and restores?

**A.** An organiser has to be able to take everything out as one JSON file from `GET /export`, and a new server started with `IMPORT_FILE` has to come up from it. The club must be able to leave. I haven't thought about who does backups. Your call.

**Q38.** Must API changes never break the screens built on it: should I version the paths, or keep changes strictly additive?

**A.** That's up to you.

**Q39.** Could the club run in more than one timezone or want local-time display, or can everything be UTC with the front end handling display?

**A.** One time zone, the club's own, set once as `timezone` in the config and used in everything sent and shown. Everyone is in one place, and "9:00" must mean 9:00.

**Q40.** Is there any chance another club or group would reuse this service (multi-tenant), or is it strictly for this one club?

**A.** I haven't thought about that. Your call.

**Q41.** When a member signs up with a guest and only one place is left, should the pair go on the waiting list together, or should the member get the place alone and the guest wait? And when a waiting pair needs two places but only one frees up, should the pair keep their spot at the front, or may the next single person behind take it?

**A.** A guest never waits alone, so the member and their guest wait together as one booking. When only one place frees up, the next single person behind them takes it and the pair stays first in line. An empty seat is worse than a skipped turn.

**Q42.** Can a member add or remove a guest after signing up, or drop just the guest and keep their own place? If the member drops out, or is switched off, does the guest always go too and the guest's place get freed?

**A.** To add a guest later, the member signs up again with `guest_name`. I haven't thought about dropping just the guest; that's your call. When the member leaves the trip or is switched off, the guest always goes too and both places are freed and passed on, because a guest never holds a place alone.

**Q43.** Promotions from the waiting list are automatic. Does a promoted member get the place outright (status going), or must they accept it within a window? Should an 'offered' status ever appear in `me`, or only going, waiting and none?

**A.** Normally they get the place outright and are emailed, with nothing to accept. `offered` does appear in `me`, though. In the last 24 hours before a trip a freed place isn't given automatically. Everyone waiting is emailed, and the first to accept with `POST /trips/{id}/accept` gets it.

**Q44.** When a trip is created, should an organiser be refused if it has fewer than 1 place or a start time already in the past? When a trip is cancelled, should sign-up be refused with a plain message and drop-out still be allowed?

**A.** I haven't thought about refusing a trip with no places or a start in the past. Your call. I haven't thought about sign-up or drop-out on a cancelled trip either. Your call.

**Q45.** If an organiser changes a trip's start time, should everyone going or waiting be emailed and the reminder move to the new time? If the reminder time has already passed but the trip hasn't started, should the reminder be skipped?

**A.** I haven't thought about emailing people when the start time changes. Your call. I haven't thought about skipping a reminder once its time has passed either. Your call.

**Q46.** Should the system refuse to switch off or demote an organiser if they are the last remaining organiser (or the organiser is trying to do it to themselves), so the club can't be locked out? Should the first organiser (ORGANISER_EMAIL) be re-created at every restart if missing, or only on the very first start?

**A.** I haven't thought about protecting the last organiser. Your call. Same for re-creating the first organiser at restart. Your call.

**Q47.** When an organiser acts on behalf of a member (passing member_id), should that be refused if the member is switched off? Should an ordinary member passing a member_id for someone else get a 403?

**A.** I haven't thought about acting for a switched-off member. Your call. An ordinary member passing someone else's `member_id` is refused, because only organisers can act on someone's behalf.

**Q48.** Should email addresses be trimmed and matched case-insensitively when requesting a login or creating a member? Should a duplicate member email be refused with 409, and should re-adding a switched-off member's email switch them back on? Should a switched-off member asking for a login link get the same plain 200 reply with no email, so they look like a stranger?

**A.** Yes, addresses are compared ignoring case and spaces. Every member has their own address, so a second member with the same address is refused; which status code is up to you. I haven't thought about re-adding a switched-off member's address. Your call. A switched-off member can't log in; I haven't thought about what the reply looks like. Your call.

**Q49.** What should members with a place see for another member's guest on the going list: the guest's name in the same 'Mary O.' style (e.g. 'Guest of Mary O.'), or only a count? Should the guest's full name be visible to organisers only?

**A.** Organisers see the guest's full name as `guest_name` in their `going` and `waiting` lists. I haven't thought about what other members see for a guest. Your call.

**Q50.** Who may see which personal details? Can a member see the full name and phone only of themselves, and may organisers see member emails via a list-members endpoint? Should members be able to see their own trips and edit their own name and phone (but not email)? Should the phone number be required and validated in POST /members, and is it acceptable that guests are stored only by name with no contact details?

**A.** Phone numbers and full names are for organisers only, and a member with a place sees the others as first name and initial, so the numbers don't get around. Ask me about specifics.

**Q51.** Should members get a confirmation email for their own sign-up and drop-out as well as for promotion and cancellation? Which time zone and format should trip times in emails use (e.g. 'Saturday 3 May, 9:00' in the club's time zone)? Should user-supplied text (trip title, names, guest_name) be sanitised in subjects and bodies, for instance by stripping newlines, so it can't inject headers or links?

**A.** I haven't thought about confirmation emails for a member's own sign-up and drop-out. Your call. Times are written in the club's own `timezone` from the config, as 24-hour `HH:MM`, because '9:00' must mean 9:00. I haven't thought about cleaning up the text people type. Your call.

**Q52.** May I store only a hash of login tokens and sessions on disk and in logs, and exclude tokens and sessions entirely from /export? Should the export (GET /export, IMPORT_FILE) contain phone numbers and emails in plain form, readable only by organisers, with data files at file mode 600? Should the append-only audit log (GET /log) record member names and emails, or member ids only?

**A.** How tokens are stored on disk is up to you. I haven't thought about whether tokens and sessions go in the export. Your call. The export is only for organisers and has to come out whole, phones and addresses included, so the club can leave; file modes are up to you. In `GET /log`, `by` and `member` are email addresses.

**Q53.** With AUTH=header, which header name carries the member's identity? Should the server trust it only from 127.0.0.1 (the proxy) and ignore Authorization bearer sessions in that mode?

**A.** The header is `X-Member-Email`. I haven't thought about trusting it only from the proxy or about ignoring sessions in that mode. Your call.

**Q54.** Should the base URL in the emailed login link (currently the fixed https://club.example) be configurable, for example in config.json?

**A.** I haven't thought about that. Your call.

**Q55.** Should request body size and field lengths (name, title, guest_name, email) be capped, e.g. 10 KB body and 200 characters, with larger requests rejected with 413 or 400? Should failed requests (invalid, expired or unknown tokens and sessions) also be rate-limited per client address, or is the per-email login limit enough?

**A.** I haven't thought about capping sizes and lengths. Your call. I haven't thought about rate-limiting bad tokens by address either. Your call.
