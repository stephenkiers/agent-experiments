# Questions put to the client, and the client's answers

**Q1.** When a place frees up (a drop-out or extra places), should the first person waiting get it automatically and be emailed, or be offered it and have to accept within a time limit? Do you expect this to change later?

**A.** Automatically. The first person waiting gets the place and is emailed, which is fair and makes no work for the organiser. Whether that changes later I haven't thought about. Your call.

**Q2.** Should sign-ups and drop-outs close at some point before a trip (and at the latest once it starts, along with edits and cancellation)? If so, how long before, could it vary by trip, what should late drop-outs do instead, and should late or repeated drop-outs have any consequence?

**A.** Sign-ups stay open until the trip starts, and nobody can sign up after that. A drop-out after the start is refused with a plain message saying the trip has started, and they still show as going. Whether it varies by trip, what late drop-outs should do, or any consequences, I haven't thought about. Your call.

**Q3.** Close to the start (say the night before), should waiting members still be moved up automatically? If not, what should happen to places that open after that point?

**A.** No. In the last 24 hours a freed place isn't handed out. Everyone waiting is emailed, and the first to accept with `POST /trips/{id}/accept` gets it. Someone moved up an hour before may never see the email, and then the seat goes empty. The 24 hours is a setting, `late_window_hours`.

**Q4.** Should ordinary members see the names of others going or waiting (never phone numbers), only the numbers, or nothing, leaving names and phone numbers to organisers?

**A.** A member who has a place sees the others going as first name and initial, like "Mary O.", in a `going` list. A member without a place sees only how many are going. Nobody but organisers sees who is waiting, and full names and phone numbers are for organisers only, because phone numbers mustn't get around.

**Q5.** Should only people an organiser has already added be able to get a login link, with the same reply for unknown addresses so nobody can find out who is a member?

**A.** Yes to both. Only people an organiser has added can log in, because open sign-up invites strangers on to trips. The reply is the same for a stranger as for a member, otherwise anyone could find out who's in the club.

**Q6.** Can any organiser manage all trips and members and see all names and phone numbers, or do trips have a particular leader or creator with their own permissions or notifications? Might you need more roles later?

**A.** Any organiser can do anything on any trip. Each trip has a list of `contacts` chosen from the organisers. It starts as the one who made it and can be changed with `PATCH /trips/{id}`, and replies to trip mail go to them. More roles later I haven't thought about.

**Q7.** Can organisers add or remove a particular member on a trip (for example someone who phones in), and may they go over the places limit when doing so?

**A.** Yes. An organiser can sign a member up or drop them out on their behalf by passing `member_id`, and the member is emailed, because some members phone. Whether they can go over the limit I haven't thought about. Your call.

**Q8.** If an organiser reduces places below the number already going, should the latest sign-ups move to the front of the waiting list, should everyone keep their place, or should the change be refused?

**A.** Everyone keeps their place. Nobody is removed. The trip is just over-full, takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q9.** Do trips need more than a title, start time and number of places, such as meeting point, description, difficulty, cost, what to bring or a return date (including multi-day trips), shown to members and included in emails?

**A.** I haven't thought about that. Your call.

**Q10.** Can members bring guests or sign up a partner or family member, now or later, or is it strictly one place per member?

**A.** A member may bring one guest per trip. The guest is named with `guest_name` and takes a place. Partners come along, but more than one guest crowds members out.

**Q11.** Do any members share an email address (couples or families), and if so how should each of them log in and sign up?

**A.** Every member has their own address. Addresses are compared ignoring case and spaces, and a second member with the same address is refused.

**Q12.** When a trip is cancelled, should both going and waiting members be emailed, should it stay in the list marked as cancelled, and can it be reinstated or would organisers create a new one?

**A.** Yes, it stays in the list marked `cancelled: true`, and everyone signed up or waiting is emailed. A trip that vanishes makes people phone. Reinstating I haven't thought about. Your call.

**Q13.** If an organiser changes a trip's date or time, should everyone going or waiting keep their place, be emailed and get a new reminder?

**A.** I haven't thought about that. Your call.

**Q14.** Which trip changes should email people (date or time, title, places, cancellation), and should waiting members be told as well as those going?

**A.** A cancellation emails everyone, both those going and those waiting. For other changes I haven't thought about it. Your call.

**Q15.** How long before a trip should the reminder go out, is one reminder enough, and might this differ between trips?

**A.** One reminder, two days before at 09:00 club time. Two days gives time to fill a freed place before the 24-hour rule starts. The days and hour are settings, `reminder_days` and `reminder_hour`. Whether it should differ between trips I haven't thought about.

**Q16.** Should the reminder go only to people with a place, or should waiting members also get a reminder or a final 'you didn't get a place' email?

**A.** Only to people with a place, and it says how to drop out. A final "you didn't get a place" email I haven't thought about.

**Q17.** If a reminder is missed (someone gets a place after it was sent, or the server was down when it was due), should it be sent straight away if the trip hasn't started, or skipped?

**A.** If someone gets a place after the reminder time has passed, they get the reminder at once, one time. If the server was down or restarts, each reminder still goes out exactly once.

**Q18.** Should members get a confirmation email for their own actions (signing up, joining the waiting list, dropping out), or only for changes caused by others? Should they be told when their waiting-list position changes?

**A.** I haven't thought about that. Your call.

**Q19.** Should organisers be emailed when someone drops out or a waiting member moves up, and if so, only close to the trip, and which organisers?

**A.** I haven't thought about that. Your call.

**Q20.** Should members be able to see in the trip list whether they are going or waiting on each trip, including their waiting-list position?

**A.** Yes. A member reading a trip sees their own state under `me`: going, waiting with their own `position`, offered, or none. They aren't shown how long the waiting list is or who is on it.

**Q21.** When a member is removed from the club, should they be logged out, have unused login links cancelled, be taken off upcoming trips (moving waiting people up) and be emailed about it?

**A.** They're switched off, not deleted, so they can't log in. Their places on future trips are freed and passed on to those waiting by the normal rules. They get no email about it.

**Q22.** When a member is removed, should their name, email and phone be erased or kept in past trip records, and if kept, for how long?

**A.** Kept. Past trips still show them, because the club wants its trip history. How long to keep it I haven't thought about.

**Q23.** Can any organiser make members organisers or remove that role (including from the first one set by ORGANISER_EMAIL), as long as at least one organiser always remains?

**A.** I haven't thought about that. Your call.

**Q24.** When organisers go on a trip, do they sign up like any member and count towards the places, or does a leader go in addition to the limit?

**A.** I haven't thought about that. Your call.

**Q25.** How long should an emailed login link stay valid, and should it work only once (bearing in mind some email scanners open links first)? We suggest 30 minutes and single use.

**A.** Seven days, and it can be used more than once. Members open mail days late and click twice, and nothing here is worth stealing.

**Q26.** How long should a member stay logged in before needing a new link (for example 30 days or longer)?

**A.** 90 days.

**Q27.** How will the roughly 200 existing members get into the system: added one at a time by organisers, or by a bulk import of an existing list?

**A.** Only organisers add members, with `POST /members`. Nobody registers themselves. A bulk import I haven't thought about.

**Q28.** Can members view or correct their own name, email and phone, or do organisers make all edits?

**A.** I haven't thought about that. Your call.

**Q29.** Do you need to record other member or sign-up information, now or later, such as emergency contact, medical notes or car sharing?

**A.** I haven't thought about that. Your call.

**Q30.** Should sign-ups open as soon as a trip is created, or after a draft stage or at a set time so everyone gets a fair chance, and should members be emailed about new trips?

**A.** I haven't thought about that. Your call.

**Q31.** Should there be any fairness or priority rules, such as a limit on upcoming trips per member, no overlapping trips, or priority for new members, leaders or those who missed out?

**A.** First come, first served. Beyond that I haven't thought about it. Your call.

**Q32.** Should past and cancelled trips still be listed (and to whom), and do you need history or reports, such as who attended, failed to turn up or dropped out late?

**A.** Past trips are left out of the list unless asked for, with the soonest trip first. Cancelled trips stay listed, marked cancelled. History and reports I haven't thought about.

**Q33.** Should times be shown in UK local time, or which time zone is the club in?

**A.** Everything is in the club's own time zone, set once in `config.json` as `timezone`, and it's `Europe/London` if not set. Everyone is in one place, so "9:00" must mean 9:00.

**Q34.** Which club rules or email wording do you expect to change over time, who would change them and how often, and should organisers be able to do it without a developer?

**A.** The numbers live in `DATA_DIR/config.json`, not in code, because they'll be argued about at the next committee meeting. The wording of every email is in its own file under `templates/`, so the secretary can reword it without touching code. Ask me about specifics.

**Q35.** Do you expect to charge for trips or take deposits in the future?

**A.** I haven't thought about that. Your call.

**Q36.** Is it acceptable to limit login emails to a few per address per hour, so nobody can flood a member's inbox?

**A.** Yes, at most three login links per address per hour. It stops someone filling a member's inbox.

**Q37.** Do you need a record of who changed what (such as which organiser cancelled a trip or removed a member), visible to organisers?

**A.** Yes. Anything an organiser does for someone else, or to a trip, is recorded with who and when, and organisers can read it at `GET /log`. When a member says "I never dropped out", someone has to be able to check.

**Q38.** Might you want other ways of reaching people later, such as text messages or WhatsApp, or letting members choose which messages they receive?

**A.** I haven't thought about that. Your call.

**Q39.** Might this service later be shared with other clubs, or split into groups or sections with their own trips and organisers?

**A.** I haven't thought about that. Your call.

**Q40.** If a waiting pair (member and guest) is first in line and only one place frees up, should we hold it for them until there are two, give it to the next person waiting who fits, or offer it to the member alone?

**A.** Give it to the next person waiting who needs only one place. The pair stays first in line and moves up when two places are free. An empty seat is worse than a skipped turn.

**Q41.** If a member wants to bring a guest but only one place is left, should the member take it and the guest wait, should both wait together, or should the sign-up be refused so they can choose?

**A.** I haven't thought about that. Your call.

**Q42.** In the last 24 hours, while people are still waiting, can a member who isn't on the waiting list sign up and take a freed place, or is it held for those waiting until the trip starts?

**A.** I haven't thought about that. Your call.

**Q43.** Can a member who has already signed up add, remove or rename their guest later without losing their own place, and if the trip is full when they add one, should the guest join the waiting list?

**A.** Adding a guest later is a second `POST /trips/{id}/signup` with `guest_name`. If the trip is full it's refused with a plain message and their booking stays as it was, because a guest never waits alone. Removing or renaming a guest I haven't thought about. Your call.

**Q44.** Should members with a place see other people's guests in the `going` list, and if so by name (first name and initial, like "Mary O."), just as "guest of Mary O.", or not at all (organisers only)?

**A.** I haven't thought about that. Your call.

**Q45.** When you start using this, will there be trips already part-booked elsewhere that need entering with their going and waiting lists in order, without members being emailed about it?

**A.** I haven't thought about that. Your call.

**Q46.** Who will run the server and look after its data day to day, and if the disk failed, how much could you afford to lose (for example, is a nightly copy of the data folder that they set up themselves enough)?

**A.** I haven't thought about that. Your call.

**Q47.** Should the log also record members' own sign-ups, drop-outs, accepts and automatic moves off the waiting list, so that "I never dropped out" can be checked even when no organiser was involved?

**A.** I haven't thought about that. Your call.

**Q48.** Trip mail replies go to the contacts, which shows members those organisers' personal email addresses. Is that acceptable to them, or should replies go to a shared club address?

**A.** Replies go to the trip's contacts, listed in `reply_to`, and only fall back to the club contact when no contacts are left. Members reply to emails, and a person has to get them.

**Q49.** Besides the late window and the reminder timing, which fixed rules might the committee want to change without a developer, such as one guest per member, how long logins last, or closing sign-ups when the trip starts?

**A.** The club's values live in `DATA_DIR/config.json`, not in code. That includes the guest limit as `guest_limit`, along with the club name, time zone and `club_contact`. They'll be argued about at the next committee meeting. Ask me about specifics.

**Q50.** If a member loses a phone or has a login email forwarded or read by someone else, do you want a way to end their logins and unused links without removing them from the club (for instance, a log-out for themselves and a button for organisers)?

**A.** I haven't thought about that. Your call.

**Q51.** If someone who was removed rejoins, or was removed by mistake, should an organiser be able to switch their old record back on (their freed trip places would not be restored automatically)?

**A.** I haven't thought about that. Your call.

**Q52.** If a member or former member asks for their personal details to be erased, should an organiser be able to anonymise them, leaving an unnamed entry in the trip history and log?

**A.** I haven't thought about that. Your call.

**Q53.** Thinking about the next committee meeting and next season, which rules or features do you already expect someone to want changed or added?

**A.** The numbers will be argued about at the next committee meeting, so they're in `config.json`. The club will move to a mail service later, so how mail is sent has to be swappable with `MAIL_SENDER`. The national association plans one login for all clubs, so how a member is identified has to be swappable too, with `AUTH=header`. Ask me about specifics.
