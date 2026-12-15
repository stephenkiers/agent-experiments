# Questions put to the client, and the client's answers

**Q1.** When someone drops out of a full trip and people are waiting, should the first waiting person be promoted to 'going' automatically (with an email), or should an organiser approve it or the person be offered the place and given time to accept?

**A.** Automatically, and they're emailed. The place goes to the first person waiting. It's fair, and it's no work for the organiser.

**Q2.** When an organiser reduces a trip's places below the number already going, should the change be refused, should everyone going keep their place (with only new signups blocked), or should the last people who signed up move back to the waiting list (with an email)?

**A.** Nobody is removed. Everyone going keeps their place. The trip is over-full, it takes no more sign-ups, and the organiser sorts it out. If someone drops out, nobody moves up until the number going is below the new number of places. The tool doesn't throw anyone off a trip by itself.

**Q3.** When an organiser increases a trip's places and people are waiting, should waiting members be promoted automatically in order, with an email?

**A.** Yes. They move up by the normal rules, in order, and each gets an email.

**Q4.** Can anyone join the club themselves, or does an organiser always add members? If members can join themselves, who approves them?

**A.** An organiser always adds members, with `POST /members`, and nobody registers themselves. The club knows its members, and open sign-up invites strangers on to trips.

**Q5.** How long should a login link and a session stay valid, and should a login link work only once?

**A.** A login link works for 7 days and can be used more than once. Staying logged in lasts 90 days. Members open their mail days late and click twice, and nothing here is worth stealing.

**Q6.** When a login link is requested for an email that isn't a member, should POST /login/request answer identically (200, nothing sent) so outsiders can't discover who is a member, or return an error?

**A.** The same reply either way, with the same status and the same body. Otherwise anyone could find out who is in the club.

**Q7.** Should login requests be rate-limited (per email and per client) to prevent email flooding and token guessing?

**A.** At most 3 login links per email address per hour. That counts requests for addresses that aren't members too, and the reply doesn't change when the limit is hit. It stops someone filling a member's inbox. Limiting per client I haven't thought about. Your call.

**Q8.** Can organisers create other organisers (POST /members with organiser: true), demote or remove organisers, or delete themselves or the last organiser? Can an organiser also sign up for trips as a member?

**A.** I haven't thought about that. Your call.

**Q9.** Should the first organiser be created automatically from ORGANISER_EMAIL on first start, and if ORGANISER_EMAIL is changed later, should the new address also become an organiser, replace the old one, or be ignored?

**A.** I haven't thought about that. Your call.

**Q10.** Should ordinary members be able to see who else is going on a trip (names only), other members' details (name, phone, email), or the waiting list size and their own position, or should these be visible to organisers only?

**A.** A member who has a place sees the others going as first name and initial, like Mary O., in a `going` list of `{"name": ...}`. Phone numbers, emails and full names are for organisers only, because phone numbers must not get around. A member sees their own position in `me` but not how long the waiting list is or who is on it. Organisers see all of it.

**Q11.** When a trip is cancelled, who should be emailed (going and waiting members), should signups be blocked afterwards, and should the trip still show in the list marked as cancelled?

**A.** It stays in the list marked `"cancelled": true`, and everyone signed up or waiting is emailed. A trip that vanishes makes people phone. Blocking sign-ups afterwards I haven't thought about. Your call.

**Q12.** When an organiser changes a trip's start time, title or places, should going and waiting members be emailed, and should those going be asked to reconfirm or just told? Should the emails avoid other members' personal details?

**A.** I haven't thought about that. Your call.

**Q13.** When an organiser removes a member (DELETE /members/{id}), should their trip places be released (promoting waiting people), should they get an email, should their login and sessions stop immediately, and should their personal data and past-trip history be erased or kept (soft delete)?

**A.** Switch them off, don't delete them. They can't log in any more. Their places on future trips are freed and passed on to people waiting, and past trips still show them. The removed member gets no email. The club wants its trip history, and the freed places must go to others.

**Q14.** How long before a trip should the reminder go out (e.g. 24 or 48 hours), should it go only to those going and not those waiting, and might the club later want different lead times per trip or multiple reminders?

**A.** One reminder, 2 days before at 09:00 club time, only to people with a place, and it says how to drop out. Two days gives time to fill a freed place before the last-24-hours rule starts. The numbers live in `config.json` as `reminder_days` and `reminder_hour`, because the committee will argue about them. Per-trip lead times I haven't thought about.

**Q15.** If a trip's start time changes after reminders were sent or scheduled, should a new reminder go out for the new time or only one per person per trip? And if someone signs up less than the lead time before the trip, should they get a reminder right away or none?

**A.** A changed start time after reminders went out I haven't thought about. Your call. Someone who gets a place after the reminder time has passed is sent the reminder at once, one time.

**Q16.** If the server restarts or crashes with reminders or emails pending, must nothing be lost or duplicated (each sent exactly once), and should reminders missed while down, or skipped by a clock jump, be sent on startup if the trip hasn't started yet?

**A.** Each reminder is sent exactly once, whether the server restarts or the clock jumps past the reminder time. So one missed while the server was down still goes out once, as long as the trip hasn't started.

**Q17.** Can members sign up for trips that have already started or been cancelled, and should GET /trips list past and cancelled trips for members or only upcoming active ones?

**A.** Nobody can sign up once a trip has started. Signing up for a cancelled trip I haven't thought about. Your call. `GET /trips` lists trips soonest first and leaves past trips out unless asked for them. Cancelled trips stay in the list marked cancelled.

**Q18.** If a member drops out after the trip's start time or very close to it, should that be allowed, blocked, or flagged for organisers?

**A.** After the start it's refused, with a plain message saying the trip has started, and the record still shows them as going. Money and reservations are the organiser's business, not the tool's. Before the start, dropping out is allowed.

**Q19.** If a member who is already going or waiting signs up again (or drops out when not signed up), should it be an error or a harmless repeat returning their current status?

**A.** A harmless repeat. It answers 200 with their current state, including whether they're waiting and their position, and takes no second place. They click twice, and an error makes them phone.

**Q20.** Should an organiser be able to add or remove a member on a specific trip on their behalf (e.g. someone who phones in), or only members for themselves?

**A.** Yes. An organiser can sign a member up or drop them out by putting `member_id` in the body, and the member is emailed. A member can't do it for someone else. Some members phone.

**Q21.** Should members be able to see which trips they are going to or waiting for, and update their own name or phone?

**A.** I haven't thought about that. Your call.

**Q22.** Are there limits on trip places (minimum 1, a maximum), and may a trip be created or moved with a start time in the past?

**A.** I haven't thought about that. Your call.

**Q23.** Should email addresses be case-insensitive and unique across members (duplicate POST /members refused), or must you support two people sharing one email address (e.g. a couple)?

**A.** Every member has their own address. Addresses are compared ignoring case and spaces, so a second member with the same address is refused.

**Q24.** Do organisers need to list and look up members (GET /members with name, email, phone) and edit a member's name, phone or email?

**A.** I haven't thought about that. Your call.

**Q25.** Should the organiser see each person's waiting-list position and signup order/time, and should members be told their position when it changes?

**A.** Organisers see the whole waiting list in order. A member sees their own position when they look at the trip. Telling members when their position changes I haven't thought about.

**Q26.** Which time zone should trip times use in emails and reminders (e.g. Europe/London with daylight saving), given the API uses UTC?

**A.** The club's own time zone, set once as `timezone` in `config.json` (Europe/London if it isn't set). Use it in everything sent and shown, with times written as 24-hour HH:MM. Everyone is in one place, so 9:00 must mean 9:00.

**Q27.** Which emails should members get and with what wording, and should the texts be easy for the club to edit (e.g. in a template or config file)?

**A.** The wording of every email lives in files under `templates/` beside `server.py`, one file per kind of mail, so the secretary can reword them without touching code. Ask me about specifics.

**Q28.** Should organisers get an email when someone signs up, drops out or a trip fills up, or do they only check the list themselves?

**A.** I haven't thought about that. Your call.

**Q29.** If sending an email fails (e.g. the outbox cannot be written), should the action still succeed with the email retried later, or should the action fail?

**A.** The action still succeeds. The failed mail is kept, and organisers can list failures at `GET /mail/failures`. A sign-up must not be lost because the mail is down. Retrying I haven't thought about.

**Q30.** Is it acceptable that emails containing login links are stored as plain files in the outbox readable by anyone with access to DATA_DIR, with file permissions restricted to the server's user?

**A.** I haven't thought about that. Your call.

**Q31.** Should members be able to log out, and may someone be logged in on several devices at once, or should a new login end older sessions?

**A.** I haven't thought about that. Your call.

**Q32.** Is a member's phone number required, and what format should be accepted (UK only or international)?

**A.** I haven't thought about that. Your call.

**Q33.** Should an organiser be able to permanently delete a trip (e.g. one made by mistake), or only cancel it?

**A.** I haven't thought about that. Your call.

**Q34.** Is a single process with JSON files under DATA_DIR (written atomically, isolated behind one storage layer) fine for roughly 200 members, or will data outgrow it (database, more members, multiple servers)? Roughly how many trips and signups per year?

**A.** That's up to you. As for how many trips and sign-ups a year, I haven't thought about that.

**Q35.** Do you need an audit trail of who signed up or dropped out and when (visible to organisers), and are there data retention or privacy requirements for old trips and deleted members' details?

**A.** I haven't thought about that. Your call.

**Q36.** Should the club's base URL for login links and the reminder lead time be configurable via environment variables or a config file rather than hard-coded?

**A.** The club's values go in `DATA_DIR/config.json`, not in code. That includes the reminder as `reminder_days` and `reminder_hour`. The numbers will be argued about at the next committee meeting. The base URL I haven't thought about.

**Q37.** Might the club later want other notification or login methods (SMS, WhatsApp, real SMTP, passwords), so email delivery and login should be swappable behind a clean interface?

**A.** Yes, both should be swappable by a setting. For mail, `MAIL_SENDER` names a Python module with `send(message)`, and the default writes to the outbox. The club will move to a mail service later. For login, `AUTH=header` trusts the `X-Member-Email` header and sends no links, because the national association plans one login for all clubs.

**Q38.** Do you expect other member or trip attributes (location, difficulty, cost, emergency contact, sign-up deadline, guests), other roles (trip leaders, read-only committee), or changing waiting-list rules (priority, per-person limits) soon, so the data model and promotion logic should be extensible?

**A.** Guests, yes. A member may bring one named guest per trip, sent as `guest_name`, and the guest takes a place. Partners come along, and more than one guest crowds members out. The rest I haven't thought about.

**Q39.** Should the API be versioned (e.g. a /v1 prefix), or can fields be added to responses freely for the front-end developer?

**A.** That's up to you.

**Q40.** When a member signs up with a guest and only one place is left, what should happen: the whole booking waits, the member gets the place and the guest waits, the member takes the place without the guest, or the sign-up is refused?

**A.** The whole booking waits. The member and guest stay together, and they move up when two places are free.

**Q41.** When the first person on the waiting list has a guest and needs two places but only one is free, should they be skipped so the next person who fits moves up (keeping their spot in line), or should the place stay empty until two are free?

**A.** Skip them, so the next person who fits gets the place, and the pair keeps its spot at the front. An empty seat is worse than a skipped turn.

**Q42.** If a member drops out, does their guest always drop out too? Can a member add, change or remove their guest after signing up (e.g. by signing up again with a different guest_name) without losing their place? If adding a guest needs another place on a full trip, should the guest wait separately or the change be refused?

**A.** Yes, the guest always goes when the member goes, because a guest never holds a place alone. Changing or removing a guest after signing up I haven't thought about. Your call. Adding a guest is a second `POST /trips/{id}/signup` with `guest_name`. If the trip is full it's refused with a plain message and their booking stays as it was, since a guest never waits on their own.

**Q43.** Your answer about reminders mentions a 'last-24-hours rule'. What exactly is that rule, and what should the service do differently in the final 24 hours (e.g. block drop-outs, skip waiting-list promotions, notify organisers, block sign-ups)?

**A.** In the last 24 hours a freed place isn't handed out automatically. Everyone waiting is emailed, and the first to accept with `POST /trips/{id}/accept` gets it, while the rest are told it has gone. Someone moved up an hour before may never see the email, and the seat goes empty. The 24 is `late_window_hours` in the config.

**Q44.** Do guests count toward places_taken, and should guests appear in the going/waiting lists and reminder emails, by name or as a separate entry? Who may see guest names: only organisers, or also other members going on the trip (e.g. 'Mary O. +1')?

**A.** Yes, a booking with a guest counts 2 in `places_taken`, and in an organiser's `going` and `waiting` lists the entry carries `guest_name`. Guests in reminder emails, and whether other members see guest names, I haven't thought about. Your call.

**Q45.** Should an organiser be able to sign up or drop out a member on a trip that has already started, or are organisers bound by the same cutoff as members?

**A.** I haven't thought about that. Your call.

**Q46.** With AUTH=header, is it OK to accept X-Member-Email only from connections coming from 127.0.0.1 (a trusted proxy on the same machine) and refuse it otherwise?

**A.** I haven't thought about that. Your call.

**Q47.** With AUTH=header, should an unknown or removed member's X-Member-Email be refused, should the /login endpoints be absent or return an error, and should that mode still use sessions and the Authorization bearer header or treat the header as the login?

**A.** With `AUTH=header` the header is the login, and the caller is the member whose address is in `X-Member-Email`. `POST /login/request` is refused and no links are sent. Unknown or removed addresses in that mode I haven't thought about. Your call.

**Q48.** For a removed member, is it fine for the club to keep their name, email and phone for trip history, or should I blank phone and email on removal and keep only the name?

**A.** I haven't thought about that. Your call.

**Q49.** If a member asks to see or correct the data the club holds on them, is it enough for organisers to do that by hand through the API, or should members be able to see their own details (name, phone, email) themselves?

**A.** I haven't thought about that. Your call.

**Q50.** Besides reminder_days, reminder_hour and timezone, which other club values should live in config.json (e.g. login-link limit of 3 per hour, link validity 7 days, session validity 90 days, base URL for login links, maximum guests per member)? Should config be re-read live or only at startup, what should happen if it is missing or invalid (defaults or refuse to start), and when reminder settings change should already-sent reminders stay sent while unsent ones use the new values?

**A.** `DATA_DIR/config.json` holds `club_name`, `timezone`, `reminder_days`, `reminder_hour`, `late_window_hours`, `guest_limit`, `empty_place_alert_hours`, `claim_hours` and `club_contact`. Every key is optional with a default. The link and session times and the base URL I haven't thought about. It's read at start. If it's broken or the time zone is unknown, the server refuses to start, prints one plain line and exits non-zero, and it never falls back quietly. What happens to reminders when the settings change I haven't thought about.

**Q51.** When a custom MAIL_SENDER module fails, should the failure be recorded like outbox failures (listed at GET /mail/failures), and what fields should the message carry (to, subject, body, kind, member id or trip id)? Should email templates support per-kind placeholders such as {name}, {trip_title}, {starts_at}, {position}, and should a missing or broken template stop the email or fall back to a built-in default?

**A.** Yes. If sending fails, whatever the sender, the action still succeeds, and the failed mail is kept and listed at `GET /mail/failures`. A sign-up must not be lost because the mail is down. The message is the same dict that would have gone in the outbox, with `reply_to` as a list of addresses, and the rest of its fields are up to you. Template placeholders and what happens when a template is missing I haven't thought about. Your call.

**Q52.** Is it fine to put all storage behind one interface with JSON files as the first implementation, with a schema version in the data files for later migrations to a database? Given the national association's single login, should members be keyed by email rather than by my own numeric id internally?

**A.** That's up to you.

**Q53.** Should the API sit under a /v1 prefix, or exactly as in CONTRACT.md with no prefix (the tests call unprefixed paths)? When the screens developer later adds fields to trips and members (location, cost, difficulty), should unknown fields in POST/PATCH be ignored, refused, or stored and returned as they are?

**A.** That's up to you.

**Q54.** Should the rule 'first in line gets the place' be a single replaceable rule (e.g. later priority for long-standing members), or is first-come-first-served permanent? Should I also build a general 'something happened' event hook, with email as one listener, so organisers can later be notified when a trip fills or someone drops out?

**A.** First come, first served is what I want, because it's fair and people can see where they stand. Whether that changes later I haven't thought about. How you structure it, and the event hook, is up to you.
