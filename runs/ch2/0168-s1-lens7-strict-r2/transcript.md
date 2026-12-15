# Questions put to the client, and the client's answers

**Q1.** When a member who holds a place drops out of a trip and people are waiting, should the first waiting person automatically get the place and be emailed, or should an organiser decide or approve it (or should there be a time limit to accept the place)?

**A.** Automatically. The first person waiting gets the place and is emailed. It's fair, and it's no work for the organiser.

**Q2.** If an organiser increases a trip's places, should waiting people be promoted automatically in order (e.g. raising by 3 promotes the next 3) and emailed?

**A.** Yes. They move up by the normal rules, in order, and each one is emailed.

**Q3.** If an organiser reduces a trip's places below the number already going, what should happen: refuse the change, let everyone keep their place and just stop new signups, or move the most recent signups to the waiting list (and email them)?

**A.** Nobody is removed. The trip is just over-full and takes no more sign-ups, and the organiser sorts it out. A drop-out doesn't move anyone up until it's back below the new number. The tool doesn't throw anyone off a trip by itself.

**Q4.** Should sign-up (and drop-out) be refused for trips that have been cancelled or have already started, and should organiser edits to such trips be refused too?

**A.** Nobody can sign up once a trip has started. Dropping out after the start is refused too, with a plain message saying the trip has started, and they stay listed as going. I haven't thought about cancelled trips or organiser edits to them. Your call.

**Q5.** If a member who is already going or waiting signs up again, should that return their current status quietly or be an error? And if a member who is not signed up drops out, should that be a harmless 200 or a 4xx?

**A.** Quietly, both ways. A repeat sign-up returns 200 with their current state, same place or same waiting position. Dropping out when not on the trip is a harmless 200 as well. They click twice, and an error makes them phone.

**Q6.** If someone who dropped out signs up again, do they go to the back of the waiting list (or the end of the going list as a new sign-up)? Should the waiting positions behind a dropped-out waiter shift up?

**A.** They go to the back, like any new sign-up. The waiting positions behind someone who leaves close up, so there are no gaps.

**Q7.** When an organiser removes a member (DELETE /members/{id}), should their places on trips be released, their waiting spots closed up, and waiting people promoted?

**A.** Yes. Their places on future trips are freed and passed on to whoever is waiting by the normal rules. Past trips still show them.

**Q8.** When an organiser removes a member, should that member be emailed?

**A.** No, the removed member gets no mail.

**Q9.** When a member is removed, should their personal data (name, email, phone) be fully erased or should past trip records be kept, should removal be restorable, and should their sessions and unused login links be invalidated?

**A.** They're switched off, not erased, because the club wants its trip history, so past trips still show them. They can't log in any more. I haven't thought about restoring them. Your call.

**Q10.** Can members only be added by an organiser (no self-registration)? And if someone requests a login link for an unknown or deleted email address, should the reply look identical to a known member (200, no email sent) so outsiders cannot discover who belongs, or is an explicit error acceptable?

**A.** Only organisers add members; nobody registers themselves. A link request for an unknown or removed address gets exactly the same reply as a member's, and no mail is sent. Otherwise anyone could find out who's in the club.

**Q11.** How long should a login link stay valid (e.g. 15 minutes), should it be single-use, and should requesting a new link invalidate earlier ones?

**A.** Seven days, and it works more than once. They open mail days late and click twice, and nothing here is worth stealing. I haven't thought about whether a new link cancels the old ones. Your call.

**Q12.** How long should a session last before the member must log in again, and can one member have several sessions at once?

**A.** Ninety days. I haven't thought about several sessions at once. Your call.

**Q13.** Should login requests be rate-limited (e.g. a few per email per hour) to prevent inbox spamming and token guessing?

**A.** Yes, at most three links per address per hour, counting addresses that aren't members too. The reply looks the same either way. It stops someone filling a member's inbox.

**Q14.** Is a member's email address unique and matched case-insensitively (at login and when creating members)? Should creating a member with an existing email be refused with 409?

**A.** Yes. Every member has their own address, compared ignoring case and spaces, and a second member with the same address is refused with a plain message. The exact status code is your call.

**Q15.** Can organisers make other members organisers or demote them (POST /members with organiser true, since the contract shows only false), and can organisers also sign up for trips as members?

**A.** I haven't thought about that. Your call.

**Q16.** Should deleting the last remaining organiser, or an organiser deleting themselves, be refused?

**A.** I haven't thought about that. Your call.

**Q17.** Should an organiser be able to sign a member up for, or remove a member from, a specific trip on their behalf (e.g. phone or paper signups, someone without email access), including overriding the place limit?

**A.** Yes, because some members phone. The organiser's sign-up or drop-out carries `member_id`, plus `guest_name` if wanted, and the member is emailed. A member trying that for someone else is refused. I haven't thought about overriding the place limit. Your call.

**Q18.** What should members see when listing or viewing a trip: only counts (places, places_taken), or also who else is going? Should names and phones be visible to organisers only?

**A.** A member who has a place sees the others going as first name and initial, like `going: [{"name": "Mary O."}]`. A member without a place sees only how many are going. Full names and phone numbers are for organisers only; phone numbers must not get around.

**Q19.** When a member views a trip, should they see their own status (going, waiting with position, or not signed up)?

**A.** Yes. Put it under `me` with a `status` of going, waiting, offered or none, and a `position` when waiting. They aren't shown how long the list is or who's on it.

**Q20.** How long before a trip should the reminder go out (e.g. 24 hours, 2 days), and should each member get at most one reminder per trip?

**A.** One reminder, two days before, at 09:00 club time. That gives time to fill a freed place before the last-24-hours rule kicks in. The numbers go in the config as `reminder_days` and `reminder_hour`.

**Q21.** Should the reminder go only to members who are going, or also to people on the waiting list? Should anyone who dropped out before the reminder time be excluded?

**A.** Only to people with a place, not the waiting list. So anyone who dropped out before then doesn't get one.

**Q22.** If an organiser changes a trip's start time, should everyone going or waiting be emailed, and should the reminder be rescheduled to the new time?

**A.** I haven't thought about that. Your call.

**Q23.** When a trip is cancelled, should everyone going or waiting be emailed, should pending reminders stop, and should signups be kept on record so the cancellation could be undone?

**A.** Yes, everyone going or waiting is emailed, and the trip stays in the list marked `cancelled: true`. A trip that vanishes makes people phone. I haven't thought about stopping reminders or undoing a cancellation. Your call.

**Q24.** If the server was down when a reminder came due (or the clock jumped forward past several reminder times, or past the trip start), should missed reminders still be sent on restart, and exactly once per member per trip?

**A.** Each reminder is sent exactly once per person, whatever restarts or clock jumps happen around the reminder time.

**Q25.** If a trip is created, or a member signs up or is promoted, when it is already less than the reminder lead time before the start, should a reminder be sent immediately or skipped?

**A.** Sent at once, one time, to anyone who gets a place after the reminder time has passed.

**Q26.** Should GET /trips show cancelled trips (marked as cancelled) and past trips to members, or only upcoming active ones?

**A.** Cancelled trips stay in the list, marked cancelled. Past trips are left out unless asked for, and the rest are soonest first.

**Q27.** If the server is stopped, restarted or crashes, should all trips, signups, waiting lists, sessions, login tokens and pending reminders survive intact, and should a restart with an existing DATA_DIR keep all data without duplicating the first organiser (ORGANISER_EMAIL)?

**A.** Yes. Once a sign-up has been confirmed, it has to survive the server being killed, or someone gets stranded. I haven't thought about the first organiser on restart. Your call.

**Q28.** Should simultaneous signups for the last place be handled so places are never oversubscribed?

**A.** Yes. Exactly one gets the last place, and the rest go on the waiting list in the order they arrived. A double-booked seat strands someone.

**Q29.** Should trip creation and editing have validation rules (places a minimum of 1 and any maximum, non-empty title, start time not in the past) that return 400 when broken?

**A.** I haven't thought about that. Your call.

**Q30.** Is there a cutoff for dropping out (e.g. within 24 hours of the start, or after the reminder or signup deadline) after which only an organiser can remove someone, or should late drop-outs be treated differently or flagged to organisers?

**A.** No cutoff; they can drop out right up to the start. In the last 24 hours the freed place isn't handed out automatically. Everyone waiting is emailed, and the first to accept gets it.

**Q31.** Besides promotion, which other emails should be sent: confirmation of signup or drop-out, a waiting-position improvement, and notifications to organisers when someone drops out late or a trip fills up?

**A.** I haven't thought about those. Your call.

**Q32.** If writing an email fails or the outbox is unwritable, should the signup or action still succeed?

**A.** Yes, the action still succeeds. A sign-up mustn't be lost because the mail is down. Keep the failed mail and let organisers list it at `GET /mail/failures`.

**Q33.** Should organisers be able to view all members (email, name, phone), edit member details, resend a login link, see or revoke sessions, and export the attendee list (e.g. CSV), beyond what the contract lists?

**A.** An organiser can take everything out as one JSON file with `GET /export`, so the club can leave. I haven't thought about the rest. Your call.

**Q34.** Should organisers have an audit log or history of changes (signups, dropouts, promotions, cancellations, member removals) and a record of which emails were sent to whom? If so, which events matter most?

**A.** Yes. Things an organiser does for someone else, or to a trip, are recorded with who and when, and organisers read it at `GET /log`. When a member says "I never dropped out", someone has to be able to check. I haven't thought about a record of sent mail. Your call.

**Q35.** Is plain unencrypted JSON storage on local disk under DATA_DIR acceptable for about 200 members and a few dozen trips per year (with hashed tokens and sessions), or do you have other storage, retention or privacy requirements for data like phone numbers, or expect a move to a real database? Should old outbox files ever be cleaned up?

**A.** That's up to you.

**Q36.** Do you need backups or a restore procedure (e.g. just copying DATA_DIR), and should the server log requests, errors and key actions to stdout or a file in a form a volunteer can read?

**A.** The way to save and restore is the export. `GET /export` gives one file, and a new server started with `IMPORT_FILE` comes back with everything. How the server logs is up to you.

**Q37.** Which things should the club be able to change without a code change (reminder lead time, login link and session lifetime, email wording, link base URL https://club.example)? I plan to use a config file or env vars with defaults.

**A.** The club's numbers live in `DATA_DIR/config.json`, because they'll be argued about at the next committee meeting. That's `club_name`, `timezone`, `reminder_days`, `reminder_hour`, `late_window_hours`, `guest_limit`, `empty_place_alert_hours`, `claim_hours` and `club_contact`. The email wording goes in files under `templates/`, one per kind of mail. I haven't thought about the link lifetimes or the base URL. Your call.

**Q38.** What should the API return for a missing or invalid Authorization (401), the wrong role (403), and an unknown trip or member id (404)?

**A.** The codes are your call. Every refusal must carry a `message` a member could read, as a full plain sentence, because the screens will show it as it is.

**Q39.** Do you expect future needs such as finer roles (trip leaders), more trip fields (location, cost, deposit), guests or multi-person signups, more notification types, opt-out or SMS, or extra endpoints that mean the API should be versioned and extensible?

**A.** Guests aren't a future need, they're needed now. A member can bring one named guest per trip, sent as `guest_name`, and the guest takes a place. Ask me about specifics.

**Q40.** In the last-24-hours window (late_window_hours), when a place frees up and everyone waiting is emailed, how does someone accept it? I'd add POST /trips/{id}/claim, with the first accepter strictly winning and later ones told plainly the place is gone. What do me.status ('offered') and position show for a person while the offer is open, and do they keep their waiting-list position until they accept? What does claim_hours mean, and when it passes with nobody accepting, does the offer stay open first-come to anyone waiting until the trip starts, go to waiting people in order again, or go back to the organiser?

**A.** Call it `POST /trips/{id}/accept` with `{}`, and it answers 200 with `{"status": "going"}`. The first to accept wins, and anyone after that is told plainly that the place has gone. I haven't thought about what their status and position show while the offer is open. `claim_hours` isn't part of the last-24-hours offer, because there it's simply first to accept. If nobody accepts, the offer stays open to everyone waiting until the trip starts, and the trip's contacts get an email if it's still empty `empty_place_alert_hours` before the start.

**Q41.** While a freed place is on offer in the last-24-hours window, is it held for the waiting people only? Should a member who isn't on the list and signs up fresh go onto the waiting list, or can anyone take the place directly? Do places freed by an organiser raising the places or removing a member in that window also follow the offer-and-accept rule instead of automatic promotion?

**A.** The place is offered to everyone waiting, and the first to accept gets it. I haven't thought about someone new signing up while it's on offer. That's your call. Places freed in that window by a removed member or by extra places follow the same last-24-hours rule, not automatic moving up.

**Q42.** Guests and places: does a guest take a place and count in places_taken? If a member signs up with a guest and only one place is free, do both wait together, does the member go and the guest wait, or is the signup refused? When the member drops out, does the guest's place go too, and if the member is waiting, does the guest wait with them as a separate entry? Does guest_limit mean guests per member per trip (default 1) or a total per trip, and is it the only guest-related limit?

**A.** Yes, the guest takes a place, so a booking with a guest counts 2 in `places_taken`. A member and their guest are one booking. If only one place is free, they wait together, and the guest never holds a place or waits alone. When the member drops out, the guest goes too. `guest_limit` is guests per member per trip, 1 by default, and it's the only guest setting.

**Q43.** Guest management and visibility: can a member add, remove or rename their guest later without dropping out themselves, and can a member who is only waiting bring a guest? What happens if the member signs up again with a different guest name? Is only guest_name stored (no guest email or phone), shown to organisers in full with the member who brought them, and to going members as 'Name (guest)'?

**A.** A member adds a guest later by signing up again with `guest_name`. I haven't thought about removing or renaming a guest, a different name on a repeat sign-up, or how other members see a guest. Your call. Only the guest's name is kept, and organisers see `guest_name` on that member's entry in the going and waiting lists.

**Q44.** When an organiser signs someone up on their behalf, does it follow the normal rules (waiting list if the trip is full, refused if the trip has started or is cancelled), or may it override the place limit and make the trip over-full? Can organisers sign up or drop out members after the start time? (I'd suggest the normal rules.)

**A.** Nobody can sign up once a trip has started. I haven't thought about letting organisers go over the place limit, or about organisers dropping someone out after the start. Your call.

**Q45.** What defaults should I use in config.json for missing keys? My proposal is late_window_hours 24, guest_limit 1, claim_hours 6, empty_place_alert_hours 48, timezone Europe/London, club_name 'the club', and club_contact as free text. Should the login link base URL, link lifetime (7 days) and session lifetime (90 days) also be config keys with those defaults?

**A.** Two of those are the wrong way round: `claim_hours` is 24 and `empty_place_alert_hours` is 6. `late_window_hours` 24, `guest_limit` 1 and `timezone` `Europe/London` are right. `club_contact` is an email address, not free text. The link base URL and the link and session lifetimes are your call.

**Q46.** What does empty_place_alert_hours do? Is it an email to organisers when a trip still has unfilled places that many hours before the start, sent once per trip? Who else, if anyone, is alerted?

**A.** It's not about unfilled places in general. It's for a freed place on offer in the last 24 hours that nobody has accepted. If it's still empty that many hours before the start, the trip's contacts get one email. Nobody else is alerted.

**Q47.** Trip changes and reminders: if an organiser moves the start time, should going and waiting people be emailed and the reminder rescheduled? If the old reminder was already sent, should a new one go at the new time, or no second reminder to the same person? Should a reminder be skipped for anyone who no longer has a place when it fires, and should a cancelled trip send no reminders at all?

**A.** I haven't thought about moving the start time or a second reminder. Your call. The reminder only goes to people who have a place, so anyone who has dropped out by then doesn't get one. I haven't thought about reminders for cancelled trips. Your call.

**Q48.** Roles and removal: may an organiser create other organisers with organiser true and sign up as an ordinary member? May the last organiser, or an organiser themselves, be removed or demoted? (I'd refuse that.) Should a removed member's sessions and login links stop working immediately? If the same email is added again, should the old record (id and history) be restored or a new member created? If ORGANISER_EMAIL changes between restarts, does the new address also become an organiser while the old one stays?

**A.** I haven't thought about making organisers, organisers signing up themselves, or removing the last organiser. Your call. A removed member can't log in any more. I haven't thought about adding the same address again or `ORGANISER_EMAIL` changing between restarts. Your call.

**Q49.** Export and import: what exactly goes in the GET /export file (members, trips, signups, waiting order, log, mail failures, reminders already sent, config) and should the format be versioned? Should sessions and login tokens be excluded or dropped on import, so the file isn't a set of working credentials and everyone logs in again? Should IMPORT_FILE apply only when DATA_DIR is empty, with the import ignored or refused otherwise, and what if ORGANISER_EMAIL is also set?

**A.** Everything goes in the `GET /export` file: members, trips, places, waiting order, the organiser log and the failed mail. A server started with `IMPORT_FILE` and an empty `DATA_DIR` must come back the same. I haven't thought about sessions and login links in the file, versioning, a `DATA_DIR` that isn't empty, or `ORGANISER_EMAIL`. Your call.

**Q50.** Email handling: when an email fails to write, should the server retry it automatically (say every minute), or just list it at GET /mail/failures for an organiser to resend by hand, and be dropped from the list once sent? Does a failed reminder count as sent? Should members get confirmation emails for their own sign-up, waiting-list entry or drop-out, or only for changes they didn't cause? Which placeholders do templates need (member name, trip title, start time, club_name, club_contact, link), should a missing or broken template fall back to a built-in default, and should the mail 'kind' values be a fixed list documented in CONTRACT.md?

**A.** The action still succeeds, the failed mail is kept, and organisers see it at `GET /mail/failures`. I haven't thought about automatic retries or whether a failed reminder counts as sent. I haven't thought about confirmation emails either. The wording lives in `templates/` beside `server.py`, one file per kind of mail. The placeholders, the fallbacks and the list of kinds are your call.

**Q51.** Privacy and permissions: should the organiser-only endpoints (GET /export, GET /log, GET /mail/failures, member listing) return 403 to ordinary members? Should members never see others' phone numbers, emails or full names in trips, the log, errors or waiting-list info? Should login tokens and sessions be stored hashed on disk? Should organisers still see removed members' names on a past trip's going list?

**A.** Yes, export, the log and the mail failures are for organisers only; the exact codes are your call. Members never see phone numbers or full names, only first name and initial for others going. Hashing is up to you. Past trips still show removed members.

**Q52.** Config and time display: should config.json be re-read on every use so edits take effect without a restart? If it is missing or invalid, should the server fall back to defaults and keep running, or refuse to start? Should all displayed trip times and emails use the configured timezone (with DST handled, so the 09:00 reminder means 09:00 club time)? Where should club_contact appear: email footers, refusal messages such as 'the trip has started', or both?

**A.** `config.json` is read at start, not on every use, and every key is optional with a default. If it's broken or the time zone is unknown, the server refuses to start with one plain line and doesn't fall back. All times are in the club's zone as 24-hour `HH:MM`, so 09:00 means 09:00 there. `club_contact` is where replies go when a trip has no contacts left. I haven't thought about putting it in footers or messages.

**Q53.** Trip and input validation: should a start time in the past, places below 1 or an empty title be refused with 400, and what are the maximums for places and title length? Should edits to a cancelled or started trip be refused and sign-ups or drop-outs on a cancelled trip refused with a plain message, with cancelling twice harmless? Should unknown trip fields be rejected with 400 or passed through? Should phone numbers be format-checked or stored as given, are field-length and body-size caps acceptable, and do you want an API version prefix or just the exact paths in CONTRACT.md?

**A.** I haven't thought about the validation rules or the limits. Your call. The same goes for changes to cancelled trips, cancelling twice, extra fields and phone formats. Whatever you refuse, the reply needs a plain-sentence `message`. The API prefix is up to you.

**Q54.** Audit log: what does GET /log support for filtering and paging, and which events must be recorded beyond organiser actions on someone else or on a trip (self-signups, drop-outs, promotions, logins)? How long should the log and failed-mail list be kept: forever, or may I trim anything older than a set period such as two years?

**A.** `GET /log` must record what an organiser does for someone else or to a trip, with who, what and when. I haven't thought about filtering, paging, other events or how long anything is kept. Your call.
