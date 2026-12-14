# Questions put to the client, and the client's answers

**Q1.** When a place frees up on a full trip (someone drops out or places are increased), should the first person waiting be given it automatically and emailed, or offered it and asked to confirm within a time limit (and if so, how long)?

**A.** Given automatically to the first person waiting, and they're emailed. That's fair and it's no work for the organiser. The same goes when an organiser adds places.

**Q2.** Is there a cut-off for signing up or dropping out (the start time, some hours before, or when an organiser closes it), and what should a member who wants to drop out after it be told to do?

**A.** The cut-off is the start time. After that a drop-out is refused with a plain message saying the trip has started, and they still show as going.

**Q3.** Should automatic promotion from the waiting list still happen very close to a trip, such as the night before, or should it stop at a cut-off so organisers handle it themselves?

**A.** It stops. In the last 24 hours (`late_window_hours` in the config) everyone waiting is emailed and the first to accept gets it, with `POST /trips/{id}/accept`. Someone moved up an hour before may never see the email, and then the seat goes empty.

**Q4.** If an organiser reduces the places below the number already going, should the change be refused, should the latest sign-ups move to the top of the waiting list (and be told), or should the trip stay over-full?

**A.** The trip stays over-full and nobody is removed. It takes no more sign-ups into places, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q5.** Can organisers add or remove a particular member on a trip on their behalf (for example someone who phones in), and may they exceed the place limit when doing so?

**A.** Yes, an organiser can sign a member up or drop them out, passing `member_id`, and the member is emailed. Some members phone. As for going over the limit, I haven't thought about that. Your call.

**Q6.** Can members bring guests or sign up someone else, such as a partner or child, or is it strictly one place per member for themselves?

**A.** One named guest per trip, and the guest takes a place. Put it in the sign-up as `guest_name`. Partners come along, but more than one guest crowds members out.

**Q7.** Do any members share an email address (couples or families, say), and if so how should each log in and sign up separately?

**A.** Every member has their own address. A second member with the same address is refused, and addresses are compared ignoring case and spaces.

**Q8.** Does any trip involve a payment or deposit that affects whether a place is confirmed or whether someone may drop out?

**A.** No. Money and reservations are the trip organiser's business, not the tool's.

**Q9.** Should anything stop or warn a member signing up, such as unpaid subscriptions, a limit on trips per person, or two trips that clash in time?

**A.** I haven't thought about that. Your call.

**Q10.** What do members need to know about a trip besides title, start time and places (meeting point, description, difficulty, distance, cost, what to bring), and should it be in the reminder?

**A.** I haven't thought about that. Your call.

**Q11.** Which changes to a trip (date or time, title, places, cancellation) should email people, and should those on the waiting list get them as well as those going?

**A.** A cancellation emails everyone signed up or waiting, and the trip stays in the list marked `cancelled: true`. A trip that vanishes makes people phone. I haven't thought about the other changes. Ask me about specifics.

**Q12.** How long before a trip should the reminder be sent, is one reminder enough, and should the timing be the same for every trip?

**A.** One reminder, 2 days before at 09:00 club time, and it says how to drop out. That's the same for every trip, set in the config as `reminder_days` and `reminder_hour`. Two days leaves time to fill a freed place before the 24-hour rule starts.

**Q13.** If someone gets a place after the reminder has already gone out (late sign-up or promotion), should they be sent a reminder straight away?

**A.** Yes, send it to them straight away, once.

**Q14.** If a trip's date or start time is changed after reminders have gone out, should a new reminder be sent for the new time?

**A.** I haven't thought about that. Your call.

**Q15.** Should people on the waiting list get a reminder or any other message at reminder time, or only those with a place?

**A.** Only people with a place get the reminder.

**Q16.** Should members get a confirmation email for their own actions (signing up, joining the waiting list, dropping out), or only for changes caused by someone else?

**A.** I haven't thought about that. Your call.

**Q17.** Should organisers be emailed about anything (a drop-out, a promotion, a trip filling up), and if so every time or only close to the trip, and all organisers or just the trip's creator?

**A.** I haven't thought about that. Your call.

**Q18.** Can organisers sign up for trips and take a place like any other member, including when they are leading?

**A.** I haven't thought about that. Your call.

**Q19.** Should ordinary members see who else is going (names only, say) or just the numbers, and should they see their own status and waiting position, perhaps in a 'my trips' view?

**A.** A member with a place sees the others going as first name and initial, like "Mary O.". A member without a place only sees how many are going, because phone numbers mustn't get around. Each member sees their own status, and their position if they're waiting, under `me` on the trip. I haven't thought about a 'my trips' view. Your call.

**Q20.** Should someone who drops out and signs up again while the trip is full go to the back of the waiting list?

**A.** Yes, they go to the back.

**Q21.** When a member is removed from the club, should they be dropped from upcoming trips (promoting those waiting), logged out at once, and should they or the organisers be emailed?

**A.** They're switched off, so they can't log in, and their places on future trips are freed and passed on to those waiting. The removed member gets no email. Whether organisers get one, I haven't thought about. Your call.

**Q22.** Should removed members' names and past trip records be kept (for insurance or disputes), or should their personal details be erased?

**A.** Kept. They're switched off, not deleted, and past trips still show them, because the club wants its trip history.

**Q23.** How long should an emailed login link stay valid, and should it work only once, given that some mail scanners open links automatically and people often click old emails?

**A.** Seven days, and it can be used more than once. Members open mail days late and click twice, and nothing here is worth stealing.

**Q24.** How long should a member stay logged in before needing a new link, and do they need a way to log out?

**A.** 90 days. As for a log-out, I haven't thought about that. Your call.

**Q25.** If someone who isn't a member asks for a login link, is it right to reply as for a member but send nothing, so outsiders can't discover who belongs?

**A.** Yes. The same reply either way, otherwise anyone can find out who's in the club.

**Q26.** Who may change a member's details (name, email, phone) or grant and remove organiser rights, or is removing and re-adding them good enough?

**A.** I haven't thought about that. Your call.

**Q27.** Can every organiser do everything, and should it be impossible to remove or demote yourself or the last remaining organiser, including the first one set up?

**A.** Yes, any organiser can do anything on any trip. As for protecting yourself or the last organiser, I haven't thought about that. Your call.

**Q28.** How will your existing 200 or so members get into the system: added one by one, or imported in bulk from a spreadsheet?

**A.** I haven't thought about that. Your call.

**Q29.** Should the trip list show past and cancelled trips as well as upcoming ones, and if so should they be hidden by default or marked with a status?

**A.** Past trips are left out unless asked for, and the list is soonest first. A cancelled trip stays in the list marked `cancelled: true`, because a trip that vanishes makes people phone.

**Q30.** What time zone is the club in, so that emails show local dates and times?

**A.** One zone for the whole club, set once as `timezone` in `config.json`, and `Europe/London` if it isn't set. Everyone's in one place, so "9:00" must mean 9:00.

**Q31.** Are phone numbers visible only to organisers, and do organisers need anything more on the member list, such as email addresses or emergency contacts?

**A.** Yes, phone numbers and full names are for organisers only. As for anything more on the member list, I haven't thought about that. Your call.

**Q32.** Does sign-up open as soon as a trip is created, or do trips need a draft stage or a sign-up opening date to make it fair?

**A.** I haven't thought about that. Your call.

**Q33.** Should members be emailed about newly created trips, or will they just check the list?

**A.** I haven't thought about that. Your call.

**Q34.** Is a cancelled trip final, or can a cancellation made by mistake be undone?

**A.** I haven't thought about that. Your call.

**Q35.** Do you need a record of who did what and when (sign-ups, drop-outs, organiser changes) to settle disputes?

**A.** Yes. Anything an organiser does for someone else, or to a trip, is recorded with who and when, and organisers can read it at `GET /log`. When a member says "I never dropped out", someone has to be able to check.

**Q36.** Once a trip has started, should organisers still be able to edit or cancel it, or is it frozen?

**A.** I haven't thought about that. Your call.

**Q37.** If a removed member is added again with the same email, should they be treated as brand new or get their old history back?

**A.** I haven't thought about that. Your call.

**Q38.** Is a phone number required for every member, and should its format be checked?

**A.** I haven't thought about that. Your call.

**Q39.** Should organisers be prevented from creating a trip in the past or moving one to a past time?

**A.** I haven't thought about that. Your call.

**Q40.** Can a trip have zero places, or must it have at least one?

**A.** I haven't thought about that. Your call.

**Q41.** When a member with a guest needs two places but only one is free (at sign-up, when first on the waiting list, or during the last 24 hours), should they both wait for two places, or may the member take the one place without the guest (leaving the guest out or waiting)? If they both wait, should the next single person get the place, or should it be held for them?

**A.** They wait together for two places. The single person behind them gets the one free place, and the pair stays first in line, because an empty seat is worse than a skipped turn.

**Q42.** In the last 24 hours, if a place is free (or on offer to the waiting list) and nobody has accepted it yet, can someone who isn't on the waiting list take it by signing up, or should they join the list, with the place kept for those already waiting until the trip starts?

**A.** I haven't thought about that. Your call.

**Q43.** Can a member add, change (rename) or remove their guest after signing up without dropping out and losing their own place or their position on the waiting list?

**A.** I haven't thought about that. Your call.

**Q44.** When a trip's date or start time changes, should everyone going and waiting be emailed the old and new times?

**A.** I haven't thought about that. Your call.

**Q45.** If an organiser moves a trip into or out of the last 24 hours, should the waiting-list rule simply follow the new start time, with anyone waiting offered or given free places accordingly?

**A.** I haven't thought about that. Your call.

**Q46.** To settle "I never dropped out" disputes, should the log (`GET /log`) record members' own sign-ups, drop-outs and accepted offers, and automatic promotions, as well as what organisers do?

**A.** What I've decided is that anything an organiser does for someone else, or to a trip, goes in `GET /log` with who and when. As for members' own actions and automatic moves, I haven't thought about that. Your call.

**Q47.** Should other members with a place see guests' names in the list of who's going (shortened the same way, like "Mary O."), or not see guests at all?

**A.** I haven't thought about that. Your call.

**Q48.** If the server is switched off when a reminder is due, should it send the missed reminder when it restarts, provided the trip hasn't started yet?

**A.** Yes. Each reminder goes out exactly once, whether the server restarts or the clock jumps past the reminder time.

**Q49.** If someone is stuck (for example, they can't make it after the trip has started), whom should emails and refusal messages tell them to contact: a club address, the organiser who created the trip, or nobody in particular?

**A.** The trip's contacts. Those are the organisers listed on the trip, and replies go to all of them through `reply_to`. If none are left, replies go to the `club_contact` address in the config. A person must get it.

**Q50.** Should a change to only a trip's title or number of places email anyone who isn't moved off the waiting list by the change?

**A.** I haven't thought about that. Your call.

**Q51.** What computer will this run on (operating system and Python version), given that older Pythons and Windows may lack the standard time-zone data needed for `Europe/London`?

**A.** That's up to you.

**Q52.** Where should `config.json` live (next to `server.py` or inside `DATA_DIR`), and is it fine to read it only at startup?

**A.** Inside `DATA_DIR`, as `DATA_DIR/config.json`, and reading it at start is fine. The numbers will be argued about at committee, so they belong there and not in the code.

**Q53.** Is whoever builds the screens expecting any particular shape for error replies or `GET /log` entries, or may I choose a simple consistent one?

**A.** Every refusal body has a `message` in a full plain sentence a member could read, because the screens will show it as it is. `GET /log` returns `{"log": [...]}`, and each entry has `at`, `by`, `action`, `member` and `trip_id`, with `by` and `member` as email addresses.
