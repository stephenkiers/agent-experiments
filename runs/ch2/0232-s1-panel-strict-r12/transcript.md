# Questions put to the client, and the client's answers

**Q1.** When a place frees up (someone drops out, or an organiser increases a trip's places), should the first person on the waiting list be promoted automatically, in order, and emailed, or should an organiser decide or confirm? Should this rule be easy to change later?

**A.** Automatically. The first person waiting gets the place and an email, because that's fair and it's no work for the organiser. The same goes when an organiser raises the places with people waiting: they move up by the normal rules, with mail. Whether the rule itself should be easy to change, I haven't thought about that. Your call.

**Q2.** If an organiser reduces a trip's places below the number already going, should the reduction be refused, should existing members keep their places (trip over-full until people drop out), or should the most recent sign-ups be moved to the waiting list (with an email)?

**A.** Nobody is removed. The trip is just over-full and takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q3.** When an organiser cancels a trip, should everyone going or waiting be emailed, should the trip stay visible in the list marked as cancelled, and should signup and dropout on it be refused (with what error)?

**A.** Everyone going or waiting gets an email, and the trip stays in the list marked cancelled, with `"cancelled": true`. A trip that vanishes makes people phone. I haven't thought about sign-ups and drop-outs on a cancelled trip. Your call, but any refusal needs a `message` a member can read as a plain sentence.

**Q4.** If an organiser changes a trip's start time (or title), should going and waiting members be emailed, and should the reminder be rescheduled to the new time (including if it was already sent)?

**A.** I haven't thought about that. Your call.

**Q5.** How long before a trip should the reminder be sent (e.g. 24 hours, 48 hours), should it go only to members who are going (not those waiting), and might you later want several reminders or per-member preferences?

**A.** One reminder, two days before, at 09:00 club time, only to people with a place, and it tells them how to drop out. Two days gives time to fill a freed place before the last 24 hours. The days and hour go in the config as `reminder_days` and `reminder_hour`. I haven't thought about per-member preferences.

**Q6.** When an organiser deletes or removes a member, should they be removed from all future trips and waiting lists (freeing places, promoting waiting members, with emails), be told by email, and have their sessions and login links ended immediately?

**A.** Switch them off, don't delete them. They can't log in any more, their places on future trips are freed and passed on by the normal rules, and past trips still show them. The club wants its history. They don't get an email about it.

**Q7.** How long should a login link stay valid and should it be single-use (e.g. 15 minutes, once)? How long should a session last (e.g. 30 days)? Might you later add other login methods (password, SSO)?

**A.** Seven days, and it works more than once. They open mail days late and click twice, and nothing here is worth stealing. Staying logged in lasts 90 days. Yes, the national association plans one login for all clubs, so make it swappable: `AUTH=header` trusts the `X-Member-Email` header and sends no links.

**Q8.** If someone who is not a member requests a login link, should the reply look identical to a known member's (always 200, no email sent) so membership isn't revealed, or should they be told they're not recognised?

**A.** The same reply either way, same status and same body. Otherwise anyone can find out who's in the club. No member is created and no mail goes out for a stranger.

**Q9.** Who can see the list of who is going and waiting: only organisers, or may ordinary members also see other attendees' names (and phone numbers or emails), or only counts?

**A.** A member with a place sees the others going as first name and initial, like `{"name": "Mary O."}` in the `going` list. A member without a place sees only how many are going. Full names and phone numbers are for organisers only, and only organisers see the waiting list. Phone numbers must not get around.

**Q10.** Can an organiser create other organisers (POST /members with organiser true) or demote them, and can an organiser delete or demote themselves or the last remaining organiser? Can organisers also sign up for trips like normal members?

**A.** I haven't thought about that. Your call.

**Q11.** Should organisers be able to sign a member up to, or remove them from, a trip on their behalf (e.g. for people who phone in), or may members act only for themselves?

**A.** Yes, organisers can sign a member up or drop them out on their behalf, and the member is emailed. Some members phone. The organiser's call carries `member_id`, and `guest_name` if wanted. A member can't do that for someone else.

**Q12.** Should signing up be refused for a trip that has already started, is in the past, or is cancelled, with a clear error? What if a start time is changed to a past time: can people still sign up or drop out, and is a reminder still sent?

**A.** Yes, nobody can sign up once a trip has started, and the refusal needs a `message` in a plain sentence. I haven't thought about cancelled trips or a start moved into the past. Your call.

**Q13.** What should signing up twice (already going or already waiting) return: an error, or the current status unchanged?

**A.** The current status, unchanged, with a 200. Same place, or same waiting position. They click twice, and an error makes them phone.

**Q14.** If a member drops out and later signs up again, should they go to the back of the waiting list (or take a free place if one is available)?

**A.** If they were waiting and drop out, then sign up again, they go to the back. If a place is free when they sign up, they just get it like anyone else.

**Q15.** Should the member's own waiting-list position and status (e.g. my_status and position) be returned on GET /trips/{id} so the screens can show it?

**A.** Yes, but call it `me`: `{"status": "going" | "waiting" | "offered" | "none"}`, with `position` when they're waiting. They don't see how long the list is or who's on it.

**Q16.** Is dropping out always allowed, including very close to the trip start or after being promoted from the waiting list, or should there be a late drop-out cutoff?

**A.** Yes, right up to the start, with no cutoff. A place freed late can still be filled.

**Q17.** Can a waiting-list member leave the waiting list using the same dropout call, and should those behind them move up (with a notification)?

**A.** Yes, same drop-out call, and the people behind just close up with no gaps. I haven't thought about emailing them about it. Your call.

**Q18.** Should signup close at some point before the trip (a deadline), or stay open until the trip starts?

**A.** It stays open until the trip starts.

**Q19.** Should GET /trips show past and cancelled trips to members (with a status field), or only upcoming ones?

**A.** Only upcoming ones, soonest first, unless past ones are asked for. A cancelled upcoming trip stays in the list marked cancelled.

**Q20.** Should duplicate member emails be rejected, and should email matching be case-insensitive?

**A.** Yes, every member has their own address, and a second member with the same one is refused. Compare them ignoring case and spaces.

**Q21.** If a trip's places are set to 0, negative or non-integer, or the title is empty, should I reject with 400? Is setting places to 0 allowed?

**A.** I haven't thought about that. Your call.

**Q22.** Should unlimited places be supported, and what happens to waiting members if a limit is later removed?

**A.** I haven't thought about that. Your call.

**Q23.** Is there any upper limit on places, or a rule such as a minimum number needed for the trip to run?

**A.** I haven't thought about that. Your call.

**Q24.** Should a member be allowed to sign up for two trips that overlap in time, or should that be blocked?

**A.** I haven't thought about that. Your call.

**Q25.** If the server is stopped and restarted (or the clock jumps past a reminder time while it was down), should it still send due reminders, and must it never send the same reminder or change email twice?

**A.** Each reminder goes exactly once, whatever the restarts or clock jumps.

**Q26.** If someone signs up very close to the trip or after the reminder time has passed, should they still get a reminder or just the confirmation email?

**A.** If someone gets a place after the reminder time has passed, they get the reminder straight away, once.

**Q27.** Can anyone self-register, or only organisers add members via POST /members?

**A.** Only organisers add members, with `POST /members`. Nobody registers themselves. The club knows its members, and open sign-up invites strangers on to trips.

**Q28.** Can members update their own name, phone number or email, or only organisers?

**A.** I haven't thought about that. Your call.

**Q29.** Is it fine to rate-limit login requests per email and per client (e.g. 5 per hour per email) to prevent email flooding and token guessing?

**A.** Three login links per email address per hour, counting addresses that aren't members too. The reply stays the same, it just sends no mail. I haven't thought about limiting per client.

**Q30.** Should reminder and change emails avoid including other members' personal details, showing only trip details and the recipient's own status?

**A.** I haven't thought about that. Your call.

**Q31.** Is it fine that login tokens are stored only hashed, sessions are random 256-bit values, and data files are readable only by the server user?

**A.** That's up to you.

**Q32.** What data should be retained: should a deleted member's emails and phone numbers be erased for good, or should past trip history be kept (anonymised or not)? Is it fine to keep all past trips forever, and what scale do you expect?

**A.** A removed member is switched off, not deleted, and past trips still show them, because the club wants its trip history. It's a club of about 200 members. I haven't thought about how long to keep old trips.

**Q33.** Do you want an audit log or history of changes (who signed up or dropped and when) for later attendance reporting, or is current state enough?

**A.** I haven't thought about that. Your call.

**Q34.** Do you want optional extra trip fields such as description, meeting point or location, cost, difficulty? Which are most likely?

**A.** I haven't thought about that. Your call.

**Q35.** Is email the only notification channel you expect, or might SMS, push or webhooks be added later (so delivery should be pluggable)?

**A.** Email's what I know about, and how it's sent must be swappable by a setting, because the club will move to a mail service later. `MAIL_SENDER` names a Python module with `send(message)`, and the default writes to the outbox. I haven't thought about SMS.

**Q36.** Do you expect other roles or member types later (e.g. trip leaders who manage only their own trips, guests, family sign-ups of more than one person)?

**A.** A member may bring one named guest per trip, sent as `guest_name`, and the guest takes a place. More than one crowds members out. I haven't thought about other roles.

**Q37.** Will storage need to move to a real database later? Is simple files behind a replaceable storage layer fine, with losing nothing across restarts as the only durability requirement?

**A.** That's up to you. What matters to me is that a sign-up that was confirmed survives the server being killed.

**Q38.** Should email wording be editable by organisers without code changes (templates in data files), or is fixed wording in code acceptable?

**A.** Editable without code. The wording for each kind of mail goes in its own file under `templates/`, because the secretary will want to reword them.

**Q39.** Should the API be versioned (e.g. a /v1 prefix) given another person is building the screens, or should I use only the plain paths in the contract?

**A.** That's up to you.

**Q40.** Should I log operational events (errors, emails written, reminders sent) to stdout or a file under DATA_DIR so volunteers can check when something goes wrong?

**A.** That's up to you.

**Q41.** What time zone is 'club time' for the 09:00 reminder (for example Europe/London, so it follows daylight saving), or should I use UTC? Should trip start times in email bodies be shown in that zone too?

**A.** Every time is in the club's own time zone. It's set once in `DATA_DIR/config.json` as `timezone`, an IANA name, with `Europe/London` if it's not set, so it follows daylight saving. Yes, trip times in emails use that zone too, written as 24-hour `HH:MM`. Everyone's in one place, so "9:00" must mean 9:00.

**Q42.** When a member signs up with a guest (guest_name), they need two places. If only one place is free, should the member get it and the guest wait separately, should both wait, or should the signup be refused with a message?

**A.** Both wait, together, as one booking. A guest never holds a place on their own or waits on their own.

**Q43.** If the first person waiting has a guest (needs two places) and only one place frees up, should I skip them in favour of the next person who needs one place, or hold the whole list until two places are free?

**A.** Skip them. The person behind who needs one place gets it, and the pair stays first in line until two places are free. An empty seat is worse than a skipped turn.

**Q44.** The `me` status includes "offered", but waiting-list promotion is automatic. Is there any case where a freed place is held for a member to accept, or should I never return "offered"?

**A.** Yes. In the last 24 hours before a trip, a freed place isn't given out automatically. Everyone waiting is emailed and the first to accept gets it, with `POST /trips/{id}/accept` and `{}`, which answers 200 `{"status": "going"}`. Someone moved up an hour before might never see the email, and the seat would go empty.

**Q45.** Can a member drop out just their guest and keep their own place, and does a normal drop-out also remove the guest?

**A.** I haven't thought about dropping just the guest. Your call. A normal drop-out does take the guest with them, because the guest leaves when the member leaves.

**Q46.** If sending an email fails (for example the swapped-in mail service is down), should the sign-up or change still go through with the email retried later, or should the whole action be refused?

**A.** The action still goes through. A sign-up mustn't be lost because the mail service is down. The failed mail is kept, and organisers can list failures at `GET /mail/failures`. I haven't thought about retrying it later. Your call.

**Q47.** When an organiser changes a trip's start time or title, should going and waiting members be emailed? My default: yes, and I reschedule the reminder to the new time (sending it only if the new reminder time has not yet passed). Is that OK?

**A.** I haven't thought about that. Your call.

**Q48.** Should people on the waiting list get an email when their position improves because someone ahead left, or only when they actually get a place?

**A.** I haven't thought about emailing them when they move up the list. Your call.

**Q49.** With AUTH=header the server trusts X-Member-Email and sends no links. Should that mode be refused unless the server is bound to 127.0.0.1 behind a trusted proxy, so anyone reaching the port can't impersonate an organiser by setting the header?

**A.** I haven't thought about that. Your call.

**Q50.** When a member is switched off, should their existing sessions stop working immediately, their unused login links be void, and a login request for their address get the same identical reply with no email? And if an organiser adds a member whose email belongs to a switched-off person, should that restore the old record and history or be refused as a duplicate?

**A.** A switched-off member can't log in any more, so whatever they had stops working. A link request for their address gets the same reply as anyone else's. I haven't thought about re-adding someone who was switched off. Your call.

**Q51.** May organisers create other organisers (POST /members with organiser true), and may an organiser demote or switch off themselves? My default: organisers can create organisers, but the last active organiser can't be demoted or switched off.

**A.** I haven't thought about that. Your call.

**Q52.** How should a guest appear in the going list that members see? For example "Tom K. (guest of Mary O.)", or the guest's name visible in full only to organisers. And what should I show for members who have only one name?

**A.** I haven't thought about how guests show up in that list. Your call. Someone with only one name is shown with that name whole.

**Q53.** Can members see or change their own details (name, phone, email), with only organisers able to edit anyone's? My default: members can't edit anything, only organisers can.

**A.** I haven't thought about that. Your call.

**Q54.** Where should settings (`reminder_days`, `reminder_hour`, the login link base URL such as https://club.example) live: a `config.json` in the repository, a file in DATA_DIR, or environment variables?

**A.** In a file in `DATA_DIR`, `DATA_DIR/config.json`, not in the code. The numbers will be argued about at the next committee meeting. I haven't thought about the login link base URL. Your call.

**Q55.** Are these security defaults acceptable? Login tokens are returned only by email, never in the POST /login/request reply. Outbox files are mode 600 and data under DATA_DIR is written atomically with restrictive permissions. No phone numbers or tokens go in logs. Members can have multiple sessions, with a POST /logout endpoint. Request bodies and fields are size-limited (e.g. 10 KB, 200 characters). Unauthenticated calls other than /health, /login/request and /login get 401, non-organisers on organiser endpoints get 403, and unseen or missing ids get 404. Emails contain only trip details and the recipient's own status.

**A.** That's up to you, as long as every refusal carries a `message` that a member could read as a plain sentence.
