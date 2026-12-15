# Questions put to the client, and the client's answers

**Q1.** When a place becomes free (someone drops out), should the first person on the waiting list be promoted automatically in strict first-come order and emailed, with no confirmation step or organiser approval? Or should an organiser decide or the person confirm within a time limit?

**A.** Automatically, to the first person waiting, and they're emailed. It's fair and it's no work for the organiser.

**Q2.** If an organiser raises the number of places on a trip, should waiting people be promoted automatically, in order, to fill the new places?

**A.** Yes. They move up by the normal rules and each one gets an email.

**Q3.** If an organiser lowers the places below the number already going, should the change be refused, should everyone going stay and only new sign-ups stop, or should the most recent sign-ups be bumped to the waiting list (with an email)?

**A.** Nobody is removed. The trip is over-full and takes no more sign-ups, and a drop-out moves nobody up until it's back below the new number. The organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q4.** When an organiser cancels a trip, should everyone going or waiting be emailed, should its reminders stop, and should the trip still appear in GET /trips (marked cancelled) or disappear? Should members see cancelled trips or only organisers?

**A.** Everyone signed up or waiting gets an email, and the trip stays in the list marked cancelled, `"cancelled": true`. A trip that vanishes makes people phone. I haven't thought about the reminders. Your call.

**Q5.** Should sign-up be refused (with an error) for trips that have already started or been cancelled, and should dropping out be refused after the start?

**A.** Yes, nobody signs up once a trip has started. For cancelled trips I haven't thought about it, so that's your call. Dropping out after the start is refused too, with a plain message that the trip has started, and they still show as going.

**Q6.** Is there a cut-off for signing up or dropping out (e.g. no changes within 24 hours of the trip), or a sign-up deadline? Should a late dropout be treated differently, such as flagged to organisers?

**A.** No cut-off before the start. In the last 24 hours (`late_window_hours` in the config) a freed place isn't handed out automatically. Everyone waiting is emailed and the first to accept with `POST /trips/{id}/accept` gets it, because someone moved up an hour before may never see it. I haven't thought about flagging late drop-outs to organisers. Your call.

**Q7.** How long before a trip should the reminder be sent (e.g. 24 hours), how many reminders are wanted, should the timing be configurable later or per trip, and should waiting people receive it or only those going?

**A.** One reminder, two days before at 09:00 club time, only to people with a place, and it says how to drop out. Two days gives time to fill a freed place before the 24-hour rule starts. The days and hour live in the config as `reminder_days` and `reminder_hour`. Per trip I haven't thought about. Your call.

**Q8.** If someone signs up, or is promoted from the waiting list, after the reminder time has already passed, should they get a reminder immediately, later, or none?

**A.** They get the reminder straight away, once.

**Q9.** If an organiser changes a trip's start time (or title), should going and waiting people be emailed, and should the reminder move to the new time? If a reminder was already sent, should there be a second one?

**A.** I haven't thought about that. Your call.

**Q10.** When an organiser deletes a member, should their trip places be released (promoting waiting people and sending emails), their sessions and login links stop working immediately, and the member be notified? Should their past history be kept, anonymised or removed? If the same email is added again later, do they start fresh?

**A.** Switch them off, don't delete them. They can't log in any more, their places on future trips are freed and passed on by the usual rules, and past trips still show them. They aren't sent any mail. Adding the same email again later I haven't thought about. Your call.

**Q11.** Can an organiser delete or demote themselves or the last remaining organiser, or should that be blocked?

**A.** I haven't thought about that. Your call.

**Q12.** Can organisers create other organisers (POST /members with organiser: true), and promote or demote existing members through the API?

**A.** I haven't thought about that. Your call.

**Q13.** For POST /login/request with an email that is not a member, should the server answer 200 identically and send nothing, so outsiders cannot discover who is in the club, or return a clear error?

**A.** Same reply either way, the same status and body, and nothing is sent to a stranger. Otherwise anyone can find out who's in the club.

**Q14.** How long should a login link be valid (e.g. 15 minutes), should it be usable only once, and how long should a session last (e.g. 7 days)? Might the club want to change these later?

**A.** A link works for 7 days and can be used more than once, and staying logged in lasts 90 days. Members open mail days late and click twice, and nothing here is worth stealing. Changing those later I haven't thought about. Your call.

**Q15.** Should the server rate-limit repeated login requests and wrong tokens (e.g. max 5 login emails per address per hour) to prevent email flooding and guessing?

**A.** At most 3 login links per address per hour, counting addresses that aren't members too. The reply stays the same, it just sends no mail. That stops someone filling a member's inbox. Wrong tokens I haven't thought about. Your call.

**Q16.** Can members see who else is going or waiting (names, phones, emails) or only counts? Should the going/waiting lists and phone numbers be visible to organisers only?

**A.** A member with a place sees the others going as first name and initial, like `{"name": "Mary O."}` in a `going` list. A member without a place sees only how many are going. Phone numbers and full names are for organisers only, because phone numbers mustn't get around. Members don't see the waiting list at all.

**Q17.** Should members see their own status (going, waiting, and position) on a trip in GET /trips and GET /trips/{id}?

**A.** Yes. Reading a trip, they get `me` with their `status` (going, waiting, offered or none) and their `position` when waiting. They aren't shown how long the list is or who's on it.

**Q18.** Should GET /trips include past and cancelled trips or only upcoming active ones, should it be filterable, and in what order? Does the club need a record of past trips and attendance?

**A.** Soonest first, with past trips left out unless asked for. Cancelled trips stay in, marked cancelled. Filtering I haven't thought about. Your call.

**Q19.** Which events should trigger emails (sign-up confirmation, waiting-list placement, change in waiting position, promotion, dropout, cancellation, time/title change, places reduced, member removed)? Should organisers also receive copies, and should any be switchable off?

**A.** Every mail is plain text from a person, and replies go to the trip's contacts through `reply_to`, never a no-reply address. Members reply to emails and a person must get them. Ask me about specifics.

**Q20.** If a member signs up twice for the same trip, or drops out when not signed up, should that be an error or quietly return the current status? Does a member who drops out and signs up again go to the back of the waiting list, and is there a limit on how often they can do this?

**A.** No error. It succeeds and returns where they stand now, because they click twice and an error makes them phone. Someone who drops off the waiting list and signs up again goes to the back. A limit on how often I haven't thought about. Your call.

**Q21.** Should members sign up and drop out only for themselves? Could organisers add or remove a member on that member's behalf (e.g. phone-ins, no-shows), with emails and waiting-list movement? Could members need to sign up guests or family groups?

**A.** Organisers can sign a member up or drop them out on their behalf by passing `member_id`, and the member is emailed. Some members phone. A member may also bring one named guest per trip with `guest_name`, and the guest takes a place. No more than one guest, since that crowds members out.

**Q22.** Can organisers also sign up for trips and go on waiting lists like any member, or do they only manage trips?

**A.** I haven't thought about that. Your call.

**Q23.** Can a member sign up for a trip that overlaps in time with another trip they are already going on?

**A.** I haven't thought about that. Your call.

**Q24.** What are the rules for creating or editing a trip: should places_taken count only those going, are zero or very large places allowed, and should a start time in the past be refused on creation?

**A.** `places_taken` counts the places used by people going, and a booking with a guest counts as 2. Zero or huge numbers and past start times I haven't thought about. Your call.

**Q25.** Are trips always a single start moment, or can some run over several days? Does anything (such as 'already started' or reminders) depend on an end time or duration?

**A.** I haven't thought about that. Your call.

**Q26.** Can members change their own name, phone or email, or only organisers? Should organisers be able to edit members' details through the API, including email changes?

**A.** I haven't thought about that. Your call.

**Q27.** Do the screens need a way for organisers to list all members (a GET /members call with names, emails, phones and organiser flags), which the contract does not include?

**A.** I haven't thought about that. Your call.

**Q28.** Can the same email address belong to more than one member? Should email matching ignore upper/lower case, and should adding an email that already belongs to a member be refused?

**A.** Every member has their own address. Compare addresses ignoring case and spaces, and refuse a second member with the same address.

**Q29.** Are name and phone required when adding a member, and is any format check needed for phone numbers, or is any non-empty text fine?

**A.** I haven't thought about that. Your call.

**Q30.** Is there any limit on the size of a waiting list, or can it grow without limit?

**A.** I haven't thought about that. Your call.

**Q31.** Should a member be able to log out and end their session early, and should requesting a new login link cancel earlier unused links?

**A.** I haven't thought about that. Your call.

**Q32.** At startup: if ORGANISER_EMAIL changes between restarts or is missing, should it only be added if not already present, and should the server refuse to start without it? Does the first organiser need a name and phone or can placeholders be used? If now.txt is missing or invalid, should the server fall back to the system clock and log a warning?

**A.** I haven't thought about that. Your call.

**Q33.** If the server restarts (crash, deploy, reboot), must trips, sign-ups, waiting lists, sessions, pending reminders and unsent emails all survive? Should a reminder that came due while the server was down still be sent on restart, even if the trip has since started?

**A.** Yes, a sign-up that was confirmed must survive the server being killed, because a lost sign-up strands someone. Each reminder goes out exactly once, restart or not. A reminder that came due while it was down for a trip that has since started I haven't thought about. Your call.

**Q34.** If two people sign up for the last place at the same moment, we must never exceed places or give the same place twice. Is it acceptable to process all changes one at a time in a single server process, with no multiple instances sharing the data?

**A.** Exactly one of them gets it and the other goes on the waiting list in order. How you do that is up to you.

**Q35.** Is it fine to keep personal data as plain files in DATA_DIR with no encryption, and login tokens and sessions stored hashed? Is data expected to stay small (about 200 members, tens of trips) so file storage is fine, or should storage be easy to swap for a database? How long should old trips, outbox files and expired tokens be kept before cleanup?

**A.** That's up to you.

**Q36.** What should emails contain? Only the trip title and time with no other members' details, and in plain English text? Should the wording be fixed in code or editable by the club? Which time zone should times display in (e.g. Europe/London, or UTC)?

**A.** Plain English, plain text. The wording sits in files under `templates/`, one per kind of mail, so the secretary can reword them without touching code. Times are in the club's own zone, `timezone` in the config (Europe/London if not set), written as 24-hour HH:MM. What details go in I haven't thought about. Your call.

**Q37.** Should the server keep an audit log of organiser actions (by member id only, not emails) in DATA_DIR, and is simple console logging enough for operations? Do you want a way to see emails that failed to be written?

**A.** Yes, record what organisers do for someone else or to a trip, with who and when, and let organisers read it at `GET /log`. But use email addresses for `by` and `member`, not ids. When a member says "I never dropped out", someone has to be able to check. If a mail fails, the action still succeeds and the failure is kept for organisers at `GET /mail/failures`. Console logging is up to you.

**Q38.** Is the server only reachable locally or behind your own HTTPS proxy, so it can bind to 127.0.0.1, skip TLS, and send no CORS headers unless the front-end team says otherwise?

**A.** That's up to you.

**Q39.** Does the club expect future extensions that should influence the design: other notification channels (SMS, WhatsApp) with member choice, finer roles (e.g. trip leader managing only their own trips), or extra trip and member fields (meeting point, difficulty, cost, emergency contact, dietary needs)?

**A.** The club will move to a mail service later, so how mail is sent must be swappable by a setting, `MAIL_SENDER`, naming a module with `send(message)`. Other channels, finer roles and extra fields I haven't thought about.

**Q40.** In the last 24 hours, when a place frees up, is it offered to everyone waiting at once, with POST /trips/{id}/accept giving the place to the first person to accept (two simultaneous accepts give exactly one place) and the others staying waiting? Does the offer stay open until the trip starts, with the place left empty if nobody accepts? What does the accept reply look like if the place is already taken? Can only people on that trip's waiting list accept during the late window? Does a member whose me.status is "offered" count toward places_taken or block new sign-ups from strangers, or can anyone who signs up or accepts first take the place?

**A.** Yes. Everyone waiting is emailed at once, the first to accept with `POST /trips/{id}/accept` gets it (one place, however close together the accepts come), and the rest stay waiting. Only people who were sent the offer can take it. Anyone else, or anyone after the place has gone, is told plainly that it's gone. A repeat accept by the winner still succeeds, and as soon as it's taken everyone else offered is emailed that it's gone. If nobody accepts, the offer stays open until the trip starts. If the place is still empty `empty_place_alert_hours` before the start (6 unless changed), the trip's contacts are emailed. Whether 'offered' counts in `places_taken` or blocks a fresh sign-up I haven't thought about. Your call.

**Q41.** For a booking with a guest (guest_name), if only one place is free, should the whole booking go on the waiting list as a 2-place booking, or should the member get the place and the guest be refused? Can a guest be added or removed later without the member dropping out? Should a waiting person who needs two places block those behind them when only one place is free, or can a later single person take it?

**A.** A pair signing up when only one place is free I haven't thought about. Your call. A guest can be added later with a second `POST /trips/{id}/signup` carrying `guest_name`. Removing one I haven't thought about. A pair doesn't block the queue: if one place frees, the single person behind them gets it and the pair stays first in line, because an empty seat is worse than a skipped turn.

**Q42.** Can a non-organiser member only act for themselves (passing member_id gets 403, guest_name is allowed for self only)? When an organiser signs someone up or drops them out via member_id, should that bypass the full-trip and started-trip rules (e.g. adding someone to a started or full trip) or follow the same rules as members? Should organisers be barred from seeing members' login links or sessions and from impersonating them, acting on others only through the explicit member_id parameter, which is logged in GET /log?

**A.** Yes, a member acts only for themselves and is refused if they pass `member_id`. Their own `guest_name` is fine. Nobody signs up for a trip that has started, organisers included. Whether organisers can get round a full trip I haven't thought about. Your call. Whatever an organiser does for someone else is recorded with who and when at `GET /log`, so a member who says 'I never dropped out' can be checked. Keeping organisers away from links and sessions is your call.

**Q43.** Should members' phone numbers and emails never be shown to non-organisers, in API replies or in emails (e.g. 'who else is going')? Should the `me` block and the going list of names ('Mary O.') be returned only to a logged-in member, with guest names kept organiser-only and never in member-visible lists? Should `me` and `going` appear in GET /trips list entries or only in GET /trips/{id}, and how are past trips requested (e.g. ?past=1)?

**A.** Right, phone numbers and full names are for organisers only, because phone numbers mustn't get around. A member with a place sees the others going as `{"name": "Mary O."}` in `going`, and `me` is on `GET /trips/{id}`. Guest names in member views, `me` in the list, and how past trips are asked for I haven't thought about. Your call.

**Q44.** Should organisers be able to sign themselves up for trips and go on waiting lists like members? Can any organiser create other organisers (POST /members with organiser: true), change a member's organiser flag and switch off any member, logged in GET /log, with the last active organiser (and organisers switching themselves off) blocked with a 4xx so the club can't lock itself out?

**A.** I haven't thought about that. Your call.

**Q45.** When a member is switched off, should their existing sessions end immediately and their unused login links be invalidated? If the same email is added again later, should that reactivate the old member record with its history and the new name and phone, rather than creating a new member?

**A.** They can't log in any more once they're switched off, so yes, their sessions and links stop working. Adding the same email again later I haven't thought about. Your call.

**Q46.** When a trip's start time changes, should going and waiting people be emailed and the reminder move to the new time (a fresh reminder sent only if the new reminder time is still ahead and not already sent)? When a trip is cancelled, should sign-up be refused with a clear message, its reminder not be sent, and existing sign-ups left as they are? If a reminder came due while the server was down and the trip has since started, should it be skipped?

**A.** I haven't thought about that. Your call.

**Q47.** For a member who drops out after the late window starts, is anything different about the drop-out itself apart from the offer to those waiting? Should late drop-outs be flagged in the organiser log so organisers can see them, and should organisers also get an email about them?

**A.** Nothing is different about the drop-out itself. The place just goes to whoever accepts first instead of being handed out. Flagging late drop-outs or mailing organisers about them I haven't thought about. Your call.

**Q48.** Where does `reply_to` come from for a trip's emails: a per-trip contact field set at creation (the organiser who created it, or all organisers), or a single club-wide address in the config? What should the mail JSON contain for it?

**A.** Each trip has `contacts`, a list of organiser ids. It starts as the organiser who made the trip and can be changed with `PATCH /trips/{id}`. Replies go to all of them, so the mail file carries `reply_to` as a list of their addresses. If no contact is left, it's the `club_contact` address in the config.

**Q49.** Where should the config live and in what format (e.g. config.json in the repository root, or in DATA_DIR), and what are the exact keys and defaults (late_window_hours, reminder_days, reminder_hour, timezone, the trip contact for reply_to, the login link base URL such as https://club.example)? Is reading it at startup fine, or must changes apply without a restart?

**A.** In `DATA_DIR/config.json`, all keys optional: `club_name`, `timezone` (Europe/London), `reminder_days` (2), `reminder_hour` (9), `late_window_hours` (24), `guest_limit` (1), `empty_place_alert_hours` (6), `claim_hours` (24) and `club_contact`. Reading it at start is fine. The numbers will be argued about at the next committee meeting, so they're not in code. A base URL for links I haven't thought about. Your call.

**Q50.** How should the swappable MAIL_SENDER work: does the default module write the outbox JSON files, and does send(message) receive a dict with to, subject, body, kind and reply_to? Is it correct that this setting comes only from the server's own environment/config (never from an API call or data file) and that a missing or failing module falls back to writing the outbox file? If a mail can't be sent or send raises an error, should it be recorded once at GET /mail/failures with no retry?

**A.** Yes. `MAIL_SENDER` comes from the environment and names an importable module with `send(message)`. The message is the dict that would have been written to the outbox, `reply_to` included, and the default writes the outbox. If a send fails, the action still succeeds and the failure is kept for organisers at `GET /mail/failures`, so a sign-up isn't lost because mail is down. A missing module and retries I haven't thought about. Your call.

**Q51.** What should GET /log and GET /mail/failures return (the shape of each entry, e.g. {"at", "by", "action", "member", "trip"} in a list under `log` and `failures`)? Should both be organiser-only, should failure records store only recipient, subject, kind, time and error (not the email body with the login token), and should login tokens never be written to any log?

**A.** Both are organiser-only. `GET /log` gives `{"log": [{"at", "by", "action", "member", "trip_id"}]}`, with `by` and `member` as email addresses, and the field is `trip_id`, not `trip`. `GET /mail/failures` gives `{"failures": [...]}`. What goes inside a failure record and keeping tokens out of logs I haven't thought about. Your call.

**Q52.** Should I add GET /members for organisers (list with email, name, phone, organiser flag) and PATCH /members/{id} for organisers to edit name, phone, email and the organiser flag, since the screens will need them?

**A.** I haven't thought about that. Your call.

**Q53.** What input validation do you want? Creating a trip: refuse a start time in the past and places below 1 (cap at 500) with a clear error. Adding a member: require a non-empty name, an email containing '@', and a non-empty phone (any text). Also size limits (e.g. 64 KB body, 200 characters for names, refused with 413/400), and member-supplied text (names, guest_name) length-limited and stripped of newlines so it can't inject into email headers or subjects.

**A.** I haven't thought about that. Your call.

**Q54.** Is the following security setup acceptable? Failed POST /login attempts rate-limited to about 10 per minute overall (429), with login tokens long, random and stored hashed. Data files and the outbox readable only by the server's user (mode 0600/0700), since they hold phone numbers and login links.

**A.** That's up to you.
