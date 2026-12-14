# Questions put to the client, and the client's answers

**Q1.** When a place frees up on a full trip, should the first person waiting get it automatically, or be offered it and have to confirm within a time limit (and if so, how long)?

**A.** Automatically. The first person waiting is put on the trip and emailed. It's fair and it's no work for the organiser.

**Q2.** Is there a cut-off before a trip after which members can no longer drop out themselves, and if so, how long before and what should they do instead?

**A.** No cut-off before the trip. They can drop out themselves right up to the start.

**Q3.** When do sign-ups close: at the trip's start time, or some period before it?

**A.** At the trip's start time. Nobody can sign up once it has started.

**Q4.** Should automatic moves off the waiting list stop at some point before the trip, so nobody is given a place too late to make it (and if so, how long before)?

**A.** Yes, in the last 24 hours. Then a freed place isn't handed out. Everyone waiting is emailed and the first to accept with `POST /trips/{id}/accept` gets it, because someone moved up an hour before may never see it. The 24 is `late_window_hours` in `config.json`.

**Q5.** How long before a trip should the reminder go out, and is one reminder enough?

**A.** One reminder, two days before, at 09:00 club time. Two days leaves time to fill a freed place before the last-24-hours rule starts. Those are `reminder_days` and `reminder_hour` in `config.json`.

**Q6.** Who should get the reminder: only people with a place, or also those still waiting and the trip's organiser?

**A.** Only people with a place. It tells them how to drop out.

**Q7.** If someone gets a place after the reminder time has already passed, should they get the reminder details straight away as well as the confirmation?

**A.** Yes. Send them the reminder straight away, once.

**Q8.** If an organiser reduces the number of places below the number already going, should the change be refused, should the latest sign-ups move to the front of the waiting list, or should everyone keep their place?

**A.** Everyone keeps their place. The trip is over-full and takes no more sign-ups until it drops below the new number, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q9.** Which trip changes should email the people signed up or waiting: date or time, title, number of places, or cancellation?

**A.** Cancellation, yes: everyone signed up or waiting gets an email. I haven't thought about the date, title or places changes. Your call.

**Q10.** What may an ordinary member see about who else is on a trip: nothing beyond the numbers, names only, or names and phone numbers?

**A.** Not quite any of those. A member with a place sees the others going as first name and initial, like "Mary O.", in a `going` list. Phone numbers and full names are for organisers only, and a member without a place sees only how many are going.

**Q11.** Should every organiser see and manage every trip and all phone numbers, or only the trips they lead?

**A.** Every organiser sees and manages every trip, phone numbers included. There are only six of them and they cover for each other.

**Q12.** Should organisers be able to add or remove a particular person on a trip, including squeezing someone in over the limit or ahead of the waiting list?

**A.** Yes, an organiser can sign a member up or drop them out on their behalf, with `member_id` in the body, and the member is emailed. Some members phone rather than log in. Squeezing someone in over the limit or ahead of the queue I haven't thought about. Your call.

**Q13.** When a member is removed from the club, should they be dropped from all upcoming trips (with the waiting list moving up) and logged out immediately?

**A.** Yes. They're switched off, not deleted, so they can't log in. Their places on future trips are freed and passed on as normal. Past trips still show them because the club wants its history.

**Q14.** Should organisers be told by email when someone drops out or is moved up, and if so, for every case or only close to the trip?

**A.** I haven't thought about that. Your call.

**Q15.** Are members only ever added by an organiser, so that a login request from an unknown email address is silently ignored?

**A.** Yes. Only an organiser adds members. A link request for an unknown address creates nobody and sends no mail.

**Q16.** How long should an emailed login link stay valid, given it will work only once?

**A.** It shouldn't work only once. It works for 7 days and can be used again and again. They open mail days late and click twice.

**Q17.** Once logged in, how long should a member stay logged in before needing a new link (for example 30 days)?

**A.** Ninety days, not thirty. Nothing here is worth stealing, and every new link is a chance for them to get stuck.

**Q18.** Can organisers make other members organisers or remove that role later, with the rule that there must always be at least one?

**A.** I haven't thought about that. Your call.

**Q19.** Do you need to edit a member's details (name, phone, email, organiser role) after adding them, and can members change their own?

**A.** I haven't thought about that. Your call.

**Q20.** Are there limits on how many trips a member can sign up for, such as no two on the same day or a cap on upcoming trips?

**A.** I haven't thought about that. Your call.

**Q21.** Should sign-ups for a new trip open immediately, or at a date the organiser chooses so everyone gets a fair chance?

**A.** I haven't thought about that. Your call.

**Q22.** Should all members be emailed when a new trip is posted?

**A.** I haven't thought about that. Your call.

**Q23.** Besides title, start time and places, does a trip need other details in emails and listings, such as meeting point, description, difficulty or leader's contact?

**A.** I haven't thought about that. Your call.

**Q24.** Which time zone should times in emails be shown in?

**A.** The club's own time zone, set once as `timezone` in `config.json`, for example Europe/London. Everyone is in one place, so "09:00" must mean 09:00. Write times as 24-hour HH:MM.

**Q25.** Can a member ever bring a guest or sign up someone else, such as a partner, or is it strictly one place per member sign-up?

**A.** A member can bring one named guest per trip, sent as `guest_name`. The guest takes a place, so the booking counts as two. Members can't sign up another member, though. Only an organiser can act for someone else.

**Q26.** Should a cancelled trip ever be reinstated, or is cancellation final (with a new trip created instead)?

**A.** I haven't thought about that. Your call.

**Q27.** Should the trip list show past and cancelled trips, or only upcoming ones?

**A.** Past trips are left out unless asked for, and upcoming ones are listed soonest first. Cancelled trips stay in the list marked `cancelled: true`, because a trip that vanishes makes people phone.

**Q28.** Do organisers need a record of who did what and when (sign-ups, drop-outs, removals) to settle disputes?

**A.** Yes, for anything an organiser does for someone else or to a trip: who, what and when. Organisers read it at `GET /log`. When a member says "I never dropped out", someone has to be able to check.

**Q29.** Do you need to record who actually turned up, or penalise late drop-outs and no-shows?

**A.** I haven't thought about that. Your call.

**Q30.** How long should you keep past trips and the details of members who have left, and must a removed member's name and phone be erased?

**A.** A removed member is switched off, not deleted, and past trips still show them because the club wants its history. How long to keep things and erasure I haven't thought about. Your call.

**Q31.** Should emails about non-urgent changes be held back overnight, or is it fine to send at any hour?

**A.** I haven't thought about that. Your call.

**Q32.** If the server was down when a reminder was due, should it send it late on restart as long as the trip has not started?

**A.** Yes. Each reminder goes out exactly once, restart or no restart.

**Q33.** Do you need a way to load your existing 200 members in one go, such as from a spreadsheet?

**A.** I haven't thought about that. Your call.

**Q34.** If a member with a guest signs up when only one place is free, should both wait, or should the member go and the guest wait?

**A.** Both wait. A member and their guest are one booking, and a guest never waits or goes alone.

**Q35.** If the first booking waiting is a member plus guest and only one place frees, should the next single person get it, or should it be held until two are free?

**A.** The next single person gets it, and the pair stays first in line until two places are free. An empty seat is worse than a skipped turn.

**Q36.** Can a member add a guest after signing up, or drop just the guest and keep their own place (and if adding one to a full trip, what happens)?

**A.** Yes, they can add a guest later by signing up again with `guest_name`. On a full trip that's refused with a plain message and their booking stays as it was, because a guest never waits alone. Dropping just the guest I haven't thought about. Your call.

**Q37.** In the last 24 hours, while a freed place is on offer to the waiting list, can someone who isn't on the list sign up and take it?

**A.** I haven't thought about that. Your call.

**Q38.** Should guests' names show to other members who are going, and if so in what form (for example full name, or first name and initial)?

**A.** I haven't thought about that. Your call.

**Q39.** If a trip's date or time changes after the reminder has gone out, should a new reminder be sent for the new date?

**A.** I haven't thought about that. Your call.

**Q40.** Should GET /log also record members' own sign-ups, drop-outs and accepts, so a "I never dropped out" dispute can be checked?

**A.** What I asked for is anything an organiser does for someone else or to a trip. Whether members' own actions go in too I haven't thought about. Your call.

**Q41.** Should config.json sit beside server.py or inside DATA_DIR?

**A.** Inside `DATA_DIR`, as `DATA_DIR/config.json`. The numbers will be argued about at the next committee meeting, so they stay out of the code.

**Q42.** If a removed member rejoins, should an organiser be able to switch them back on with their old history?

**A.** I haven't thought about that. Your call.
