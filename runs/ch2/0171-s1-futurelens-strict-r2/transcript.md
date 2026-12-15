# Questions put to the client, and the client's answers

**Q1.** When a member drops out of a full trip and people are waiting, should the first person on the waiting list be promoted automatically and emailed, strictly first-come-first-served, or should an organiser decide?

**A.** Automatically. The first person waiting gets the place and is emailed. It's fair, and it's no work for the organiser.

**Q2.** When an organiser increases a trip's places, should waiting people be promoted automatically in order up to the new capacity and emailed?

**A.** Yes. They move up by the normal rules, in order, and each one is emailed.

**Q3.** When an organiser reduces a trip's places below the number already going, should the change be refused, should the latest sign-ups be moved to the waiting list, or should everyone stay and only new places be blocked?

**A.** Everyone stays. Nobody is removed. The trip is over-full and takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself. Anyone who drops out isn't replaced until the numbers are below the new limit.

**Q4.** When a trip is cancelled, should everyone going and waiting be emailed, and should the trip stay visible in GET /trips marked as cancelled (including in the organiser's view) or be hidden?

**A.** Both. Everyone going or waiting is emailed. The trip stays in the list marked `"cancelled": true`. A trip that vanishes makes people phone.

**Q5.** When an organiser changes a trip's start time (or title), should going and waiting people be emailed and should the reminder be rescheduled to the new time?

**A.** I haven't thought about that. Your call.

**Q6.** Should members be able to sign up for or drop out of trips that have already started or been cancelled (the plan is to refuse), and is there any deadline before the trip for signing up or dropping out?

**A.** Once a trip has started, refuse both. Dropping out after the start gets a plain message saying the trip has started, and they still show as going. Money and reservations are the organiser's business. I haven't thought about cancelled trips or an earlier deadline. Your call.

**Q7.** If a member signs up twice for the same trip, or drops out when not signed up, should that be an error or a harmless reply with the current status?

**A.** Harmless. Return 200 with the current state, the same place or the same waiting position, and take no second place. They click twice, and an error makes them phone.

**Q8.** Should a member who drops out and signs up again go to the back of the waiting list, with no penalty?

**A.** Yes, they go to the back, and there's no other penalty.

**Q9.** How long before a trip should the reminder be sent, should it go only to people going (not those waiting), and might you later want several reminders, different lead times or per-member opt-out?

**A.** One reminder, two days before at 09:00 club time, only to people with a place, and it says how to drop out. Two days leaves time to fill a freed place. Keep the numbers in config as `reminder_days` and `reminder_hour`. I haven't thought about several reminders or opting out. Your call.

**Q10.** If the server restarts, should it resume exactly where it left off (trips, signups, waiting lists, login tokens, sessions, pending reminders) and never send a reminder twice or skip one that was due?

**A.** Yes. Nothing that was confirmed can be lost, and each reminder is sent exactly once, restart or not. A lost sign-up strands someone.

**Q11.** If the server was down or the clock jumps past several reminder times, should all missed reminders be sent, or only those for trips that have not started yet?

**A.** Each reminder is sent exactly once, never twice and never skipped. I haven't thought about trips that have already started. Your call.

**Q12.** How long should a login link stay valid, and should it be single-use?

**A.** Seven days, and it can be used more than once. Members open mail days late and click twice. Nothing here is worth stealing.

**Q13.** How long should a session last, should it survive server restarts, and should it be revocable (e.g. when a member is deleted)?

**A.** Ninety days. I haven't thought about restarts. Your call. A member who's removed from the club can no longer log in.

**Q14.** Should a login request for an unknown email still return an identical 200 reply with no email sent, so that membership isn't revealed?

**A.** Yes. The same status and body whether or not the address belongs to a member, and no mail to a stranger. Otherwise anyone can find out who's in the club.

**Q15.** Should login requests be rate-limited per email address or client (e.g. 5 per hour, limited failed token attempts) to prevent email flooding and guessing?

**A.** At most three login links per email address per hour, counting addresses that aren't members too. After that no mail goes out, but the reply looks the same. It stops someone filling a member's inbox. I haven't thought about failed token attempts. Your call.

**Q16.** Should members be able to see who else is going on a trip, or only organisers (the plan is organiser-only, with members seeing just counts)?

**A.** Not quite. A member who has a place sees the others going as first name and initial, like "Mary O.", in a `going` list of `{"name": ...}`. A member without a place sees only how many are going. Phone numbers and full names are for organisers only.

**Q17.** Should a member see their own status (going, waiting, position) on a trip, and should GET /trips include it for the logged-in member?

**A.** Yes. When a member reads a trip, `GET /trips/{id}` has `me` with `status` (going, waiting, offered or none) and `position` when they're waiting. They don't see how long the list is or who's on it. Whether the list view carries it too is your call.

**Q18.** Should past trips remain visible in GET /trips, and should past and cancelled trips be kept indefinitely (history, statistics) or archived or removed after some time?

**A.** Past trips are left out of `GET /trips` unless asked for. I haven't thought about how long to keep them. Your call.

**Q19.** Can organisers create other organisers (organiser: true on POST /members), and can an organiser remove or demote another organiser, themselves, or the last remaining organiser?

**A.** I haven't thought about that. Your call.

**Q20.** When an organiser removes a member (DELETE /members/{id}), should their places be freed, waiting people promoted, their sessions and login links revoked immediately, and the member emailed?

**A.** Switch them off, don't delete them. They can't log in, their places on future trips are freed and passed on by the normal rules, and past trips still show them. The removed member gets no mail.

**Q21.** When a member is deleted, should their personal data (name, email, phone) be erased, keeping only an anonymous record, or kept for history (attendance, safety, insurance), and should the email address become reusable?

**A.** Kept. A removed member is switched off, not deleted, and past trips still show them. The club wants its trip history. I haven't thought about reusing the address. Your call.

**Q22.** Should members only be able to sign up and drop out for themselves, with organisers unable to sign others up through the API, and can organisers sign up for trips as ordinary members?

**A.** No. Organisers can sign a member up or drop them out on their behalf, with `member_id` in the body, and the member is emailed. Some members phone. A member can't do that for anyone else. Whether organisers sign up as ordinary members, I haven't thought about. Your call.

**Q23.** Should members be able to update their own name, phone or email, or only organisers, and should members be allowed more than one email address?

**A.** I haven't thought about that. Your call.

**Q24.** Should creating a member with an email that already exists be refused, is email matching case-insensitive, and should email remain the permanent unique identifier?

**A.** Refused. Every member has their own address. Addresses are compared ignoring case and spaces, so "Ann@x.com" and "ann@x.com" are the same. Whether it stays the permanent identifier, I haven't thought about. Your call.

**Q25.** Are there limits on a trip's places (minimum, e.g. at least 1; 0 allowed?) and on the waiting list size, and may a trip be created with a start time in the past?

**A.** I haven't thought about that. Your call.

**Q26.** Should a member be limited in how many trips they can be signed up for, or is there any rule against overlapping trips?

**A.** I haven't thought about that. Your call.

**Q27.** Should a member who drops out get a confirmation email, and should people on the waiting list be told when their position changes?

**A.** I haven't thought about that. Your call.

**Q28.** May emails to members contain other attendees' details, or only the recipient's own status?

**A.** I haven't thought about that. Your call.

**Q29.** Should the server keep an audit log of organiser actions and member changes (who changed what and when, without phone numbers), and how long must it be kept?

**A.** Yes. Anything an organiser does for someone else, or to a trip, is recorded with who and when, and organisers can read it at `GET /log`. When a member says "I never dropped out", someone has to be able to check. How long to keep it, I haven't thought about. Your call.

**Q30.** Is the personal data subject to GDPR or similar, so that I should plan for data export, deletion on request, and limits on who can see phone numbers?

**A.** I haven't thought about that. Your call.

**Q31.** Is it OK to store login tokens and sessions only as hashes and keep data files readable only by the server's user?

**A.** That's up to you.

**Q32.** Will real email sending (SMTP or a mail service) replace the outbox files, and if so should sending sit behind a replaceable layer with retry and delivery status, and a way to see failed or pending emails?

**A.** Yes, the club will move to a mail service later. Make it swappable by a setting: `MAIL_SENDER` names a Python module with `send(message)`, and the default writes to the outbox. Organisers should be able to list failed mail at `GET /mail/failures`. Retries and delivery status I haven't thought about. Your call.

**Q33.** Should old outbox files, expired tokens and sessions be cleaned up or capped, or kept forever, and can outbox files be treated as write-once?

**A.** I haven't thought about that. Your call.

**Q34.** Should data be stored in a proper embedded database (e.g. SQLite with a versioned schema) so it can grow past 200 members and years of trips, and is a single server process acceptable for the next two years?

**A.** That's up to you.

**Q35.** Do you expect to add other things members sign up for later (events, socials, paid or multi-day trips), or more trip details (location, meeting point, difficulty, cost, end time, description, leader), so that optional fields should be included now?

**A.** I haven't thought about that. Your call.

**Q36.** Might you later need different organiser powers (e.g. trip leaders for their own trips, a treasurer), priority rules, organiser overrides, guests/plus-ones, or several clubs or groups on the same service?

**A.** Any organiser can do anything on any trip. Each trip has a list of `contacts` chosen from the organisers, and replies go to them. Guests are already in: one named guest per member per trip, sent as `guest_name`, and the guest takes a place. Several clubs, I haven't thought about. Your call.

**Q37.** Will other systems (website, mobile app, calendar feeds, payment provider) call this API, so that URLs should be versioned (e.g. /v1/) and response formats kept stable and extensible?

**A.** That's up to you.

**Q38.** Do you need members' signup and trip data exportable (CSV/JSON) or an import path for the current member list, so you are never locked in?

**A.** Yes, the club must be able to leave. An organiser can take everything out as one JSON file with `GET /export`, and a new server started with `IMPORT_FILE` pointing at that file loads it all. Importing the current member list, I haven't thought about. Your call.

**Q39.** Will it run behind HTTPS with a configurable base URL in login links (currently club.example), and should DATA_DIR be backed up and restored while the server is running?

**A.** I haven't thought about that. Your call.

**Q40.** Do you want operational logging beyond /health, e.g. log lines to stdout for each request and error?

**A.** That's up to you.

**Q41.** A member with a guest needs two places. If only one place is free at sign-up, should the member be refused or put on the waiting list as one unit that is never split? And when a waiting unit needing two places reaches the front with only one place free, should it be skipped for the next person who fits, or should the whole list wait until two places are free?

**A.** They go on the waiting list together. A booking is the member plus their guest, and the guest never holds a place alone. When a pair reaches the front and only one place is free, people behind them who need one place go ahead, and the pair stays first in line until two places are free. An empty seat is worse than a skipped turn.

**Q42.** What does the `offered` status in `me` mean, given that waiting people are promoted automatically straight to going? Is there ever a case where a place is offered and the member must accept it, or can `offered` be left out so that only going, waiting and none are used?

**A.** Keep `offered`. In the last 24 hours before a trip, a freed place isn't given out automatically. Everyone waiting is emailed and the first to accept gets it, with `POST /trips/{id}/accept`, which answers `{"status": "going"}`. Someone moved up an hour before might never see it, and the seat goes empty.

**Q43.** Can a member add, change or remove their guest after signing up without giving up their own place? When a member drops out, does the guest go too?

**A.** I haven't thought about changing or removing a guest after signing up. Your call. When the member drops out, the guest goes too.

**Q44.** If a trip's places are reduced below the number already going, so it is over-full, should waiting people be promoted only once the places taken (counting guests) fall below the new limit?

**A.** Yes. Nobody moves up until the places taken, counting guests, are below the new limit.

**Q45.** What time zone is 'club time' for the 09:00 reminder (for example Europe/London), should it follow daylight saving, and should it be a configuration setting?

**A.** It's the club's own time zone, set once in `config.json` as `timezone`, an IANA name, with `Europe/London` if it's absent. It follows daylight saving, so 9:00 always means 9:00 where everyone is.

**Q46.** Reminder edge cases: if the reminder time has already passed when a trip is created or moved, or when someone signs up or is promoted late (under two days before the trip), should they get a reminder straight away or only the confirmation? After downtime or a clock jump, should missed reminders go only for trips not yet started and not cancelled? Should a change of start time or title email the going and waiting members and reschedule the reminder, with one new reminder sent even if the old one was already sent?

**A.** Someone who gets a place after the reminder time gets the reminder straight away, once. Trips created after the reminder time, I haven't thought about. Your call. Each reminder is sent exactly once, never twice and never skipped. Which trips still get missed reminders, and what happens when the start time or title changes, I haven't thought about. Your call.

**Q47.** For trip `contacts`: is it a list of organiser member ids set on trip create and patch, and what is the default if omitted (for example the creating organiser)? Does 'replies go to them' mean a Reply-To on trip emails, or should contacts also get copies of sign-up changes? Should members see who the contacts are (names only, or names with emails), and can organisers read them?

**A.** Yes, `contacts` is a list of organiser member ids, set with `PATCH /trips/{id}`, and it starts as the organiser who made the trip. Replies go to all of them through `reply_to` on the trip's mail, and if none is left, to `club_contact` from the config. Copies of sign-up changes, and who can see the contacts, I haven't thought about. Your call.

**Q48.** Who may see members' personal data? Should `GET /members` exist for organisers to list the club, should organiser views of trips, export and log include email addresses or only name and phone, and should the audit log be organiser-only with no phone numbers? How should guests appear (for example 'Guest of Mary O.' to members in the first-name-and-initial list, and by full guest name to organisers)?

**A.** Phone numbers and full names are for organisers only, and organisers see each guest by `guest_name`. Organisers read the log at `GET /log`. Whether there's a `GET /members`, whether views carry email addresses, and how guests show to members, I haven't thought about. Your call.

**Q49.** Can an organiser create other organisers (`organiser: true` on POST /members)? Should removing or demoting the last active organiser be refused, including an organiser removing themselves or a member who is also a trip contact?

**A.** I haven't thought about that. Your call.

**Q50.** When a member is removed (switched off), should their existing session stop immediately so an old session token is refused? Should an organiser's sign-up or drop-out on their behalf be refused for a removed member, and should an organiser be unable to sign up a member for a trip that has already started?

**A.** Yes, a removed member can't log in any more, so an old session stops working. Nobody can be signed up for a trip that has started, an organiser included. Whether an organiser can act for a removed member, I haven't thought about. Your call.

**Q51.** How should GET /trips handle past and cancelled trips (for example `?past=1` to include past ones, and are cancelled future trips shown by default)? Should organisers see going and waiting lists with phone numbers for cancelled and past trips too? Does GET /log need filtering or paging, or is a simple list of time, actor, action and target enough?

**A.** Past trips are left out unless asked for. How you ask is your call. Cancelled trips stay in the list marked `"cancelled": true`. A trip that vanishes makes people phone. What organisers see on past and cancelled trips, and filtering or paging the log, I haven't thought about. Your call.

**Q52.** If an email fails to send (the mail module raises an error), should the server retry automatically (for example a few retries with backoff, then list it under GET /mail/failures) or just record the failure at once?

**A.** The action still succeeds, and the failed mail is kept so organisers can see it at `GET /mail/failures`. A sign-up must not be lost because the mail service is down. Retries I haven't thought about. Your call.

**Q53.** Should GET /export leave out sessions and login tokens (and include members, trips, sign-ups, waiting lists, sent-reminder state and the audit log), so everyone must log in again after an IMPORT_FILE import?

**A.** Everything the club needs comes out in that one file: trips, members, places, waiting order, the organiser log and the failed mail. Whether sessions and login links come along, I haven't thought about. Your call.

**Q54.** Login security: should the emailed login token work only for the member it was sent to, and should failed POST /login attempts be limited (for example after 10 per client per hour, reject further attempts for a while, even valid ones)?

**A.** Yes, a link gives that member's access and no more. Limiting failed attempts I haven't thought about. Your call.

**Q55.** Deployment and input limits: should the base URL in login links be configurable (for example a BASE_URL environment variable defaulting to https://club.example), and should the server listen only on 127.0.0.1 behind an HTTPS reverse proxy? Should phone and email formats and field lengths be validated, with a request body cap (for example 1 MB, names 100 characters)?

**A.** I haven't thought about that. Your call.
