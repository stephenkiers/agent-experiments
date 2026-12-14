# Questions put to the client, and the client's answers

**Q1.** When a place frees up on a full trip, should the first person on the waiting list get it automatically and be emailed, or be offered it and have to accept within a time limit (and if so, how long)? If it is automatic now, might you want confirmation later?

**A.** Automatically. The first person waiting gets the place and is emailed. It's fair and it's no work for the organiser.

**Q2.** Is there a cut-off after which members can no longer drop out (e.g. 48 hours before the trip), or any consequences for dropping out late, now or later? What should happen to someone who needs to pull out late?

**A.** I haven't thought about that. Your call.

**Q3.** Should sign-ups and automatic promotions from the waiting list stop at some point before the trip, and if so, how long before? For example, should someone still be moved in the night before, when they may not see the email in time?

**A.** Nobody can sign up once the trip has started. In the last 24 hours a freed place isn't handed out automatically. Everyone waiting is emailed and the first to accept gets it, because someone moved up an hour before may never see it and the seat goes empty. Make the hours a setting, `late_window_hours` in the config.

**Q4.** Can organisers add or remove a particular member on a trip on their behalf (e.g. someone who phones in or doesn't use email), and may they go over the place limit when doing so?

**A.** Yes, some members phone. An organiser can sign a member up or drop them out by sending their `member_id`, and the member gets an email. Going over the limit I haven't thought about. Your call.

**Q5.** When an organiser reduces the number of places below the number already going, should the latest to get a place be moved to the top of the waiting list and told, should everyone keep their place, or should the change be refused?

**A.** Everyone keeps their place. The tool doesn't throw anyone off a trip by itself. The trip is just over-full, takes no more sign-ups, and the organiser sorts it out.

**Q6.** Which events should email members (e.g. promotion from the waiting list, a changed date, time, title or number of places, cancellation, removal from the club), and should people on the waiting list be told as well as those going?

**A.** When a place frees up, the person who gets it is emailed. A cancelled trip emails everyone signed up or waiting. When an organiser signs someone up or drops them out, that member is emailed. Ask me about specifics.

**Q7.** When should the reminder go out before a trip, should there be more than one, and might this vary by trip?

**A.** One reminder, 2 days before at 09:00 club time. That gives time to fill a freed place before the last-24-hours rule starts. The days and hour go in the config as `reminder_days` and `reminder_hour`. Varying it by trip I haven't thought about. Your call.

**Q8.** Should people on the waiting list get a reminder too, or a final "you didn't get a place" email, or should reminders go only to those with a place?

**A.** Reminders go only to people with a place, and they say how to drop out. A "you didn't get a place" email I haven't thought about. Your call.

**Q9.** If someone gets a place after the reminder time has already passed, should they get a reminder or the trip details straight away?

**A.** Send them the reminder straight away, once.

**Q10.** If a trip's date or start time is moved, should everyone keep their place or be asked to confirm again? If reminders have already gone out, should people get a new one for the new time?

**A.** I haven't thought about that. Your call.

**Q11.** Who should see the names of people going on a trip: only organisers, or other members too? Or should ordinary members see only trip details, the number of places taken and their own status, with names and phone numbers kept to organisers?

**A.** Someone with a place sees the others going as first name and initial, like "Mary O.", in a `going` list. Full names and phone numbers are for organisers only. A member without a place sees only how many are going. Phone numbers must not get around.

**Q12.** Besides title, start time and number of places, what do members need to know about a trip (e.g. meeting point, description, difficulty, length, leader or cost), and which of these might only be needed later?

**A.** I haven't thought about that. Your call.

**Q13.** How will your existing 200 members get into the system: added one at a time by an organiser, or imported in bulk from a list or spreadsheet? Is there an existing system it needs to stay in step with, now or later?

**A.** Only people an organiser has added can log in or sign up, through `POST /members`. Nobody registers themselves. Bulk loading and any other system I haven't thought about. Your call.

**Q14.** Do any members share an email address (e.g. couples), and if so, should each be able to sign up separately from that one address?

**A.** No. Every member has their own address. Compare addresses ignoring case and spaces, and refuse a second member with the same address.

**Q15.** Can members bring a guest or book a place for someone else (such as a partner, child or non-member), now or later, or is it strictly one place per member?

**A.** One guest per member per trip. The guest is named with `guest_name` and takes a place, so the booking counts 2 in `places_taken`. Partners come along, but more than one crowds members out.

**Q16.** How long should an emailed login link stay valid (e.g. 15 minutes), should it work only once (bearing in mind that email scanners open links and people re-click old emails), and should a newer link cancel older ones?

**A.** Seven days, and it can be used more than once. Members open mail days late and click twice, and nothing here is worth stealing. Whether a newer link cancels older ones I haven't thought about. Your call.

**Q17.** How long should a member stay logged in before needing a new link (e.g. 30 days), and do you need a log out option, including "log out everywhere" for a lost phone?

**A.** 90 days. Log out I haven't thought about. Your call.

**Q18.** When a member is removed from the club, should they be taken off all future trips (promoting waiting people), should their logins and unused login links stop working immediately, and should they or the organisers be emailed?

**A.** They're switched off, not deleted, so they can't log in. Their places on future trips are freed and passed on to whoever is waiting by the normal rules. They get no mail.

**Q19.** When a member leaves or is removed, must their name, email and phone be erased (including from past trip records and stored emails), or can the club keep them? How long should past trips and former members' details be kept?

**A.** The club keeps them. A removed member is switched off, not deleted, and past trips still show them because the club wants its trip history. How long to keep things I haven't thought about. Your call.

**Q20.** Should organisers be emailed about anything, such as a drop-out or a promotion from the waiting list? If so, always or only close to the trip, and which organisers?

**A.** I haven't thought about that. Your call.

**Q21.** Do organisers need to view and edit the full member list (including emails and phone numbers), and can members see and correct their own name, email and phone?

**A.** I haven't thought about that. Your call.

**Q22.** Should any organiser be able to make other members organisers or remove that role, or only the first one? Should the ORGANISER_EMAIL organiser, and the last remaining organiser, be protected from removal or demotion?

**A.** I haven't thought about that. Your call.

**Q23.** Should all organisers see phone numbers and manage every trip, or might you need a trip leader role that can see and manage only their own trip?

**A.** No trip leader role. Any organiser can do anything on any trip, and each trip just has a list of `contacts` chosen from the organisers. Phone numbers are for organisers, all of them.

**Q24.** Should only people an organiser has added be able to get a login link, with unknown addresses getting the same response and no email so nobody can discover who is a member? Is a limit of about 3 login emails per address per 15 minutes acceptable?

**A.** Yes, only added members get a link, and asking gives the same reply whether or not the address is a member, so nobody can find out who's in the club. The limit is 3 per address per hour, not per 15 minutes. That stops someone filling a member's inbox.

**Q25.** Is there a limit on how many upcoming trips one member can hold places on or wait for, and should two trips on the same day or overlapping be blocked or warned about?

**A.** I haven't thought about that. Your call.

**Q26.** Should any members get priority or different sign-up rights (e.g. new members, people who missed out before, early booking for some), or might the waiting list ever be ordered by something other than who joined first?

**A.** No priority. It's first come, first served.

**Q27.** Should a trip be visible before sign-up opens at a set date and time, or is sign-up open as soon as it is created? Might you later need a closing date for sign-up, or trips lasting several days?

**A.** I haven't thought about that. Your call.

**Q28.** Which club rules (waiting list, dropping out, who may sign up) have changed before or are being debated, so they can be made easy to adjust?

**A.** The numbers will be argued about at the next committee meeting, so keep them in `DATA_DIR/config.json` and not in code. That's club name, time zone, reminder days and hour, the late window in hours and the guest limit.

**Q29.** Should members get a confirmation email for their own actions (signing up, joining the waiting list, dropping out), or only for changes made by someone else or by the system?

**A.** I haven't thought about that. Your call.

**Q30.** Do you need a record of who did what and when (sign-ups, drop-outs, promotions, member and role changes, trip edits, cancellations), for example to settle disputes? Who should be able to see it?

**A.** Yes. Anything an organiser does for someone else, or to a trip, is recorded with who and when. Organisers can read it at `GET /log`. When a member says "I never dropped out", someone has to be able to check.

**Q31.** Which time zone are members in (e.g. UK time, including summer time) for showing trip times, and could trips take place in other time zones?

**A.** Everything is in the club's own time zone, set once as `timezone` in the config, defaulting to `Europe/London`. Everyone is in one place, and "9:00" must mean 9:00.

**Q32.** Should the trip list include past and cancelled trips (marked as such) or only upcoming ones, and do members need a list of their own bookings and waiting-list positions?

**A.** Trips are listed soonest first, with past trips left out unless asked for. A cancelled trip stays in the list marked `cancelled: true`, because a trip that vanishes makes people phone. A list of a member's own bookings I haven't thought about. Your call.

**Q33.** Are organisers also able to sign up for trips as ordinary participants?

**A.** I haven't thought about that. Your call.

**Q34.** Do you need to record who actually turned up, late drop-outs or no-shows, and should that recording start now?

**A.** I haven't thought about that. Your call.

**Q35.** Do organisers need an emergency contact or any other details for each walker, besides name and phone?

**A.** I haven't thought about that. Your call.

**Q36.** Are payments or deposits for trips likely to be added in the future?

**A.** I haven't thought about that. Your call.

**Q37.** Should members get an email when a new trip is posted?

**A.** I haven't thought about that. Your call.

**Q38.** Will members ever want to choose which emails they get, or be contacted by text message or another channel?

**A.** I haven't thought about that. Your call.

**Q39.** Do you expect repeating trips or a series, such as the same walk every month?

**A.** I haven't thought about that. Your call.

**Q40.** Who will look after the service and make changes to it after it is built, and how comfortable are they with code?

**A.** I haven't thought about that. Your call.

**Q41.** In the last 24 hours, when a freed place is up for grabs, can only people on the waiting list take it, or can any member who signs up first get it, including while others are still waiting (and does this last until the trip starts)?

**A.** Only the people on the waiting list. They're all emailed and the first to accept with `POST /trips/{id}/accept` gets it. The offer stays open right up until the trip starts. If the place is still empty `empty_place_alert_hours` before the start (6 unless changed), the trip's contacts are emailed.

**Q42.** If one place frees up and the first person waiting needs two (member plus guest), should it pass to the next person who fits, be held until two are free, or be offered to the first person to come alone?

**A.** It goes to the next person who fits, so a single behind them gets it, and the pair stays first in line. An empty seat is worse than a skipped turn.

**Q43.** If a member wants to bring a guest but only one place is left, should both go on the waiting list together, or should the member take the place and the guest wait?

**A.** They wait together. A booking is the member and their guest, and a guest never holds a place on their own.

**Q44.** Can a member who is already booked or waiting add, remove or rename a guest without losing their place or position, and if they add one to a full trip, do they keep their own place while only the guest waits?

**A.** Adding a guest later is just a second sign-up with `guest_name`. If the trip is full, it's refused with a plain message and their booking stays as it was, because a guest never waits alone. Removing or renaming a guest I haven't thought about. Your call.

**Q45.** Should ordinary members see each trip's contacts, and if so just their names (like "Mary O.") or also a phone number or email so they can reach them on the day, and should that be limited to members who have a place?

**A.** I haven't thought about that. Your call.

**Q46.** A login link lasts 7 days and can be reused, but an organiser's link opens everyone's phone numbers and allows changes to trips and members. Should organisers get a stricter rule (e.g. a single-use link that expires within an hour), or the same as everyone else?

**A.** I haven't thought about that. Your call.

**Q47.** When members with a place see who else is going, how should guests appear: by name (shortened like members' names), as "+1" or "guest of John S.", or not at all?

**A.** I haven't thought about that. Your call.

**Q48.** When an organiser changes a trip's date, start time or title, should both those going and those waiting be emailed?

**A.** I haven't thought about that. Your call.

**Q49.** When a member drops out late (say in the last 24 hours), should the trip's contacts be emailed so they don't wait for someone who isn't coming?

**A.** I haven't thought about that. Your call.

**Q50.** What will actually send the emails written to `outbox/` (do you already know which service or mail account the club will use), and will it delete or mark each file once sent, or should my service clear out old ones itself?

**A.** I don't know which service yet. The club will move to one later, so make it swappable with a `MAIL_SENDER` setting that names a Python module with `send(message)`, and write to the outbox by default. Clearing out old files I haven't thought about. Your call.

**Q51.** If the server is down when a reminder or waiting-list move is due, should it catch up when it restarts (sending late reminders as long as the trip hasn't started), or skip what it missed?

**A.** Catch up. Each reminder is sent exactly once, whether the server restarts or the clock jumps past the reminder time.

**Q52.** If an organiser cancels a trip or removes a member by mistake, do you need a way to undo it (restore the trip, or switch the member back on), and what should happen to the places they held?

**A.** I haven't thought about that. Your call.

**Q53.** Where will this run, and is someone going to back up the data folder, or should the service make its own regular copies?

**A.** I haven't thought about that. Your call.

**Q54.** If something goes wrong behind the scenes (such as an email that can't be written or a damaged config file), who should find out, and how?

**A.** If an email can't be sent, the action still goes through. The failed mail is kept, and organisers can list failures at `GET /mail/failures`. If the config is broken, the server refuses to start. It prints one plain line and exits with a non-zero status, and it never quietly falls back.

**Q55.** Besides the settings you listed, is there any rule or feature the committee or members are already talking about adding or changing in the next year or so?

**A.** The national association plans one login for all clubs, so how members are identified should be swappable. Something like `AUTH=header`, which trusts an `X-Member-Email` header. The club will also move to a proper mail service at some point. Ask me about specifics.
