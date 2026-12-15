# Questions put to the client, and the client's answers

**Q1.** When a place frees up on a full trip, should the first person waiting be given it automatically and emailed, or be offered it and have to accept within a time limit?

**A.** Given automatically, and they're emailed. It's fair and it's no work for the organiser.

**Q2.** Is there a point before a trip after which members can no longer drop out themselves (if so, how long before), and what should happen when someone drops out very late?

**A.** I haven't thought about a cut-off. Your call. If someone drops out in the last 24 hours, the place isn't handed out automatically: everyone waiting is emailed and the first to accept gets it, with `POST /trips/{id}/accept`.

**Q3.** Should sign-ups and waiting-list joins close at some point before a trip or stay open until it starts, and might some trips later need their own opening, closing or drop-out rules?

**A.** They stay open until the trip starts, and nobody can sign up once it has started. Trips having their own rules is something I haven't thought about. Your call.

**Q4.** Should automatic moves off the waiting list stop at some point before a trip, so nobody is given a place too late to use it? If so, how long before, and what happens to a place freed after that?

**A.** Yes, in the last 24 hours. A place freed then isn't given to anyone automatically. Everyone waiting is emailed and the first to accept gets it. Someone moved up an hour before may never see it, and the seat goes empty. The hours are `late_window_hours` in the config.

**Q5.** Can anyone sign themselves up to the club, or should a login link only be sent to email addresses an organiser has already added (with the same reply either way, so outsiders can't tell who is a member)?

**A.** Nobody registers themselves. Only people an organiser has added with `POST /members` can log in, because the club knows its members. And yes, the reply to a link request is the same whether or not the address is a member's, otherwise anyone can find out who's in the club.

**Q6.** Can organisers add or remove a particular member on a trip on their behalf, for example when someone phones to drop out or can't use the site?

**A.** Yes. Some members phone, so an organiser can sign them up or drop them out by putting `member_id` in the body, and the member is emailed.

**Q7.** If an organiser reduces places below the number already going, should the last to sign up be moved to the front of the waiting list, should everyone keep their place, or should the change be refused?

**A.** Everyone keeps their place. The trip is over-full and takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q8.** How long before a trip should the reminder go out, might you want more than one (say a week and a day before), and might the timing differ between trips or change over time?

**A.** One reminder, two days before, at 09:00 club time. Two days leaves time to fill a freed place before the last 24 hours. They're club settings in the config, `reminder_days` and `reminder_hour`, so the committee can change them. I haven't thought about different timings for different trips.

**Q9.** Should people on the waiting list get a reminder, or a note that they didn't get a place, or should reminders go only to those going?

**A.** Only those going get the reminder, and it says how to drop out.

**Q10.** If someone signs up or is moved off the waiting list after the reminder time has passed, should they get a reminder straight away or none at all?

**A.** Straight away, once.

**Q11.** When an organiser changes a trip, which changes (date or time, title, number of places) should email people, should those waiting be told too, and should a reminder be sent again for a new time?

**A.** I haven't thought about that. Your call.

**Q12.** When a trip is cancelled, should both those going and those waiting be emailed, should the organiser be able to give a reason, and is cancelling permanent?

**A.** Yes, everyone going or waiting is emailed. The trip stays in the list marked cancelled, with `cancelled: true`, because a trip that vanishes makes people phone. I haven't thought about giving a reason or undoing a cancellation. Your call.

**Q13.** Should members get a confirmation email for their own actions (signing up, joining the waiting list, dropping out), or only when something changes that they didn't do themselves?

**A.** I haven't thought about that. Your call.

**Q14.** Should organisers be emailed about anything, such as a late drop-out or a trip filling up, and if so, which organisers?

**A.** I haven't thought about that. Your call.

**Q15.** Should ordinary members see who else is going or waiting on a trip (names only, or phone numbers too), or only the counts and their own status, including their place in the queue?

**A.** A member who has a place sees the others going as first name and initial, like "Mary O." A member without a place sees only how many are going. Phone numbers are for organisers only. Each member sees their own state in `me`, with their own position if they're waiting, but not how long the waiting list is or who's on it.

**Q16.** Which members' contact details (phone, email, emergency contact) should be visible on a trip list, and to whom: all organisers for every trip, or only particular people such as the trip leader?

**A.** Phone numbers and full names are for organisers, and any organiser can see them on any trip. Members never see phone numbers, because they mustn't get around.

**Q17.** Can any organiser manage any trip, or do you need other roles, such as a named trip leader who manages only their own trips?

**A.** Any organiser can do anything on any trip. Each trip has a list of `contacts` chosen from the organisers, and replies to its mail go to them.

**Q18.** Do organisers go on trips and sign up like other members, taking up one of the places?

**A.** I haven't thought about that. Your call.

**Q19.** Can members bring guests or book more than one place (for a partner, say), now or later, or is it strictly one place per member?

**A.** One guest per trip, named, and the guest takes a place. Partners come along, but more than one crowds members out. The sign-up carries `guest_name`, and the limit is `guest_limit` in the config.

**Q20.** Do any members share an email address (couples or families, say), and if so, should each person still have a separate account and be able to choose who they are when logging in?

**A.** Every member has their own address. A second member with the same address is refused, and addresses are compared ignoring case and spaces.

**Q21.** When a member is removed from the club, should they be logged out at once, have unused login links cancelled, be taken off all upcoming trips and waiting lists (moving others up), and be told by email?

**A.** They're switched off, so they can't log in. Their places on future trips are freed and passed on to people waiting by the normal rules. They aren't sent any mail.

**Q22.** When a member leaves or is removed, should their name, phone, email and past trip records be erased, or kept for club records (and if kept, for how long)?

**A.** Kept. They're switched off, not deleted, and past trips still show them, because the club wants its trip history. I haven't thought about how long. Your call.

**Q23.** Which trip details beyond title and start time do members need, such as meeting point, description, difficulty, distance, cost or what to bring?

**A.** I haven't thought about that. Your call.

**Q24.** Do you expect to charge for trips or take deposits at some point?

**A.** I haven't thought about that. Your call.

**Q25.** Might trips run over several days or repeat regularly, such as a weekly walk?

**A.** I haven't thought about that. Your call.

**Q26.** Are there, or might there be, priority rules for places (such as favouring newer members or people who missed out last time), or should someone who drops out and rejoins simply go to the back of the queue?

**A.** No priority rules. It's first come, first served. Someone who drops out and rejoins goes to the back.

**Q27.** Is there any limit on how many upcoming trips one member can hold places or waiting spots on, and should overlapping trips be blocked or warned about?

**A.** I haven't thought about that. Your call.

**Q28.** Can any organiser promote or demote other organisers, including the first one, or should only the first organiser control this, or can roles stay fixed once set?

**A.** I haven't thought about that. Your call.

**Q29.** Should members be able to view, correct or delete their own name, phone and email, or should changes go through an organiser (changing a login email effectively hands over the account)?

**A.** I haven't thought about that. Your call.

**Q30.** Do you have a list of the existing 200 members that needs importing in one go, or will organisers add them one by one?

**A.** I haven't thought about that. Your call.

**Q31.** Should new members get a welcome email when they are added?

**A.** I haven't thought about that. Your call.

**Q32.** How long should an emailed login link stay valid, and should it work only once (some people click twice, and some mail scanners open links first)? Is once-only and 15 minutes acceptable?

**A.** No, 15 minutes and once-only won't do. A link works for 7 days and can be used more than once. Members open mail days late and click twice, and nothing here is worth stealing.

**Q33.** How long should a member stay logged in before needing a new link (should organisers have a shorter period), and do they need to be able to log out, including from all devices if a phone is lost?

**A.** 90 days. I haven't thought about a shorter time for organisers or about logging out. Your call.

**Q34.** Are any members under 18, or do you hold or expect to record anything sensitive, such as medical notes or emergency contacts, that needs tighter access?

**A.** I haven't thought about that. Your call.

**Q35.** Do you need a history of who signed up, dropped out, was moved up, removed a member or changed a trip, and when, for example to settle disputes?

**A.** Yes. Anything an organiser does for someone else, or to a trip, is recorded with who and when, and organisers can read it at `GET /log`. When a member says "I never dropped out", someone has to be able to check.

**Q36.** What time zone should dates and times be shown in (for example UK time with summer time), and could trips take place in other time zones?

**A.** The club's own time zone, set once as `timezone` in the config, `Europe/London` unless changed. Everyone is in one place, so "9:00" must mean 9:00.

**Q37.** Should past and cancelled trips still appear to members in the trip list, and should old trips and attendee lists be deleted after some period?

**A.** Past trips are left out unless asked for. Cancelled trips stay in the list, marked cancelled. I haven't thought about deleting old trips. Your call.

**Q38.** Should login-link requests be limited (say a few per address per hour) to stop someone being flooded with emails, and would a member ever need more?

**A.** Yes, at most 3 per address per hour, to stop someone filling a member's inbox. A member shouldn't need more.

**Q39.** Who will look after the server if something goes wrong, and do you need automatic backups?

**A.** I haven't thought about that. Your call.

**Q40.** If the server was down when a reminder was due, should it be sent late on restart, as long as the trip hasn't started?

**A.** Yes. Each reminder goes out exactly once, even if the server restarts around the reminder time.

**Q41.** If the next party waiting is a member plus guest but only one place comes free, should we pass them over for the next person who fits (they keep their spot in the queue), hold the place until two are free, or give the member the place without the guest?

**A.** Pass them over for the next person who fits, and the pair keeps its spot at the front. An empty seat is worse than a skipped turn.

**Q42.** If a member signing up with a guest finds only one place free, should both wait, should the member go and the guest wait, or should the member choose?

**A.** They both wait, and they move up together when two places are free. A guest never holds a place or waits on their own.

**Q43.** Can an organiser put a member (or their guest) straight onto a full trip, over the limit or ahead of the waiting list (for example to fill a late place after phoning round), or must organisers follow the same rules as members?

**A.** I haven't thought about that. Your call.

**Q44.** When a place is free but people are still waiting (for example in the last 24 hours, before anyone accepts), can a member who isn't on the list sign up and take it, or is it reserved for those waiting?

**A.** I haven't thought about that. Your call.

**Q45.** Can a member add, change or remove their guest after signing up without losing their own place or spot in the queue, and if they add one when the trip is full, how should the guest queue?

**A.** Adding a guest is a second `POST /trips/{id}/signup` with `guest_name`. If the trip is full it's refused with a plain message and their booking stays as it was, because a guest never waits on their own. I haven't thought about changing or removing a guest. Your call.

**Q46.** When a member with a place looks at who else is going, should they see guests too, and if so how (first name and initial like members, just "+1 guest", or not at all, leaving guest names to organisers)?

**A.** I haven't thought about that. Your call.

**Q47.** If someone who was removed or switched off rejoins (or was removed by mistake), should an organiser be able to restore their old account and history, and should any places they lost stay lost?

**A.** I haven't thought about that. Your call.

**Q48.** After a trip has started, should organisers still be able to correct who's recorded as going, for example to remove a no-show or add someone who just turned up?

**A.** I haven't thought about that. Your call.

**Q49.** Should members see each trip's contacts (name, and email or phone) on the trip or in its emails, so they know whom to reach if they're stuck or running late?

**A.** Replies to a trip's mail go to its `contacts`, so a member who hits reply reaches a person. I haven't thought about showing them on the trip itself. Your call.

**Q50.** Is there anything the committee already expects to change or add in the next year or so (payments, visitors, different kinds of membership, trip leaders, anything else)?

**A.** The national association plans one login for all clubs, so how a member is identified has to be swappable by a setting: `AUTH=header` trusts the `X-Member-Email` header and sends no links. Ask me about specifics.

**Q51.** Might some members need to be told things by text message or another route besides email in future?

**A.** I haven't thought about that. Your call.

**Q52.** When the separate mail sender picks up files from the outbox, may it delete or move them, so the service must never rely on those files to know what has already been sent?

**A.** That's up to you. What I do care about is that how mail is sent can be swapped by the `MAIL_SENDER` setting, a Python module with `send(message)`, with the outbox as the default.

**Q53.** Who will actually edit the config settings (late window, reminder days and hour, guest limit), and is it fine for them to edit a file and restart the server for a change to take effect?

**A.** They live in `DATA_DIR/config.json` and are read at start, so editing the file and restarting is fine. The numbers will be argued about at the next committee meeting. I haven't thought about who will do the editing. Your call.

**Q54.** Will the committee want to change the wording of the emails themselves, without asking a developer?

**A.** Yes. The secretary will want to reword them, so each kind of mail has its own text file in a `templates/` folder next to `server.py`, and it can be changed without touching the code.
