# Questions put to the client, and the client's answers

**Q1.** When a place frees up on a full trip, should the first person waiting get it automatically (and be emailed), or be offered it and have to accept within a time limit (if so, how long)? Has there been any debate in the club about this?

**A.** Automatically. The first person waiting gets the place and is emailed. It's fair, and it's no work for the organiser.

**Q2.** Is there a cut-off before a trip after which members can no longer drop out themselves? If so, when is it, and what should happen if they need to pull out after it?

**A.** I haven't thought about that. Your call.

**Q3.** Should automatic moves from the waiting list stop at some point before the trip (say the evening or 24 hours before), so nobody gets a place too late to use it? What happens to a freed place then?

**A.** Yes. In the last 24 hours a freed place isn't handed out automatically. Everyone waiting is emailed, and the first to accept with `POST /trips/{id}/accept` gets it. Someone moved up an hour before might never see the email, and then the seat goes empty.

**Q4.** Can members sign up or join the waiting list right up to the start time, or does sign-up close earlier? Once a trip has started, should sign-ups, drop-outs and organiser edits all be refused?

**A.** Sign-up stays open right up to the start, and nobody can sign up once the trip has started. Dropping out after the start is refused too, with a plain message saying the trip has started, and they still show as going. I haven't thought about organiser edits after the start. Your call.

**Q5.** Is it strictly one place per member, or might a member sign up someone else, such as a guest, partner or child, so that one booking takes more than one place?

**A.** A member can bring one named guest per trip, and the guest takes a place, so call the field `guest_name`. Partners come along, but more than one guest would crowd members out.

**Q6.** Do any members share an email address, such as couples or a parent and child? If so, does each need to sign up separately, bearing in mind that whoever reads that inbox can act as either?

**A.** Every member has their own address. A second member with the same address is refused, and addresses are compared ignoring case and spaces.

**Q7.** Do organisers need to add or remove a particular person on a trip themselves (for example someone who phones in or doesn't turn up), including going over the limit?

**A.** Yes. An organiser can sign a member up or drop them out on their behalf, with `member_id` in the body, and the member is emailed, because some members phone. I haven't thought about going over the limit. Your call.

**Q8.** If an organiser reduces the number of places below the number already going, should the latest sign-ups move to the front of the waiting list and be told, should everyone keep their place, or should the change be refused?

**A.** Everyone keeps their place. Nobody is removed. The trip is over-full, takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q9.** Can any organiser view, edit and cancel any trip, or only the trips they created or are leading?

**A.** Any organiser can do anything on any trip.

**Q10.** Are there likely to be roles beyond member and organiser, such as a walk leader who manages only their own trip?

**A.** I haven't thought about that. Your call.

**Q11.** Do trips need more than a title, start time and number of places, such as a meeting point, description, difficulty or cost, in listings and emails?

**A.** I haven't thought about that. Your call.

**Q12.** Are any trips paid for or need deposits, now or within the next year or two, so that dropping out or being moved up has money consequences the service needs to track?

**A.** I haven't thought about that. Your call.

**Q13.** What should an ordinary member see about who else is going or waiting: only the counts and their own status, names, or names and phone numbers?

**A.** A member who has a place sees the others going as first name and initial, like `{"name": "Mary O."}` in the `going` list. A member without a place sees only how many are going. Phone numbers and full names are for organisers only, because the committee doesn't want phone numbers getting around.

**Q14.** Do all organisers need to see phone numbers for every trip, or only the leader(s) of a particular trip?

**A.** Organisers see them, all of them, not just the trip's leader. Any organiser can do anything on any trip.

**Q15.** Which changes to a trip should email people (date or time, title, number of places, cancellation, anything else), and should waiting-list members hear about them as well as those going?

**A.** A cancellation emails everyone signed up or waiting. A trip that just vanishes makes people phone. Ask me about specifics.

**Q16.** Should members get a confirmation email for their own actions (signing up, joining the waiting list, dropping out), or only for things that happen without them doing anything?

**A.** I haven't thought about that. Your call.

**Q17.** When a trip is cancelled, who is emailed? Should members still see cancelled and past trips in the list, and can a cancelled trip ever be reinstated?

**A.** Everyone signed up or waiting is emailed, and the cancelled trip stays in the list marked `cancelled: true`. Past trips are left out of the list unless asked for. I haven't thought about reinstating. Your call.

**Q18.** How long before a trip should the reminder go out (for example 24 or 48 hours), and do you expect organisers to want to change that for the whole club or per trip?

**A.** Two days before, at 09:00 club time. That gives time to fill a freed place before the last-24-hours rule starts. It's a club-wide setting, `reminder_days` and `reminder_hour` in `config.json`, because the committee will argue about the numbers. I haven't thought about per-trip timing. Your call.

**Q19.** Should people on the waiting list get a reminder or a 'you didn't get a place' email before the trip, or only those with a place?

**A.** Only people with a place get the reminder. People on the waiting list get nothing.

**Q20.** If a reminder is missed, because someone got a place after it was sent or the service was down when it fell due, should it be sent late (as long as the trip hasn't started) or skipped?

**A.** Send it late. Someone who gets a place after the reminder time is sent it at once, one time. If the server was down or restarted, each reminder still goes out exactly once.

**Q21.** If a trip's date moves after reminders have gone out, should people get a fresh reminder for the new date as well as the change notice?

**A.** I haven't thought about that. Your call.

**Q22.** Should organisers be emailed when something happens on a trip, such as a late drop-out? If so, which events, and should it go to all organisers or just the trip's creator or leader?

**A.** I haven't thought about that. Your call.

**Q23.** When an organiser removes a member, should they be logged out at once, dropped from all upcoming trips and waiting lists (with others moving up), and emailed about it?

**A.** They're switched off, not deleted, so they can't log in. Their places on future trips are freed and passed on to the people waiting, and past trips still show them. The removed member gets no email.

**Q24.** How will your existing 200 members get into the system: added one by one by organisers, bulk imported from an existing list, or self-registered?

**A.** Organisers add them, with `POST /members`. Nobody registers themselves, because open sign-up invites strangers on to trips.

**Q25.** Who can give or remove organiser rights (any organiser, or only the first one set up), may anyone remove that first one, and should removing or demoting the last organiser be impossible?

**A.** I haven't thought about that. Your call.

**Q26.** How long should an emailed login link stay valid (some people open email hours later), and should it work only once or more than once, for double clicks or email scanners? A suggested default is 15 minutes, single use.

**A.** Seven days, and it works more than once. Members open email days late and click twice, and nothing here is worth stealing.

**Q27.** How long should someone stay logged in before needing a new link (for example 30 or 90 days), and should there be a logout?

**A.** Ninety days. I haven't thought about a logout. Your call.

**Q28.** Should login requests be protected against misuse: the same reply for non-members (sending nothing) so membership can't be discovered, and a limit per address (say 5 an hour) so nobody can flood an inbox?

**A.** Yes to both. Members and strangers get exactly the same reply, so nobody can find out who's in the club. The limit is 3 links per address per hour, counting requests for non-members too.

**Q29.** Is there any limit on how many trips or waiting lists a member can be on, or on overlapping or same-day trips, to stop anyone hogging places?

**A.** I haven't thought about that. Your call.

**Q30.** Is there any priority for places (committee, new members, people who missed out last time), now or being talked about?

**A.** No priority. It's first come, first served, plain for everyone to see.

**Q31.** Has anyone abused sign-ups before, by repeatedly dropping out and rejoining, dropping out late or not turning up, such that you want it restricted?

**A.** I haven't thought about restricting it. Your call.

**Q32.** When someone leaves or is removed, should their name, email, phone and trip history be kept or erased? Should past trip records in general be deleted or anonymised after some period, and if so how long?

**A.** Kept. A removed member is switched off, not deleted, and past trips still show them, because the club wants its trip history. I haven't thought about erasing old records after a period. Your call.

**Q33.** Do you need a history of who signed up, dropped out, attended or made changes, and when, for disputes, no-shows, misused accounts or annual reports?

**A.** Yes, for things an organiser does for someone else or to a trip. Record who did it and when, and let organisers read it at `GET /log`. When a member says "I never dropped out", someone has to be able to check.

**Q34.** Should emails show UK local time, or is the club in another time zone?

**A.** UK time. Every time is in the club's own zone, set once as `timezone` in the config, `Europe/London` by default. 9:00 must mean 9:00.

**Q35.** Should emails about a trip name only the recipient and the trip, never other members or their contact details?

**A.** I haven't thought about that. Your call.

**Q36.** Can members correct their own name or phone number, or will organisers do that for them?

**A.** I haven't thought about that. Your call.

**Q37.** Is anyone besides members and organisers meant to see any of this, such as a committee secretary, insurer or walk leader without an account?

**A.** I haven't thought about that. Your call.

**Q38.** Is there only one kind of trip with one sign-up rule, or might some trips later need different rules, such as their own reminder timing, sign-up deadline or drop-out cut-off?

**A.** The club's values live in `DATA_DIR/config.json` and apply to the whole club, because the numbers will be argued about at the next committee meeting. I haven't thought about different rules per trip. Your call.

**Q39.** Is there other information about members you expect to hold later, such as emergency contacts or medical notes?

**A.** I haven't thought about that. Your call.

**Q40.** Do you expect to want text messages or another way of notifying people later, and will members want to choose which emails they receive?

**A.** I haven't thought about that. Your call.

**Q41.** If a member wants to bring a guest and only one place is left, or is first in the queue with a guest when a single place frees up, what should happen: both wait (with the next person who fits going ahead), the place is held until a second one frees up, the member takes it without the guest, or the booking is refused until they choose?

**A.** They wait as a pair, and if one place frees while they're first in line, the next person who needs only one place gets it and the pair stays first. An empty seat is worse than a skipped turn.

**Q42.** In the last 24 hours, when a place frees up and people are waiting but nobody has accepted it yet, is it held for the waiting list until the trip starts, or can any member who isn't waiting sign up and take it?

**A.** The offer stays open to the people waiting until the trip starts. If the place is still empty a set number of hours before the start, the organisers are emailed. Call that setting `empty_place_alert_hours`, 6 unless changed.

**Q43.** Can someone who is already going or waiting add, rename or remove their guest without dropping out, and if adding a guest on a full trip, what happens to the member's own place?

**A.** Adding a guest later is a second `POST /trips/{id}/signup` with `guest_name`. If the trip is full it's refused with a plain message and their own booking stays as it was, because a guest never waits alone. I haven't thought about renaming or removing a guest. Your call.

**Q44.** When a trip's date or start time changes, should everyone going and waiting be emailed the old and new times and keep their places, and is it right that a change of title or number of places alone sends nothing?

**A.** I haven't thought about that. Your call.

**Q45.** When an organiser adds places to a full trip, should waiting people move up exactly as they would after a drop-out, including the accept-it-first rule in the last 24 hours?

**A.** Yes. They move up by the normal rules and get an email, the same as after a drop-out.

**Q46.** Besides reminder timing, which rules do you expect the committee to argue about or change in the next year (for example the 24-hour accept window, one guest per member and what might replace it, or the login limit), so I know which to put in `config.json`?

**A.** The late window and the guest limit, as `late_window_hours` and `guest_limit` in `config.json`, alongside the reminder days and hour, the club name and the time zone. The numbers will be argued about at the next committee meeting. The login limit isn't one of them.

**Q47.** Should members' own sign-ups and drop-outs be recorded in `GET /log` as well as organisers' actions, with who did it and when, so it can settle "I never dropped out"?

**A.** I haven't thought about logging members' own actions. Your call.

**Q48.** Can a switched-off member be switched back on (by any organiser), including when they rejoin under the same email address or were removed by mistake, and if so do their old record, history and lost places come back?

**A.** I haven't thought about that. Your call.

**Q49.** Who may change a member's login email address (an organiser, the member, or nobody), for example to fix a typo that stops links and reminders arriving, given that whoever controls the address controls the account, and who would notice such a typo?

**A.** I haven't thought about that. Your call.

**Q50.** Who should see a guest's name: organisers only, or also members with a place (as first name and initial), or should those members see just a "+1" or nothing, bearing in mind that guests haven't agreed to be listed?

**A.** I haven't thought about that. Your call.

**Q51.** Organiser logins expose every member's phone number, so are you content for their emailed links to work repeatedly for seven days like everyone else's, or should they be shorter-lived or single-use?

**A.** Same as everyone: seven days, and the link works more than once. Members open email days late and click twice.

**Q52.** If a member asks for their personal details to be erased, rather than just being switched off, must an organiser be able to do that while keeping the trip history anonymised?

**A.** I haven't thought about that. Your call.

**Q53.** If a member is stuck (no login email, or needs to pull out after a trip has started), whom should the emails and error messages tell them to contact?

**A.** Replies to trip emails go to the trip's contacts, the organisers in its `contacts` list, and to the `club_contact` address in the config if none are left. I haven't thought about what error messages should say about who to contact. Your call.

**Q54.** Is anyone backing up the data, and if we restore yesterday's copy, would you rather risk some emails going out twice or some not going at all?

**A.** I haven't thought about that. Your call.

**Q55.** When an organiser adds a member, should that person get a welcome email telling them they're in and how to log in?

**A.** I haven't thought about that. Your call.
