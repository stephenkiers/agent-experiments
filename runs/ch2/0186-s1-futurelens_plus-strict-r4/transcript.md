# Questions put to the client, and the client's answers

**Q1.** When a place frees up on a full trip (dropout, or an organiser removing someone), should the first person on the waiting list be promoted automatically and emailed, or should an organiser or the member confirm?

**A.** Automatically. The first person waiting gets the place and is emailed. It's fair and it's no work for the organiser.

**Q2.** If a waiting-list person is promoted, do they have a limited time to confirm the place, or is it theirs immediately?

**A.** It's theirs straight away. They're on the trip and they get an email saying so.

**Q3.** When an organiser raises a trip's places, should waiting people be promoted automatically, in order, and emailed?

**A.** Yes. They move up by the normal rules, in order, and each one gets an email.

**Q4.** When an organiser lowers a trip's places below the number already going, should existing members keep their places, should the latest sign-ups move to the waiting list (with an email), or should the change be refused?

**A.** Nobody gets removed. The trip is just over-full, it takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q5.** Should members be blocked from signing up for trips that have already started, passed, or been cancelled, or should sign-up close at some earlier point?

**A.** Nobody can sign up once a trip has started. I haven't thought about cancelled trips or closing sign-up earlier. Your call.

**Q6.** Should dropping out be allowed right up to the start, or is there a cutoff (e.g. 24h) after which only an organiser can remove someone? Might the cutoff become a per-trip rule later?

**A.** Right up to the start. I'd rather know they're not coming so the place can be filled. I haven't thought about a per-trip cutoff. Your call.

**Q7.** Should signing up twice for the same trip be an error or return the current status? What should dropping out when not signed up do?

**A.** Neither is an error. A second sign-up just succeeds and gives back where they already stand: same place, nothing extra taken. Dropping out when not on the trip also succeeds and gives back the current state. They click twice, and an error makes them phone.

**Q8.** Is it acceptable for the server to process requests one at a time or under a lock, so two people grabbing the last place at once can never both get it?

**A.** How you do it is up to you. What matters is that exactly one of them gets the last place and the other goes on the waiting list.

**Q9.** How long should a login link stay valid, and should it be single-use?

**A.** Seven days, and it can be used more than once. They open mail days late and click twice, and there's nothing here worth stealing.

**Q10.** How long should a session last before the member must log in again? Should logging out or deleting a member end sessions immediately, and should several devices be logged in at once?

**A.** Ninety days. A member the club removes is switched off and can't log in any more. I haven't thought about logging out or several devices. Your call.

**Q11.** If an email that is not a member's requests a login link, should the reply be the same 200 with no email sent (so membership isn't revealed), or an explicit error?

**A.** The same reply either way, with no email sent to a stranger. Otherwise anyone could find out who's in the club.

**Q12.** Should repeated login requests be rate-limited per email or address to prevent spamming members or guessing tokens?

**A.** Yes. At most three links per email address per hour, and that counts addresses that aren't members too. It stops someone filling a member's inbox.

**Q13.** When a trip is cancelled, who should be emailed (going and waiting members), and should signups and dropouts on it be refused afterwards?

**A.** Everyone signed up or waiting gets an email, and the trip stays in the list marked `cancelled: true`. I haven't thought about refusing sign-ups on it afterwards. Your call.

**Q14.** Should GET /trips include cancelled trips (marked as cancelled) and past trips, or only upcoming, non-cancelled ones by default?

**A.** Cancelled trips stay in the list, marked cancelled, because a trip that vanishes makes people phone. Past trips are left out unless someone asks for them, and the rest are listed soonest first.

**Q15.** How long before a trip should the reminder go out (e.g. 24h), and should it go only to people going or also to the waiting list? What if someone signs up inside that window? Should the lead time be configurable per trip, club-wide, or per member (opt-out, multiple reminders) later?

**A.** One reminder, two days before at 09:00 club time, only to people with a place, and it says how to drop out. Two days leaves time to fill a freed place. Anyone who gets a place after that time gets the reminder at once, just the once. The timing is club-wide in the config as `reminder_days` and `reminder_hour`. I haven't thought about per-member options.

**Q16.** If an organiser changes a trip's start time (or title), should going and waiting members be emailed, and should the reminder be rescheduled and re-sent for the new time?

**A.** I haven't thought about that. Your call.

**Q17.** If the server crashes or restarts, must signups, waiting lists, login tokens, sessions and pending reminders survive, and should a reminder that fell due during downtime be sent once on restart?

**A.** A confirmed sign-up must survive the server being killed, or someone gets stranded. Each reminder goes out exactly once, so one that fell due while it was down gets sent once. I haven't thought about tokens and sessions. Your call.

**Q18.** When an organiser removes a member (DELETE /members/{id}), should their places be released and waiting people promoted, their sessions ended, their future emails stopped, and the removed person told by email?

**A.** They're switched off, not deleted. They can't log in, their places on future trips are freed and passed on as usual, and past trips still show them. The removed person gets no email.

**Q19.** Can organisers create other organisers (organiser: true on POST /members) and demote or remove them, and should removing or demoting the last organiser be refused?

**A.** I haven't thought about that. Your call.

**Q20.** Should members see who else is going on a trip (names) or only counts and their own status? Should phone numbers be visible only to organisers?

**A.** A member who has a place sees the others going as first name and initial, like "Mary O.". A member without a place sees only how many are going. Phone numbers and full names are for organisers only, because the committee doesn't want phone numbers getting around.

**Q21.** Should a member's own status on a trip (going, waiting at position N, not signed up) appear in GET /trips and GET /trips/{id}, and is a 'my trips' endpoint needed?

**A.** Yes. A member looking at a trip sees their own state under `me`: going, waiting with their `position`, offered, or none. I haven't thought about a 'my trips' endpoint. Your call.

**Q22.** Which emails beyond login and reminder should be sent: signup/waitlist/dropout confirmations, promotion, cancellation, time changes, waiting-position changes, organiser alerts (trip full, dropout)? Should emails contain no other members' details?

**A.** Every email is plain text from a person, and replies go to the trip's contacts by name, listed in `reply_to`. No no-reply addresses, because they reply to emails. Ask me about specifics.

**Q23.** Can organisers sign up for trips as participants, add or remove a specific member on a trip, or reorder the waiting list, or is it strictly first-come-first-served?

**A.** Organisers can sign a member up or drop them out on their behalf, by passing `member_id`, and the member gets an email. Some members phone. The waiting list stays first come, first served. I haven't thought about organisers going as participants. Your call.

**Q24.** Can a member sign up for two trips that overlap in time, or should that be blocked?

**A.** I haven't thought about that. Your call.

**Q25.** Is there a minimum or maximum number of places (can places be 0), and must a new trip start in the future?

**A.** I haven't thought about that. Your call.

**Q26.** Should two members be prevented from having the same email address when organisers add them?

**A.** Yes. Every member has their own address, compared ignoring case and spaces, so a second member with the same address is refused.

**Q27.** When a member is deleted or a trip is cancelled, should personal data and records be erased (e.g. GDPR) or kept, marked and anonymised? Do you need to retain past trips, signups and attendance for years?

**A.** Kept. A removed member is switched off, not deleted, and past trips still show them, because the club wants its trip history. A cancelled trip stays too, marked cancelled. I haven't thought about how many years to keep things.

**Q28.** Should organiser actions (trip create/edit/cancel, member add/delete, role changes) be written to a private audit log?

**A.** Anything an organiser does to a trip or on someone's behalf gets recorded with who did it and when, and organisers can read it at `GET /log`. That's so someone can check when a member says "I never dropped out". I haven't thought about member adds or role changes.

**Q29.** Is ~200 members and a few trips at a time on file-based JSON storage acceptable, behind a small storage interface so a database can come later? Should files carry a schema version for in-place migration?

**A.** That's up to you.

**Q30.** Who handles backups and exports (e.g. CSV of attendees or members)? Should the server write files atomically to avoid corruption, and should old outbox files be pruned or failed or unsent emails be visible to organisers?

**A.** An organiser can take everything out as one JSON file with `GET /export`, and a new server can start from it with `IMPORT_FILE`. If an email fails, the action still goes through, and the failed mail is kept for organisers at `GET /mail/failures`. CSV and pruning I haven't thought about, and how you write the files is up to you.

**Q31.** Is it OK that data files and the outbox (with tokens and personal details) are stored unencrypted under DATA_DIR with owner-only permissions?

**A.** That's up to you.

**Q32.** Should the server accept requests only from 127.0.0.1, leaving HTTPS, CORS and rate limiting to the proxy or front end?

**A.** That's up to you.

**Q33.** Should members be able to view or edit their own details (name, email, phone, notification preferences) or request deletion, or is that organiser-only for now?

**A.** I haven't thought about that. Your call.

**Q34.** Will trips or members need extra fields later (location, end time, price, description, deadlines, emergency contact, dietary needs), so the API should accept and store unknown extra fields?

**A.** I haven't thought about that. Your call.

**Q35.** Might the system later serve several clubs or sections, or need roles beyond member and organiser (e.g. trip leaders managing only their own trips, treasurer)?

**A.** Any organiser can do anything on any trip, and each trip just has a list of contacts. Beyond that I haven't thought about it. Your call.

**Q36.** Might notifications later use other channels (SMS, push, a real mail server), so sending should sit behind a replaceable interface? Should non-developers be able to edit email wording via template files?

**A.** Yes, the club will move to a mail service later. Make it a setting, `MAIL_SENDER`, naming a Python module with `send(message)`, and by default it writes to the outbox. The wording goes in files under `templates/`, one per kind of mail, because the secretary will want to reword them.

**Q37.** Should the API be versioned (e.g. /v1/) so the front end can keep working while the contract evolves?

**A.** That's up to you.

**Q38.** Will members later sign up friends or guests, or more than one person at once, so a signup might represent several people?

**A.** Yes. A member can bring one guest per trip. The guest is named with `guest_name` and takes a place, so that booking counts 2 in `places_taken`. More than one would crowd members out.

**Q39.** Will payments or deposits be added later, so signups need states like 'pending payment' or 'paid'?

**A.** I haven't thought about that. Your call.

**Q40.** Will the front end or other systems need real-time change notifications (webhooks or event feeds), or is polling enough?

**A.** I haven't thought about that. Your call.

**Q41.** When a member signs up with a guest (2 places) and only 1 place is left, should the whole booking go on the waiting list as a pair, should the member get the single place without the guest, or should the sign-up be refused? And when a waiting person or pair needs 2 places but only 1 frees up, should the next person behind them who fits be promoted (skipping), or does everyone wait until the first in line fits?

**A.** I haven't thought about a pair signing up when only one place is left. Your call. When one place frees and a pair is first in line, the next person behind who needs only one place gets it, and the pair stays first in line. An empty seat is worse than a skipped turn.

**Q42.** Can a member add or remove a guest after signing up (e.g. drop just the guest and keep their own place), and does dropping out remove the guest too? Should a guest's name be visible to other members with a place (e.g. 'Mary O. +1') or only to organisers? Is a guest just a name on the member's booking, or a recorded person who may later have their own details and be notified of changes?

**A.** A member adds a guest later by signing up again with `guest_name`. I haven't thought about dropping just the guest. Your call. Dropping out takes the guest with them, because a guest never holds a place alone. I haven't thought about whether other members see the guest. Your call. For now a guest is just a name on the member's booking. I haven't thought about guests having their own details later.

**Q43.** Who may see or change whose data? Should signup/dropout with a `member_id` be organiser-only (members get 403 for someone else's id)? Should a full member list (`GET /members`, with emails and phones) exist, organiser-only, or not at all? Should `GET /export`, `GET /log` and `GET /mail/failures` be organiser-only?

**A.** Yes, acting with a `member_id` is for organisers only, and a member who tries it is refused. I haven't thought about a full member list. Your call. Yes, `GET /export`, `GET /log` and `GET /mail/failures` are for organisers only.

**Q44.** Organiser and member management: can organisers create other organisers (`organiser: true` on POST /members) and demote or remove them, with the last remaining organiser protected from removal or demotion (and the first organiser from `ORGANISER_EMAIL` unremovable)? Does that first organiser need a name and phone, or may they start with placeholders? When someone is removed or demoted, should their sessions and unused login links stop working immediately, and may the same email address be re-added later (reactivating the old record) or is it refused as a duplicate?

**A.** I haven't thought about organisers creating, demoting or removing other organisers, or about the first organiser's details. Your call. A member who is removed is switched off and can't log in any more. I haven't thought about demotion or about re-adding a removed address. Your call.

**Q45.** Which time zone is 'club time' for the 09:00 reminder (e.g. Europe/London, following daylight saving)? Where does the club config (`reminder_days`, `reminder_hour`, timezone) live: a config file (which path or name, repo or DATA_DIR), or environment variables? Should the defaults be 2 days and 9:00, and should changes apply without a restart?

**A.** It's the club's own zone, set once as `timezone` in `DATA_DIR/config.json`, and `Europe/London` if it isn't set. Everyone is in one place, so 9:00 must mean 9:00. The defaults are `reminder_days` 2 and `reminder_hour` 9. The file is read at start, so a change needs a restart.

**Q46.** Who are a trip's contacts for `reply_to`? Are they set by organisers on POST/PATCH /trips (as member ids, or names plus emails), and is that required? What should `reply_to` contain (names and emails, or names only), who can see these addresses, and what happens if none are given (default to the creating organiser or a club default address)?

**A.** Each trip has `contacts`, a list of organiser member ids. It starts as the organiser who made the trip and can be changed with `PATCH /trips/{id}`, so it isn't required. `reply_to` is a list of all the contacts' addresses, and if none are left it falls back to `club_contact` in the config. I haven't thought about who can see those addresses. Your call.

**Q47.** When an organiser changes a trip's start time, should going and waiting people be emailed about the change, and should the reminder be rescheduled and re-sent for the new time (once per start time) even if one was already sent?

**A.** I haven't thought about that. Your call.

**Q48.** What should GET /trips show? Please confirm the field names: for example `going_names` as 'Mary O.' (or just the one word for single-name members) and `places_taken` for members without a place, and whether organisers see full going/waiting lists in GET /trips or only in GET /trips/{id}. How do members request past trips (e.g. `?include_past=true`), does a trip become past once its start has passed, and are cancelled past trips included? Can members still see their own `me` status on cancelled or past trips while rosters stay hidden from non-participants? Should the 'offered' state in `me` stay unused, so `me` is just going, waiting (with position) or none?

**A.** It's not `going_names`. A member with a place gets `going`, a list like `{"name": "Mary O."}`, and a one-word name is shown whole. A member without a place sees only how many are going, as `places_taken`. I haven't thought about whether organisers get the full lists in `GET /trips`, how past trips are requested, when a trip counts as past, cancelled past trips, or `me` on cancelled and past trips. Your call. No, keep `offered`: `me` can be going, waiting with `position`, offered, or none.

**Q49.** Trip rules: must `places` be a whole number of at least 1 and a new trip's start be in the future (otherwise 4xx)? Should sign-up on a cancelled trip be refused and drop-out succeed harmlessly? Should overlapping trips be allowed (no blocking, since trips have no end time)? Should unknown fields on trips and members be rejected, or stored and ignored so the front end can add fields like location later?

**A.** I haven't thought about limits on places or start dates. Your call. I haven't thought about sign-ups or drop-outs on a cancelled trip. Your call. I haven't thought about overlapping trips. Your call. I haven't thought about unknown fields. Your call.

**Q50.** For the organiser-only audit log (`GET /log`): what fields should an entry have, and should it record only successful organiser actions or also automatic changes (promotions, reminders sent), member adds, removals and role changes, and failed or refused attempts? Should it support filters (by trip or member)?

**A.** Each entry in `GET /log` has `at`, `by`, `action`, `member` and `trip_id`, with `by` and `member` as email addresses. It records what an organiser does to a trip or on someone's behalf. That's so someone can check when a member says "I never dropped out." I haven't thought about automatic changes, member adds, role changes, refused attempts or filters. Your call.

**Q51.** Export and import: should `GET /export` omit login tokens and sessions (so everyone logs in again after a restore) and include members, trips, signups, log and mail history? Should `IMPORT_FILE` apply only on first start with an empty DATA_DIR (ignore, refuse to start, or overwrite if data exists)? Is it fine for exports from older versions to always load into newer ones via a versioned export format?

**A.** I haven't thought about whether tokens and sessions go in the export. Your call. The export is everything, including the log and the failed mail. A server started with `IMPORT_FILE` and an empty `DATA_DIR` loads it. I haven't thought about what happens if data is already there. Your call. Versioning the export format is up to you.

**Q52.** Email handling: should the MAIL_SENDER `send(message)` receive a plain dict (`to`, `subject`, `body`, `kind`, `reply_to`) and raise on failure, with failures listed in `GET /mail/failures` (retried automatically or just kept for organisers; are old outbox files re-sent through a future real sender or left as history)? Should wording templates use simple placeholders like {name}, {trip_title}, {starts_at} (subject on the first line), falling back to a built-in default if a template is broken? What should reminders say about dropping out, and should organiser-on-behalf or cancellation emails name the organiser or just say it happened? If the server restarts after reminders fell due, should they still be sent or dropped once the trip has started?

**A.** `send(message)` gets the same dict that would have been written to the outbox. If sending fails, the action still goes through and the mail is kept for organisers at `GET /mail/failures`, so a sign-up isn't lost when the mail service is down. I haven't thought about retries, old outbox files, template placeholders, broken templates, the exact drop-out wording, or naming the organiser. Your call. A reminder that fell due while the server was down is sent once. I haven't thought about one whose trip has already started. Your call.

**Q53.** Security: should login tokens and sessions be stored hashed, outbox files with login links be owner-only readable, the server accept only 127.0.0.1 behind a trusted HTTPS proxy, and request body size and malformed input be limited? Should the login-link rate limit also throttle wrong or reused tokens on `POST /login` per client address, and at what limit?

**A.** How tokens, files and the network are secured is up to you. I haven't thought about throttling wrong tokens. Your call.

**Q54.** Should API paths stay unversioned exactly as in CONTRACT.md, with any later breaking change under a new prefix (e.g. /v2/) or coordinated with the front-end builder? Which fields (e.g. `me`, `reply_to`, `cancelled`, `places_taken`) can the front end rely on never being renamed or removed, and may new fields be added to replies at any time without being a breaking change?

**A.** That's up to you. I haven't thought about which fields the front end can rely on. Your call.

**Q55.** Future growth: is one club per installation certain, or should every record carry a club identifier? Might you need per-trip settings (own reminder lead time, dropout cutoff, extra guests), a 'my trips' list, self-service profile edits, or roles like trip leader, so permission checks should stay in one extensible place? Should audit and trip history be kept forever, and will members or trips grow well beyond about 200 members and a few dozen trips a year, so storage should be ready to move to a database?

**A.** I haven't thought about several clubs or per-trip settings. Your call. I haven't thought about a 'my trips' list or self-service profile edits. Your call. Any organiser can do anything on any trip, and each trip just has a list of contacts. History is kept because the club wants it, but I haven't thought about how many years. How storage grows is up to you.
