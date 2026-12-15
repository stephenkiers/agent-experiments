# Questions put to the client, and the client's answers

**Q1.** When a place becomes available, should the first person waiting get it automatically, or must they accept an offer?

**A.** Automatically. The first person waiting gets it and is emailed, which is fair and is no work for the organiser.

**Q2.** Should waiting members receive places strictly in signup order, or are there exceptions?

**A.** First come, first served. That's fair, and a member can see where they stand. Ask me about specifics.

**Q3.** Should login be limited to members added by an organiser, or can a new person join by requesting a login link (and if not, should requests from unknown email addresses be refused or quietly send no email)?

**A.** Only people an organiser has added can log in. Nobody registers themselves, because the club knows its members. For an unknown address, give exactly the same reply as for a member and quietly send nothing, so nobody can find out who's in the club. Adding people is `POST /members`, organisers only.

**Q4.** What should happen if an organiser reduces a trip’s capacity below the number of people already confirmed?

**A.** Nobody is removed. The trip is over-full and takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q5.** How close to a trip’s start can members sign up?

**A.** Right up to the start time. Once the trip has started, nobody can sign up.

**Q6.** How close to a trip’s start can members drop out?

**A.** Up to the start. After the trip has started it's too late. They get a plain message saying the trip has started, and they still show as going. Money and reservations are the organiser's business, not the tool's.

**Q7.** When should automatic waiting-list promotions stop?

**A.** In the last 24 hours before the trip. Then a freed place isn't handed out automatically. Everyone waiting is emailed and the first to accept gets it, because someone moved up an hour before may never see it. The hours are `late_window_hours` in `config.json`, and accepting is `POST /trips/{id}/accept`.

**Q8.** If people must accept an offered place, how long should they have before it passes to the next person?

**A.** It doesn't pass from person to person. In the last 24 hours everyone waiting is offered the place at once, and the first to accept gets it.

**Q9.** Should increasing a trip’s capacity immediately give the new places to people on its waiting list?

**A.** Yes. They move up by the normal rules, and each is emailed.

**Q10.** What should happen to confirmed bookings and waiting-list entries when a trip is cancelled?

**A.** The trip stays in the list marked cancelled, with `cancelled: true`, so it doesn't just vanish and make people phone. Beyond that I haven't thought about what happens to the bookings underneath. Your call.

**Q11.** When a trip is cancelled, should everyone going and waiting be notified?

**A.** Yes. Everyone signed up or waiting gets an email.

**Q12.** Which changes should trigger an email to an affected member?

**A.** Anyone who gets a place off the waiting list is emailed, so nobody misses it. Ask me about specifics.

**Q13.** How long before a trip should its reminder email be sent?

**A.** Two days before, at 09:00 club time. That leaves time to fill a freed place before the 24-hour rule starts. Both numbers live in `config.json` as `reminder_days` and `reminder_hour`.

**Q14.** Should reminders go only to people with confirmed places, or also to those waiting?

**A.** Only people with a place. It also tells them how to drop out.

**Q15.** What should happen to a member’s existing bookings and waiting-list entries when an organiser deletes them?

**A.** Don't delete them, switch them off. Their places on future trips are freed and passed on as usual, and past trips still show them. The club wants its history.

**Q16.** Should deleting a member immediately invalidate their login links and active sessions?

**A.** Yes. A removed member can't log in any more.

**Q17.** If someone drops out and later rejoins a full trip, should they go to the back of its waiting list?

**A.** Yes, they go to the back.

**Q18.** If someone signs up again while already going or waiting, should their existing booking and waiting-list position remain unchanged?

**A.** Yes. It just succeeds with a 200 and the same state as before, the same place or the same position. They click twice, and an error makes them phone.

**Q19.** Should someone who gains a place after the reminder time receive a reminder immediately?

**A.** Yes, straight away, and only once.

**Q20.** If a trip is rescheduled after its reminder has been sent, should another reminder be sent for the new time?

**A.** I haven't thought about that. Your call.

**Q21.** May organisers sign up for trips themselves using the same rules as other members?

**A.** I haven't thought about that. Your call.

**Q22.** May organisers create other organisers through the member-creation endpoint?

**A.** I haven't thought about that. Your call.

**Q23.** Should deleting the club’s last organiser be allowed?

**A.** I haven't thought about that. Your call.

**Q24.** Should organisers receive emails about signups, dropouts or waiting-list changes?

**A.** I haven't thought about that. Your call.

**Q25.** How long should an emailed login link remain valid?

**A.** Seven days. Members open their email days late.

**Q26.** Should a login link work only once?

**A.** No, it can be used more than once. They click twice, and nothing here is worth stealing.

**Q27.** How long should a logged-in session remain valid?

**A.** 90 days.

**Q28.** Should requesting a new login link invalidate earlier unused links?

**A.** I haven't thought about that. Your call.

**Q29.** If a deleted member is added again with the same email address, should their previous membership and bookings be restored?

**A.** I haven't thought about that. Your call.

**Q30.** Should cancelled trips remain visible to members?

**A.** Yes. It stays in the list marked cancelled, with `cancelled: true`. A trip that vanishes makes people phone.

**Q31.** Should members still be allowed to drop out after a trip has been cancelled?

**A.** I haven't thought about that. Your call.

**Q32.** After a server outage, should overdue reminders still be sent if the trip has not yet started?

**A.** Yes. Each reminder goes out exactly once, restart or not.

**Q33.** Should past trips remain visible to members?

**A.** They're left out of the list unless someone asks for them. Trips are shown soonest first.

**Q34.** May the same member stay logged in on multiple devices?

**A.** I haven't thought about that. Your call.

**Q35.** During the last 24 hours, if a place is free but existing waiters have been offered it, should a new signup get it immediately, or must they join the waiting list and compete to accept it?

**A.** I haven't thought about that. Your call.

**Q36.** If someone joins the waiting list while a late-window offer is still open, should they also receive the offer and be allowed to accept it while the place remains free?

**A.** I haven't thought about that. Your call.

**Q37.** Which time zone should we use for ‘09:00 club time’, including the 09:00 reminders?

**A.** The club's own time zone, set once and used for everything shown and sent. Everyone is in one place, so 9:00 must mean 9:00. It's `timezone` in `config.json`, an IANA name, `Europe/London` if it's left out.

**Q38.** When a capacity reduction makes a trip over-full, can additional members still join its waiting list?

**A.** Yes. The over-full trip takes no more places, so a new sign-up goes on the waiting list, and positions still count from 1.

**Q39.** If another place becomes free while a late-window offer is still open, should everyone still waiting receive another offer email?

**A.** I haven't thought about that. Your call.

**Q40.** Which trip edits should trigger emails to people going or waiting: title changes, start-time changes, capacity changes, or others?

**A.** Cancelling a trip emails everyone signed up or waiting, so nobody is left wondering. Ask me about specifics.

**Q41.** Should members receive confirmation emails when they sign up, join the waiting list, or drop out?

**A.** I haven't thought about that. Your call.

**Q42.** Should waiting members receive an email whenever their queue position changes, or only when they receive a place, an offer, or news about the trip?

**A.** They're emailed when they get a place, so nobody misses it. Emailing them every time their position changes I haven't thought about. Your call.
