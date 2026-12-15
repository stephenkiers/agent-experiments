# Questions put to the client, and the client's answers

**Q1.** When a place frees up because someone drops out and people are waiting, should the first person on the waiting list be promoted automatically and emailed, or should an organiser decide?

**A.** Automatically, to the first person waiting, and they get an email. It's fair and it's no work for the organiser.

**Q2.** If an organiser raises `places` on a trip with a waiting list, should enough people from the front of the waiting list be promoted automatically (and emailed) to fill the new places?

**A.** Yes, they move up by the normal rules and each one gets an email. Nobody should be waiting while a seat sits empty.

**Q3.** If an organiser lowers `places` below the number currently going, should the change be refused with a 4xx, or should the most recent sign-ups be moved to the waiting list (and if so, where on the list, and should they be emailed)?

**A.** Neither. Nobody is removed. The trip is just over-full and takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q4.** How long before a trip starts should the reminder be sent, and should it go only to people who are going, or also to people on the waiting list?

**A.** Two days before, at 09:00 club time, and only to people who have a place. That leaves time to fill a freed place before the last 24 hours. Put the numbers in the config as `reminder_days` and `reminder_hour`.

**Q5.** If a trip is created, edited, or someone signs up when the trip is already inside the reminder window, should the reminder go immediately, be sent once, or be skipped? And if the clock jumps past several reminder times at once, should every missed reminder for trips not yet started be sent (each only once), and those for started trips skipped?

**A.** If someone gets a place after the reminder time has passed, their reminder goes at once, one time. If the clock jumps, each reminder still goes exactly once. Skipping reminders for trips that have already started, and what to do when a trip is created or edited late, I haven't thought about. Your call.

**Q6.** If someone is promoted from the waiting list (including after another member dropped out following a reminder) while the trip is within the reminder window, should they get both the promotion email and a reminder, or only the promotion email?

**A.** Both. If they get a place after the reminder time, the reminder goes to them at once, one time.

**Q7.** When a trip is cancelled, should everyone going or waiting be emailed (and what should the email contain beyond title and start time), should signup and dropout then be refused, and should pending reminders stop?

**A.** Yes, everyone going or waiting gets an email, and the trip stays in the list with `cancelled: true`, because a trip that vanishes makes people phone. What else goes in that email, refusing sign-ups afterwards, and stopping reminders I haven't thought about. Your call.

**Q8.** If an organiser changes the start time (or title) of a trip, should everyone going or waiting be emailed about the change, and should the reminder move to the new time (including re-sending if it was already sent)?

**A.** I haven't thought about that. Your call.

**Q9.** How long should a login link stay valid, and is it single-use? What should happen if it is used twice or after it expires, and what should the login email say about this?

**A.** Seven days, and it can be used more than once. Members open mail days late and click twice, and nothing here is worth stealing. After seven days it stops working. What the login email says about that I haven't thought about. Your call.

**Q10.** What should `POST /login/request` do for an email that isn't a member (or belongs to a deleted member): return 200 with no email sent so that outsiders cannot discover who is a member, or return a 4xx? Should only people added by an organiser be able to log in (no self-registration)?

**A.** Give exactly the same reply whether the email belongs to a member or not, and send no mail if it doesn't. Otherwise anyone can find out who's in the club. And yes, only people an organiser has added can log in. Nobody registers themselves.

**Q11.** How long should a session last (fixed lifetime or extended with use), and should the clock in now.txt moving forward expire it?

**A.** Ninety days, counted by the club's clock. Whether it stretches with use I haven't thought about. Your call.

**Q12.** When an organiser deletes a member who is going or waiting on trips, should their places be freed (including on past trips?) with waiting people promoted and emailed?

**A.** They aren't deleted, they're switched off, because we want the trip history. Their places on future trips are freed and passed on by the normal rules, with an email to whoever moves up. Past trips still show them.

**Q13.** When a member is deleted, should their sessions and login links stop working immediately, and should the deleted member get an email?

**A.** Yes, they can't log in any more. They don't get an email.

**Q14.** Can organisers create other organisers (`POST /members` with `"organiser": true`) and demote or remove organisers? By what call, and who is allowed to do it?

**A.** I haven't thought about that. Your call.

**Q15.** Must there always be at least one organiser? Should deleting or demoting the last organiser be refused, and can an organiser delete themselves? Can a member remove their own membership?

**A.** I haven't thought about that. Your call.

**Q16.** When an organiser is demoted or promoted, should their existing sessions lose or gain organiser rights immediately, or only at next login?

**A.** I haven't thought about that. Your call.

**Q17.** Is `ORGANISER_EMAIL` used only to create the first organiser on first start, or re-applied on every start (restoring them if removed)? Is that person special if they leave or are removed?

**A.** I haven't thought about that. Your call.

**Q18.** What should happen when a member signs up for a trip they are already going on or already waiting for: an error, or a harmless repeat of the current status?

**A.** A harmless repeat. Give a 200 with their current state, same place or same waiting position, and never take a second place. They click twice, and an error makes them phone.

**Q19.** What should happen when a member drops out of a trip they are neither going on nor waiting for: an error, or a harmless 200?

**A.** A harmless 200 with their current state. An error just makes them phone the organiser.

**Q20.** When someone who dropped out signs up again, should they go to the back of the waiting list with a new sign-up time (strictly first-come-first-served)?

**A.** Yes, they go to the back.

**Q21.** When someone on the waiting list drops out or their position changes, should the people behind them move up, and should they be notified of the new position or only when they actually get a place?

**A.** Yes, the people behind move up, and the list has no gaps. Emailing them when their position changes I haven't thought about. Your call.

**Q22.** Should signup and dropout be refused once a trip has started, and should there be a cut-off before the start (e.g. 24 hours) after which dropouts are refused or flagged?

**A.** Yes, both are refused once the trip has started, with a plain message saying it has started, and they still show as going. There's no cut-off before the start, though. A late drop-out still frees the place.

**Q23.** Should creating or editing a trip with `starts_at` in the past, `places` of zero or negative, or non-integer `places` be refused?

**A.** I haven't thought about that. Your call.

**Q24.** Should `GET /trips` include cancelled and past trips (marked, e.g. `cancelled: true`), or hide them? Are there trips (e.g. drafts or cancelled) that must be hidden from some members?

**A.** Cancelled trips stay in the list marked `cancelled: true`, because a trip that vanishes makes people phone. Past trips are left out unless someone asks for them. Hiding trips from some members I haven't thought about. Your call.

**Q25.** Should members be able to see other members' names, phones, emails or the going/waiting lists anywhere, or only organisers (members seeing only basic trip fields)?

**A.** A member who has a place sees the others going as first name and initial, like "Mary O." Phone numbers and full names are for organisers only. A member without a place just sees how many are going. Phone numbers must not get around.

**Q26.** Should an organiser be able to sign up for trips and join waiting lists like a member, counting towards places?

**A.** I haven't thought about that. Your call.

**Q27.** What status codes do you want for refused calls: 401 for missing or bad sessions, 403 for members calling organiser endpoints, 404 for unknown trips or members, 400 or 422 for bad input?

**A.** The codes are up to you. Every refusal does need a `message` in a full plain sentence a member could read, because the screens will show it as it is.

**Q28.** What should `POST /members` do if the email already exists (case-insensitively): refuse with 409 or return the existing member?

**A.** Refuse it. Every member has their own address, compared ignoring case and spaces.

**Q29.** Should cancelling an already cancelled trip be an error or a harmless 200?

**A.** I haven't thought about that. Your call.

**Q30.** Should signup, drop-out and promotion each send a confirmation email to the member (with waiting position if waiting), and should one be sent if an organiser removes them from a trip? Should each change email be a separate file even when one action triggers several?

**A.** Yes to getting a place off the waiting list, they're emailed. Yes when an organiser signs them up or drops them out, they're emailed too. A confirmation for their own sign-up or drop-out I haven't thought about, and separate files is your call.

**Q31.** Should a new member added via `POST /members` get a welcome email explaining how to log in, or nothing until they request a login link?

**A.** I haven't thought about that. Your call.

**Q32.** What should the emails look like: plain English text, the club's name and sign-off, a sender or contact line, time zone for start times, the member's own status, and any organiser-added text such as a meeting point? Should they contain only trip details and no other member's details?

**A.** Plain text, and replies go to a real person, the trip's contacts, never a no-reply address. They reply to emails. Put the addresses in `reply_to` on each mail. Ask me about specifics.

**Q33.** Should organisers receive any emails themselves (trip full, short-notice dropout, new waiting-list entry), and if so all organisers or only the trip's creator?

**A.** I haven't thought about that. Your call.

**Q34.** Does each trip have an owning organiser, or can any organiser edit or cancel any trip? What happens to trips when their organiser leaves?

**A.** Any organiser can do anything on any trip. Each trip has `contacts`, a list of organisers, set with `PATCH /trips/{id}`. It starts as whoever made the trip, and if none are left, replies go to the `club_contact` from the config.

**Q35.** Should a member see or change only their own sign-ups, with signup and dropout always applying to the logged-in member (no member_id in the body)? Should members be able to see their own details and ask for deletion?

**A.** Yes, a member only acts for themselves. An organiser can act for someone by putting `member_id` in the body, and a member trying that is refused. Seeing their own details or asking for deletion I haven't thought about. Your call.

**Q36.** Should login requests be rate limited per email and per client (e.g. about 5 per hour per email), and if a member requests several links, should earlier unused links stay valid or be cancelled by the newest?

**A.** At most 3 links per email address per hour, counting addresses that aren't members too. That stops someone filling a member's inbox. Per client limits, and whether earlier links get cancelled, I haven't thought about. Your call.

**Q37.** When a member is deleted, should their name, phone and email be erased from stored data and past trip records (keeping only an anonymous id), or must anything be kept? How long should past-trip attendee data be retained?

**A.** Nothing gets erased. A removed member is switched off, not deleted, and past trips still show them, because the club wants its trip history. How long to keep it I haven't thought about. Your call.

**Q38.** If two signups arrive at the same moment for the last place, is it enough that exactly one gets `going` and the other `waiting` (all changes serialised)?

**A.** Yes. Exactly one gets the place, the other waits, and the waiting order follows arrival. And a sign-up that was confirmed must survive the server being killed.

**Q39.** Should organiser actions (creating or cancelling trips, deleting members, changing places) be written to an audit log under DATA_DIR that organisers can't edit?

**A.** Yes. Anything an organiser does for someone else or to a trip is recorded with who and when, and organisers can read it at `GET /log`. When a member says "I never dropped out", someone has to be able to check. Where it lives is up to you.

**Q40.** Which time zone is 'club time' (e.g. Europe/London, which has daylight saving)? It is used for the 09:00 reminder, for start times written in emails, and for edge cases such as a trip starting before 09:00 on the reminder day or at 08:00 two days later.

**A.** The club's own time zone, set once in `config.json` as `timezone`, an IANA name, with `Europe/London` if it's absent. Everyone is in one place, so "9:00" must mean 9:00. Times in mail are written in that zone as 24-hour `HH:MM`. The early-morning edge cases I haven't thought about. Your call.

**Q41.** What is the club's name and how should emails be signed off (e.g. 'The Hillside Walkers' or a person's name)? What address should be the default `club_contact` for replies when a trip has no contacts left (ideally a shared mailbox that outlives any one volunteer), and should login emails use that same address as `reply_to`?

**A.** The club's name goes in the config as `club_name`. How emails are signed off I haven't thought about. Your call. `club_contact` is a setting in the config, and the club fills in whichever address it wants. Whether login emails use it as `reply_to` I haven't thought about either. Your call.

**Q42.** If a removed (switched off) member's email is added again with `POST /members`, should it reactivate the same member with their trip history (suggested), or be refused as a duplicate or blocked so the old record stays the only one for that address?

**A.** I haven't thought about that. Your call.

**Q43.** Which rules apply to organiser accounts? Should only organisers be able to create other organisers (POST /members with organiser true), and may an organiser demote another organiser? Should demoting or deleting an organiser end their existing sessions immediately? Must the last active organiser be protected from deletion or demotion, including by themselves? Should ORGANISER_EMAIL apply only on first start, so a later-removed organiser is not silently restored on restart?

**A.** I haven't thought about any of that. Your call.

**Q44.** Should trips have a meeting point or notes field (set when creating or editing a trip) that is printed in the signup, promotion, reminder and cancellation emails, and if so what should it be called?

**A.** I haven't thought about that. Your call.

**Q45.** Should a trip that starts at exactly the current time count as 'started' (signup and dropout refused), so that the start moment itself is already closed?

**A.** I haven't thought about that. Your call.

**Q46.** Besides the going/waiting list in GET /trips/{id}, may organisers see members' email addresses and phone numbers in any other call (e.g. a member list)? Should a member be able to see their own details (name, phone, email) and their own sign-up status on GET /trips, without seeing anyone else's email or phone?

**A.** Other calls showing organisers phones and emails I haven't thought about. Your call. When a member reads a trip, they see their own state under `me`: going, waiting with their position, offered, or none. Their own details, and their status on the `GET /trips` list, I haven't thought about. Your call.

**Q47.** Should emails to members ever include another member's name or phone, or only the trip details and the recipient's own status? Should the trip contacts' reply_to addresses be visible to members in trip data, or only appear on outgoing mail?

**A.** Never another member's phone number, because phone numbers must not get around. The rest of what goes in, and whether members see the contacts' addresses in trip data, I haven't thought about. Your call.

**Q48.** Where should the config (`reminder_days`, `reminder_hour`, `club_contact` and the time zone) live (suggested `DATA_DIR/config.json`, with defaults 2 and 9)? Should organisers be able to change `club_contact`, `reminder_days` and `reminder_hour` through the service (e.g. a `PATCH /config` call, recorded in the log), or is editing the file and restarting fine when roles change hands?

**A.** Yes, `DATA_DIR/config.json`, read at start, with `reminder_days` 2 and `reminder_hour` 9 as defaults, plus `timezone` and `club_contact`. The numbers will be argued about at committee, so they stay out of the code. Changing them through the service I haven't thought about. Your call.

**Q49.** How should `GET /trips` be asked to include past trips (suggested query parameter `?include_past=true`), and may I use that?

**A.** Past trips are left out unless someone asks for them. What the parameter is called is your call, so `include_past=true` is fine.

**Q50.** Should the audit log from GET /log also record logins, failed login attempts and refused calls, or only organiser actions? When an organiser acts for a member with member_id in the body, should the log and the member's email say an organiser did it (without naming which organiser to the member)?

**A.** Only what an organiser does for someone else or to a trip, with who and when. That's so someone can check when a member says "I never dropped out". Logins and refused calls I haven't thought about, and neither have I thought about how the member's email words it. Your call.

**Q51.** Should the login token and session values be stored only as hashes on disk? Is it acceptable that anyone with read access to DATA_DIR (including the outbox, which holds login links) can log in as any member? Is it fine to generate secrets with the secrets module (128 bits or more) and compare them in constant time?

**A.** That's up to you.

**Q52.** Should login links be limited to one live link per member (a newer link cancels older ones), or may several be valid at once up to the limit? Should the 3-per-hour limit be a rolling hour by the club's clock, and should a rate-limited request get the same 200 reply as always so it reveals nothing?

**A.** Yes, a request over the limit gets exactly the same reply as always, it just sends no mail. One live link at a time and how the hour is counted I haven't thought about. Your call.

**Q53.** May the server refuse oversized or malformed request bodies (e.g. over 64 KB) with a 4xx, and cap field lengths for name, title and email?

**A.** That's up to you, as long as any refusal carries a `message` in a plain sentence a member could read.
