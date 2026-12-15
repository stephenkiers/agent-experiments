# Questions put to the client, and the client's answers

**Q1.** When a going member drops out of a full trip and people are waiting, should the first waiting person be promoted to going automatically (and emailed), or should an organiser decide? Should this also happen if the trip is cancelled or already started?

**A.** Yes, the first person waiting gets the place automatically and is emailed. It's fair and it's no work for the organiser. The exception is the last 24 hours before the trip: then nobody is moved up, everyone waiting is emailed and the first to accept gets it, because someone moved up an hour before may never see it. For a trip that has started, nobody can drop out once it's begun, so the question doesn't come up. I haven't thought about cancelled trips; that's your call.

**Q2.** When an organiser raises `places` on a trip with a waiting list, should waiting people be promoted automatically in order (and emailed), up to the new number?

**A.** Yes. They move up by the normal rules, in order, and each one gets an email.

**Q3.** When an organiser lowers `places` below the number already going, what should happen: remove people (who, e.g. the most recent sign-ups, and are they emailed), refuse with a 4xx, or let current members keep their places?

**A.** Nobody is removed. The trip is just over-full and takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q4.** Who may sign up for trips: only people an organiser has added as members, or can anyone who requests a login link join themselves?

**A.** Only people an organiser has added as members, through `POST /members`, and only organisers can do that. Nobody registers themselves, because open sign-up invites strangers on to trips.

**Q5.** Should `POST /login/request` for an unknown email still return 200 without sending any email (so membership can't be guessed), or return an error?

**A.** Give exactly the same reply, same status and same body, whether or not the email belongs to a member, and send nothing to a stranger. Otherwise anyone can find out who's in the club.

**Q6.** How long should a login link stay valid, may it be used only once, what happens on reuse or expiry (4xx?), how long does a session last, and should logging in again invalidate older sessions?

**A.** A link works for 7 days and can be used more than once. Staying logged in lasts 90 days. Members open mail days late and click twice, and nothing here is worth stealing. I haven't thought about the reply on expiry or about older sessions; your call.

**Q7.** If a member signs up for a trip they are already going on or waiting for (double-click, retry), should the call return their current status unchanged or be refused with a 4xx?

**A.** Return their current state with a 200, the same place or waiting position as before. They click twice, and an error makes them phone.

**Q8.** If a member drops out twice, or drops out of a trip they never signed up for, should it be a harmless 200 or a 4xx error?

**A.** A harmless 200 that returns their current state. An error just makes them phone the organiser.

**Q9.** How long before the trip should the reminder be sent (e.g. 24 hours), should it go only to people going or also those waiting, and should the lead time be configurable without changing code?

**A.** One reminder, 2 days before at 09:00 club time, and only to people with a place. It should say how to drop out. Two days gives time to fill a freed place before the 24-hour rule starts. Yes, make it configurable: `reminder_days` and `reminder_hour` in `DATA_DIR/config.json`.

**Q10.** A reminder must never be sent twice for the same member and trip, even after a server restart or a clock change. Is that right?

**A.** That's right. Each reminder goes out exactly once, whatever happens with restarts or the clock.

**Q11.** If the server is down or the clock jumps past a reminder time (or someone signs up less than the lead time before the trip), should a late reminder still be sent as long as the trip hasn't started, or be skipped?

**A.** Send it late, one time. Someone who gets a place after the reminder time should get their reminder straight away.

**Q12.** If an organiser changes `starts_at` after reminders were scheduled or sent, should the reminder move to the new time, should a reminder already sent be sent again, and should going and waiting people be emailed about the change?

**A.** I haven't thought about that. Your call.

**Q13.** When an organiser changes a trip's title or date, should everyone signed up (going and waiting) be emailed about it?

**A.** I haven't thought about that. Your call.

**Q14.** When a trip is cancelled, who should be emailed (going and waiting), and should signup, dropout and reminders be refused for it afterwards (which status code)? Should cancelling twice be a harmless 200?

**A.** Everyone signed up or waiting gets an email, because a trip that just goes quiet makes people phone. I haven't thought about the rest; your call.

**Q15.** Should cancelled trips stay visible in `GET /trips` (marked as cancelled) or be hidden, including for ordinary members?

**A.** Keep them in the list, marked with `"cancelled": true`, and that includes for ordinary members. A trip that vanishes makes people phone.

**Q16.** Can members sign up for or drop out of a trip that has already started or passed? Is there a signup deadline or cutoff (e.g. N hours before), and what is the refusal response?

**A.** No. Nobody can sign up once the trip has started. Dropping out after the start is refused with a plain message saying the trip has started, and they still show as going. I haven't thought about an earlier cutoff; your call.

**Q17.** Should past trips still appear in `GET /trips`?

**A.** No, leave past trips out unless someone asks for them.

**Q18.** When an organiser removes a member, should their places be released (promoting waiting people), their future signups cancelled, their sessions and login links stop working immediately, and should they be told by email?

**A.** They're switched off: they can't log in any more, and their places on future trips are freed and passed on to whoever's waiting. They don't get an email about it.

**Q19.** When a member is deleted, should their history (past signups, sent emails) be kept for the club's records or erased entirely?

**A.** Keep it. A removed member is switched off, not deleted, so past trips still show them. The club wants its trip history.

**Q20.** Which emails should members receive besides login and reminder (signup confirmed, moved from waiting to going, dropped out, waiting-position changes, trip changed, trip cancelled, removed as a member)? Should they get emails for their own actions or only for things that happen to them? Should organisers get any emails (e.g. someone dropped out)?

**A.** Anyone moved up from the waiting list to a place gets an email. That's the one that matters most. Ask me about specifics.

**Q21.** Can members see who else is going (names, phones) or only counts, with phone numbers visible to organisers only? Should a member's `GET /trips/{id}` show anything beyond counts?

**A.** A member with a place sees the others going as first name and initial, in a `going` list of `{"name": "Mary O."}`. A member without a place sees only how many are going. Phone numbers and full names are for organisers only, because phone numbers mustn't get around.

**Q22.** Should a member be told their own status and waiting-list position (e.g. 'going' or 'waiting at position 2') when they check a trip, so the screens can show it?

**A.** Yes. Give them `me` with their status (going, waiting, offered or none) and their `position` when they're waiting. They shouldn't see how long the waiting list is or who's on it; organisers see all of that.

**Q23.** Can an organiser make other members organisers (e.g. `POST /members` with `organiser: true`), change or remove organiser status later, and is there any limit on who may create organisers?

**A.** I haven't thought about that. Your call.

**Q24.** Can an organiser delete themselves or the last remaining organiser (or the one set by `ORGANISER_EMAIL`)? If `ORGANISER_EMAIL` changes between starts, should the new address become an organiser and the old one stay one?

**A.** I haven't thought about that. Your call.

**Q25.** Can organisers sign up to trips as participants and appear in the going list?

**A.** I haven't thought about that. Your call.

**Q26.** If a member who dropped out signs up again, do they go to the back of the waiting list, and should everyone behind someone who leaves the waiting list shift up a position?

**A.** Yes, they go to the back. Positions count from 1 with no gaps, so everyone behind someone who leaves moves up.

**Q27.** Should a waiting member be able to leave the waiting list with the same dropout call, with later positions shifting up and no email to them?

**A.** Yes, the same dropout call, and the people behind them move up. I haven't thought about whether they get an email; your call.

**Q28.** Should invalid input be refused with 400 (past `starts_at`, `places` less than 1 or non-integer, bad date format, missing fields, malformed JSON), including a past `starts_at` at creation or edit?

**A.** I haven't thought about that. Your call.

**Q29.** Should `places_taken` count only people going (not those waiting)?

**A.** Yes, only people going. A member with a guest counts 2 in `places_taken`.

**Q30.** Should `POST /members` with an existing email (case-insensitive) be refused with 409?

**A.** Refuse it. Every member has their own address, compared ignoring case and spaces. The status code is your call.

**Q31.** Do you need a limit on how many trips one member can be signed up for at once, or a rule against overlapping trips?

**A.** I haven't thought about that. Your call.

**Q32.** Should all data (members, trips, signups, sessions, login tokens, scheduled reminders) survive a restart, and if the server crashes midway through an action (e.g. promoting a waiter) must each state change and its email be saved so nothing is lost or sent twice?

**A.** Yes. A sign-up that was confirmed must survive the server being killed, because a lost sign-up strands someone. The details of how are up to you.

**Q33.** Should there be a limit on how often a login link can be requested for the same address?

**A.** Yes, at most 3 login links per address per hour, and requests for addresses that aren't members count too. It stops someone filling a member's inbox. The reply stays the same either way.

**Q34.** Do organisers need to list all members or see a member's trips, via an endpoint beyond the contract?

**A.** I haven't thought about that. Your call.

**Q35.** Should there be an audit log of who did what (organiser trip changes, cancellations, member deletions, promotions), and who may read it?

**A.** Yes. Anything an organiser does for someone else, or to a trip, is recorded with who and when, and organisers can read it at `GET /log`. When a member says "I never dropped out", someone has to be able to check.

**Q36.** How long should data such as past trips, old outbox emails, expired tokens and sessions be kept, and is there a privacy or retention rule (e.g. deleting phone numbers after a trip)?

**A.** I haven't thought about that. Your call.

**Q37.** Should the base login link `https://club.example/login` be configurable, and will the future front end be served from a different origin so CORS must be allowed (from which origin)?

**A.** I haven't thought about that. Your call.

**Q38.** Should the server run as a single process (enough for 200 members) or support multiple copies? How will it be run and monitored (auto-restart, logs, any status view beyond `GET /health`)?

**A.** That's up to you.

**Q39.** Do you need backups or data export, and should I document how to back up `DATA_DIR`?

**A.** Yes. An organiser can take everything out as one JSON file with `GET /export`, and a new server started with `IMPORT_FILE` loads it. The club must be able to leave. Documenting backups is your call.

**Q40.** Do you expect later additions (payments, trip details like location, member-visible attendee lists, extra email types), so the data format should stay extensible and the API be versioned?

**A.** Not those, no. What I do expect to change is how mail is sent, since we'll move to a mail service, so make that swappable with a `MAIL_SENDER` setting. Ask me about specifics.

**Q41.** In the last 24 hours before a trip, when a place frees up and everyone waiting is emailed (shown as 'offered'), how does someone accept: by calling POST /trips/{id}/signup again, or through a new endpoint? Does the offer stay open to all waiting members until one takes it, and are the others told when it is gone? If two people accept at the same moment, should the second get an error (which status) or stay waiting? Can a member who is not on the waiting list also take the free place directly? Does an offer stay open until the trip starts, or does it expire or close at some point?

**A.** They accept with `POST /trips/{id}/accept` and an empty body `{}`, and it answers 200 with `{"status": "going"}`. Everyone waiting is emailed and the offer stays open to all of them until someone takes it or the trip starts. The first to accept gets the place, and once it's taken everyone else who was offered it gets an email saying it has gone. A second person who accepts, or anyone who wasn't waiting, is told plainly that the place has gone. A repeat accept by the winner just succeeds. The status code is your call.

**Q42.** A member with a guest counts as 2 places. How is a guest added or removed at signup (for example an optional `guests` field, 0 or 1 or more?), and can the member add or remove the guest later?

**A.** One guest per trip, named, sent as `guest_name` on the sign-up. The limit is `guest_limit` in the config, 1 unless changed, because partners come along and more than that crowds members out. To add a guest later, the member sends a second `POST /trips/{id}/signup` with `guest_name`. If the trip is full it's refused with a plain message, because a guest never waits alone. I haven't thought about removing a guest later; your call.

**Q43.** If a member with a guest needs 2 places but only 1 is free, should they get one place without the guest, go on the waiting list, or be refused? And when 1 place frees up and the first waiter needs 2, should a later waiter who needs 1 be moved up instead, or should everyone wait for the 2?

**A.** I haven't thought about a pair signing up when only one place is free; your call. When one place frees and the pair is first in line, the single behind them gets it and the pair stays first. An empty seat is worse than a skipped turn.

**Q44.** Which time zone is 'club time' for the 09:00 reminder (for example Europe/London), should it follow daylight saving, and should it be a `timezone` setting in config.json?

**A.** Yes, a `timezone` setting in `DATA_DIR/config.json`, an IANA name, `Europe/London` if it's not set. It follows the clocks there, daylight saving included, because everyone's in one place and 9:00 has to mean 9:00.

**Q45.** When an organiser changes a trip's title or start time, should everyone going and waiting be emailed? Should the reminder move to the new date, and be sent again to people who already got one, or should nobody be reminded twice? Should a start time in the past be refused (400)?

**A.** I haven't thought about any of that. Your call.

**Q46.** After a trip is cancelled, should signup be refused (which status, e.g. 409), should dropout be a harmless 200, should reminders stop, and should cancelling an already cancelled trip be a harmless 200?

**A.** I haven't thought about that. Your call.

**Q47.** Besides promotion from the waiting list, login, reminder and cancellation, which other emails do members get: confirmation of their own signup, being placed on the waiting list, their own dropout, trip title/date changed, or waiting-list position changed? Should a waiting member who drops out get an email, or only the people who are moved up?

**A.** The one I care about is the email to someone moved up from the waiting list to a place. I haven't thought about the others, including whether a waiting member who drops out gets one. Your call.

**Q48.** Should organisers receive any emails, for example when a member drops out, a trip becomes full, or a trip within 24 hours still has an unfilled offered place?

**A.** Yes, for the unfilled place. If an offered place is still empty a set number of hours before the start, the trip's contacts get one email. That's `empty_place_alert_hours` in the config, 6 unless changed. I haven't thought about emails when someone drops out or a trip fills; your call.

**Q49.** What should MAIL_SENDER name when you move to a mail service: a built-in sender such as 'outbox', a Python module I write, or an external command that is given each email (for example as JSON)? Which mail service is it, and should emails still be written to DATA_DIR/outbox/ once a real sender is in use?

**A.** `MAIL_SENDER` names an importable Python module with a `send(message)` function. `message` is the same dict that would have been written to the outbox. Without it, mail goes to the outbox as now. When a real sender is in use nothing is written to the outbox. I haven't picked a mail service yet.

**Q50.** If sending an email fails (for example the mail service is down or refuses it), should the server keep retrying (for how long), retry a limited number of times, or give up and record the failure where an organiser can see it? A reminder must still go out only once.

**A.** The action itself still succeeds, because a sign-up must not be lost just because the mail service is down. The failed mail is kept, and organisers can list failures at `GET /mail/failures`. I haven't thought about retrying; your call.

**Q51.** If IMPORT_FILE is set but DATA_DIR already has data, should the server refuse to start, skip the import, or overwrite? Should the import bring over the audit log, sessions, login links and which reminders were already sent, so nobody gets a second reminder? Should GET /export include everything (members with phones, trips, signups, audit log, sent-email records) or leave out login tokens and sessions so everyone logs in again on the new server?

**A.** The export from `GET /export` has everything: members, trips, places and waiting order, including the organiser log and the failed mail. The club must be able to leave with its data whole. A server started with `IMPORT_FILE` and an empty `DATA_DIR` loads it. I haven't thought about a `DATA_DIR` that already has data, or about sessions, login links and reminder records; your call.

**Q52.** When an organiser raises `places`, removes a member from a trip, or adds or removes a member on their behalf (what call, and what is the member told?), should freed places inside the 24-hour window be offered rather than auto-assigned? If an organiser lowers `places` so the trip is over-full, should the waiting list stay untouched until `places_taken` drops below `places`?

**A.** An organiser signs someone up or drops them out with the usual sign-up or drop-out call, carrying `member_id` (and `guest_name` if wanted). The member is emailed. Raising places moves people up by the normal rules, with mail. Yes, inside the last 24 hours a freed place is offered to everyone waiting, not handed out, because someone moved up an hour before may never see it. On an over-full trip the waiting list stays as it is and nobody moves up until fewer places are taken than there are places.

**Q53.** Organiser and member management: can organisers sign up as ordinary participants, appear in the going list and see the member view (`me`)? Can an organiser make another member an organiser and later remove that status, and may an organiser delete themselves or the last organiser? Should organisers be able to list all members (GET /members) with removed members shown as removed? If a removed member is added again with the same email, are they restored with their history, refused, or treated as new?

**A.** I haven't thought about any of that. Your call.

**Q54.** Can organisers view past trips (for example via ?past=1), and may ordinary members who attended see past trips?

**A.** Past trips are left out of the list unless someone asks for them. I haven't thought about how they're asked for or who may see them; your call.

**Q55.** Configuration and limits: should the login link base URL be configurable (e.g. BASE_URL), and which front-end origin should be allowed for cross-origin requests? Are there maximums for `places` and title length, or may I choose (places 1 to 500, title up to 200 characters)? How long should personal data such as phone numbers, outbox files and old sessions be kept: indefinitely, or removed from past trips after some time?

**A.** I haven't thought about any of that. Your call.
