# Questions put to the client, and the client's answers

**Q1.** What goes wrong today with how you run sign-ups, and what would make you say after a few months that this service has fixed it?

**A.** Today it's a reply-all email thread and one organiser's spreadsheet, so seats go empty and people aren't sure if they're going. I'd call it fixed when no place on a full trip goes empty and nobody turns up thinking they were going when they weren't.

**Q2.** When a place frees up on a full trip, should the first person waiting get it automatically and be emailed, or be offered it and have to confirm (and if so, how long do they have)?

**A.** Automatically. The first person waiting gets the place and is emailed. It's fair and it's no work for the organiser.

**Q3.** Is there a cut-off before a trip (for example the night before) after which members can't sign up or drop out, or the waiting list stops moving people up? If so, what should someone who can't make it do then, and do sign-ups only open from a set date?

**A.** Nobody can sign up once the trip has started. In the last 24 hours a freed place isn't handed out automatically: everyone waiting is emailed and the first to accept gets it, with `POST /trips/{id}/accept`, and the hours are the `late_window_hours` setting. Someone who can't make it just drops out as usual. I haven't thought about sign-ups opening from a set date. Your call.

**Q4.** If an organiser reduces the places below the number already going, should the change be refused, the latest sign-ups moved to the front of the waiting list, or the trip left over-full? And when places are added, should waiting people move up automatically in order?

**A.** Leave it over-full. Nobody is removed, it takes no more sign-ups, and the organiser sorts it out, because the tool doesn't throw anyone off a trip by itself. When places are added, the people waiting move up by the normal rules and get an email.

**Q5.** Do organisers need to sign a member up or remove them from a trip on their behalf, for example when someone phones in?

**A.** Yes. Some members phone. An organiser can sign them up or drop them out by putting `member_id` in the body, and the member gets an email.

**Q6.** Is the limit and waiting-list order always strict, or may organisers move someone up or add them beyond the limit? Does someone who drops out and signs up again go to the back of the queue?

**A.** I haven't thought about organisers moving someone up or going over the limit. Your call. Someone who drops out of the waiting list and signs up again goes to the back.

**Q7.** Do any members share an email address (such as couples), have no email, or struggle so much with computers that someone else would need to act for them? How should each be logged in and told apart?

**A.** Every member has their own address, so a second member with the same address is refused, and addresses are compared ignoring case and spaces. Members who struggle can phone, and an organiser acts for them. I haven't thought about members with no email at all. Your call.

**Q8.** Can only people an organiser has added use the service, or should newcomers or guests be able to join or come on a trip?

**A.** Only people an organiser has added. Nobody registers themselves, because open sign-up invites strangers on to trips. A member can bring one named guest per trip in `guest_name`, and the guest takes a place.

**Q9.** Should ordinary members see who else is going or waiting (names, for instance), or only the trip details, the number of places taken and their own status?

**A.** A member who has a place sees the others going as first name and initial, as a `going` list like `{"name": "Mary O."}`. A member without a place sees only how many are going. Phone numbers and full names are for organisers only, so they don't get around.

**Q10.** Should every organiser see members' phone numbers for every trip, including past and cancelled ones, or only for upcoming trips or trips they run?

**A.** Phone numbers are for organisers only. I haven't thought about limiting them to upcoming trips or to trips they run. Your call.

**Q11.** Can any organiser manage any trip, or does each trip have one responsible leader? Do organisers and leaders sign up like other members, and does the leader take up a place?

**A.** Any organiser can do anything on any trip. Each trip has `contacts`, a list of organisers that starts as the one who made it and is changed with `PATCH /trips/{id}`, and replies go to all of them. I haven't thought about whether organisers sign up or take a place. Your call.

**Q12.** Should every organiser be able to add and remove any member and give or take away organiser rights, or only the first organiser?

**A.** I haven't thought about that. Your call.

**Q13.** When a member is removed (left or banned), should they be logged out at once, dropped from upcoming trips with waiting people moved up, and emailed about it?

**A.** They're switched off, not deleted, so they can't log in. Their places on future trips are freed and passed on to people waiting, and past trips still show them. They aren't emailed.

**Q14.** How long should before a trip should the reminder go out, should it be the same for every trip, and should people on the waiting list get it or a 'you didn't get a place' message?

**A.** One reminder, 2 days before at 09:00 club time, the same for every trip and set by `reminder_days` and `reminder_hour`. It goes only to people with a place and says how to drop out. I haven't thought about a 'you didn't get a place' message. Your call.

**Q15.** Which changes to a trip (date or time, title, number of places) should email people, should those waiting be told too, and do people keep their places if the date changes?

**A.** I haven't thought about that. Your call.

**Q16.** When a trip is cancelled, should both those going and those waiting be emailed, can the organiser include a reason, and is cancellation final or can it be undone if made by mistake?

**A.** Yes, everyone going or waiting is emailed, and the trip stays in the list with `cancelled: true`, because a trip that vanishes makes people phone. I haven't thought about a reason or about undoing it. Your call.

**Q17.** If someone gets a place after the reminder time has passed, or a trip is moved after reminders have gone out, should a reminder be sent straight away or afresh?

**A.** If someone gets a place after the reminder time, send them the reminder at once, one time. I haven't thought about a trip being moved after reminders went out. Your call.

**Q18.** Should organisers be emailed about anything, such as a dropout, a trip filling up or someone moving up from the waiting list, particularly close to the date?

**A.** I haven't thought about that. Your call.

**Q19.** Should members get a confirmation email for their own actions (signing up, joining the waiting list, dropping out), or only for changes they didn't make themselves?

**A.** When an organiser signs them up or drops them out, they're emailed. I haven't thought about confirmations for their own actions. Your call.

**Q20.** How long should an emailed login link stay valid, and should it work only once? My proposal is 15 minutes and single use, with a new request cancelling the old link, though some members may click late or on another device.

**A.** Seven days, and it can be used more than once. They open mail days late and click twice, and nothing here is worth stealing.

**Q21.** How long should a member stay logged in before needing a new link (for example 30 days), and should they be able to log out, including from all devices if a phone is lost?

**A.** Ninety days. I haven't thought about logging out. Your call.

**Q22.** Do you have a list of the roughly 200 existing members to import, or will organisers add them one at a time?

**A.** I haven't thought about that. Your call.

**Q23.** Should members be able to update their own name, phone number or email, or should only organisers change members' details and organiser status?

**A.** I haven't thought about that. Your call.

**Q24.** Should the service protect against removing or demoting the last (or original) organiser, including organisers removing themselves? My default is to refuse to remove the last one.

**A.** I haven't thought about that. Your call.

**Q25.** Is there any limit on how many trips a member can book or wait for, or any rule about overlapping trips, paid-up subscription or experience level?

**A.** I haven't thought about that. Your call.

**Q26.** Do trips involve fees, deposits or refunds that the service needs to track, now or soon, or that affect who holds a place?

**A.** I haven't thought about that. Your call.

**Q27.** What must members know beyond title, date and places (meeting point, distance, difficulty, what to bring), and should it appear in emails?

**A.** I haven't thought about that. Your call.

**Q28.** Do organisers need anything else about people on a trip, such as an emergency contact or medical notes?

**A.** I haven't thought about that. Your call.

**Q29.** Should late dropouts or no-shows be recorded or have any consequence for the member?

**A.** I haven't thought about that. Your call.

**Q30.** Should members be able to see their own status and waiting-list position on each trip at any time?

**A.** Yes. A member reading a trip sees their own state in `me`: going, waiting with their `position`, offered, or none. They aren't shown how long the waiting list is or who's on it.

**Q31.** Once a trip has started, should sign-ups, dropouts and organiser edits be blocked? Should the trip list show only upcoming trips, or past and cancelled ones too?

**A.** Nobody can sign up once it's started. Dropping out after the start is refused with a plain message, and they still show as going. I haven't thought about organiser edits. Your call. The list shows upcoming trips soonest first and leaves past ones out unless asked, and cancelled trips stay in it marked cancelled.

**Q32.** How long should personal data, past trip attendance and sent emails be kept? Should a removed member's details and history be erased or retained (still showing their name), and can they rejoin with the same email?

**A.** A removed member is switched off, not deleted, and past trips still show them, because the club wants its trip history. I haven't thought about how long to keep things or about rejoining. Your call.

**Q33.** If someone enters an email that isn't a member's, I plan to send nothing and reply exactly as for a member, so outsiders can't discover who belongs. Is that acceptable?

**A.** Yes. Same reply either way, otherwise anyone can find out who's in the club.

**Q34.** What limit should there be on login emails to one address, so nobody can flood a member's inbox (for example 5 per hour)?

**A.** Three per address per hour, counting addresses that aren't members too. After that no mail goes, but the reply looks the same.

**Q35.** Do you need a record of who did what and when (members, trips, sign-ups and dropouts) to settle disputes or investigate misuse?

**A.** Yes, for things an organiser does for someone else or to a trip, with who and when. When a member says 'I never dropped out', someone has to be able to check. Organisers read it at `GET /log`.

**Q36.** Do organisers need to record who actually turned up, or is knowing who had a place enough?

**A.** I haven't thought about that. Your call.

**Q37.** If the service is down when a reminder is due, should it send it on restart as long as the trip hasn't started, or skip it?

**A.** Each reminder is sent exactly once, restart or not. So send it on restart if it hasn't gone.

**Q38.** If the service crashes while sending, which is worse: a member occasionally getting an email twice, or occasionally missing one?

**A.** I haven't thought about that. Your call.

**Q39.** Which time zone should trip times be shown in, on screen and in emails?

**A.** The club's own time zone, set once in `timezone` in the config, both on screen and in mail. Everyone's in one place, so 9:00 must mean 9:00.

**Q40.** What does the club call things: is it a 'trip', 'walk' or 'outing', and do you say 'sign up', 'book', 'drop out', 'waiting list' and 'organiser'?

**A.** Trip, sign up, drop out, waiting list and organiser. That's how we talk.

**Q41.** If a member with a guest needs two places and only one is free (at sign-up, or when one frees up for them on the waiting list), should the two wait together, can the member go while the guest waits, or is it refused? While they wait together, may the next person who needs just one place take it (with the pair keeping their spot), or is it held?

**A.** They wait together as one booking, because a guest never waits alone. If one place frees up and someone behind them needs just one, that person gets it and the pair stays first in line. An empty seat is worse than a skipped turn.

**Q42.** In the last 24 hours, while people are waiting and a freed place is on offer but not yet accepted, can a member who isn't on the waiting list sign up and take it, or is it held for those waiting until the trip starts? Does the offer also stay open to people who join the list after it went out, so they can accept straight away?

**A.** In the last 24 hours the freed place goes to whoever on the waiting list accepts first, with `POST /trips/{id}/accept`. I haven't thought about someone who isn't waiting signing up into it, or about people who join the list after the offer went out. Your call.

**Q43.** Can a member add, remove or rename their guest after signing up (for example, when only the guest can't come) without losing their own place or queue position? Does a newly added guest need a free place or join the queue, and if the member drops out, does the guest always drop out too?

**A.** Adding a guest later is a second `POST /trips/{id}/signup` with `guest_name`. If the trip is full, it's refused with a plain message and their booking stays as it was, because a guest never waits alone. If the member drops out, the guest goes too, since a guest never holds a place on their own. I haven't thought about removing or renaming a guest. Your call.

**Q44.** If a waiting member who was offered a late place phones instead of using the email, should an organiser be able to accept it for them? And when an organiser signs up any other member, do they take the freed place ahead of the queue?

**A.** I haven't thought about an organiser accepting an offer for someone who phones, or about whether an organiser's sign-up jumps the queue. Your call.

**Q45.** What will actually send the files in `DATA_DIR/outbox/`, and does it delete or move them afterwards, or retry ones that fail?

**A.** How mail is sent is swapped by a setting, `MAIL_SENDER`, which names a Python module with `send(message)`. The default just writes to the outbox, because the club will move to a mail service later. I haven't thought about what picks up the outbox files or what happens to them afterwards. Your call.

**Q46.** Emails about accepting a place or dropping out need somewhere to send people: will the screens have a web address for each trip that we can link to, and what is it?

**A.** I haven't thought about that. Your call.

**Q47.** What is the club's time zone, and where should the settings (`timezone`, `late_window_hours`, `reminder_days`, `reminder_hour`) live: a file or environment variables, with no screen for changing them? Does the other developer or your host expect a particular format, file name or location, or is that our choice?

**A.** They live in `DATA_DIR/config.json`, not in code, and are read at start. Every key is optional, and `timezone` is an IANA name that defaults to `Europe/London`. The numbers will be argued about at the next committee meeting, so they have to be easy to change.

**Q48.** Is there a date or first trip you need this running for, and if time is short, which of guests, late-window offers and the organiser log could follow in a second release?

**A.** I haven't thought about that. Your call.

**Q49.** Who should see a guest's name: organisers only, or also other members going (all of them or only those with a place), shown as first name and initial or just as "guest of Mary O."? And whom should an organiser contact about the guest?

**A.** Organisers see the guest's name, as `guest_name` on the entry in their `going` and `waiting` lists. I haven't thought about other members seeing it or about whom to contact for the guest. Your call.

**Q50.** Is it OK for members to see the names and email addresses (and phone numbers?) of a trip's contacts, on the trip and in its emails? Should emails set those addresses as reply-to, or just list them in the text?

**A.** Set them as reply-to. Each mail file carries `reply_to` with the trip's contacts' addresses, because members reply to emails and a person has to get it. Phone numbers stay with organisers only. I haven't thought about showing contacts' names or addresses on the trip itself. Your call.

**Q51.** Organiser logins can see everyone's phone numbers and change anything: should their links and sessions be stricter than members' (say a one-use link lasting an hour) or the same 7 days and 90 days? And should an organiser be able to cancel all of a member's links and sessions at once (lost phone, forwarded email, hacked mailbox) without removing them from the club?

**A.** I haven't thought about that. Your call.

**Q52.** Who will look after the running server, and who besides organisers will be able to read its files or outgoing mail, which contain working login links and members' details? If data is ever restored from a backup, is it acceptable for some emails, such as reminders, to be sent again?

**A.** I haven't thought about that. Your call.

**Q53.** If an upcoming trip's only contact is switched off or stops being an organiser, who should become the contact? And if the first organiser (`ORGANISER_EMAIL`) has been switched off or demoted, should a restart restore their organiser access as a way back in, or leave them as they are?

**A.** If no contact is left, replies go to the club contact in the config, `club_contact`. I haven't thought about restoring the first organiser's access on restart. Your call.

**Q54.** After a trip has started, may an organiser still correct who is shown as going, for example to remove someone who phoned to cancel but was never taken off?

**A.** I haven't thought about organiser edits after the start. Your call.

**Q55.** Has any member reason not to be shown to others on a trip, so that they should be able to hide their name from the going list while organisers still see it?

**A.** I haven't thought about that. Your call.
