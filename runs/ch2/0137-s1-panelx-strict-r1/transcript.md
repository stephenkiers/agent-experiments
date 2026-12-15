# Questions put to the client, and the client's answers

**Q1.** When a place becomes available, should the next person waiting get it automatically, or receive an offer they must accept before a deadline?

**A.** Automatically. The first person waiting gets the place and is emailed. It's fair and it's no work for the organiser.

**Q2.** Should waiting places always be allocated in signup order, or are there exceptions or priorities (for particular members or trips, now or later)?

**A.** First come, first served. It has to be fair and plain to see. Ask me about specifics.

**Q3.** Should only members added by an organiser be able to log in, or may anyone with an email address join by requesting a login link?

**A.** Only people an organiser has added as members. Nobody registers themselves. The club knows its members, and open sign-up invites strangers on to trips.

**Q4.** How close to a trip's start should signups and joining the waiting list close?

**A.** Sign-ups close when the trip starts, not before. Nobody can sign up for a trip that has started.

**Q5.** Should members be able to drop out through the service at any time (even after the trip starts), or is there a cutoff after which they must go through an organiser?

**A.** They can drop out themselves right up to the start. Once the trip has started it's too late. They get a plain message saying the trip has started, and they still show as going. Money and reservations are the organiser's business, not the tool's.

**Q6.** How close to a trip's start should waiting members still be offered or automatically given a place?

**A.** In the last 24 hours a freed place isn't given automatically. Everyone waiting is emailed and the first to accept gets it, with `POST /trips/{id}/accept`. Someone moved up an hour before may never see it, and the seat goes empty. The 24 is `late_window_hours` in the config.

**Q7.** If places must be accepted, how long should an offer remain open before it passes to the next person?

**A.** In the last 24 hours it doesn't pass from person to person. Everyone waiting is offered it at once and the first to accept gets it.

**Q8.** If someone declines an offered place or lets it expire, should they leave the waiting list or remain eligible for a later offer?

**A.** I haven't thought about that. Your call.

**Q9.** If an organiser reduces a trip's capacity below the number already booked, should we refuse the change, keep existing bookings, or move some people to the waiting list?

**A.** Keep everyone. Nobody is removed. The trip is over-full, takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q10.** When a trip's date or time changes, should existing bookings stay confirmed or must members confirm again?

**A.** I haven't thought about that. Your call.

**Q11.** When a member is removed or deleted, should their future bookings and waiting-list entries be cancelled automatically, releasing places to waiting members?

**A.** Yes. A removed member is switched off, not deleted. Their places on future trips are freed and passed on to whoever is waiting, and past trips still show them. The removed member gets no mail.

**Q12.** Do organisers need to make changes on a member's behalf, such as booking or withdrawing them (for example after a phone call) or correcting their name, phone number or email?

**A.** Yes, an organiser can sign a member up or drop them out on their behalf, and the member is emailed. Some members phone. The organiser's call carries `member_id`. As for correcting names and details, I haven't thought about that. Your call.

**Q13.** Do any members share an email address while needing separate memberships and bookings, given that anyone with access to that inbox could sign in as them?

**A.** No. Every member has their own address. A second member with the same address is refused, and addresses are compared ignoring case and spaces.

**Q14.** Might a member need to book for a guest or household, rather than only themselves?

**A.** One guest per trip, named, and the guest takes a place. Partners come along, and more than one would crowd members out. The sign-up carries `guest_name`, and that booking counts 2 in `places_taken`.

**Q15.** Could eligibility to book depend on membership status, experience or other qualifications?

**A.** I haven't thought about that. Your call.

**Q16.** Might trips have separate allocations of places, such as seats for drivers or places reserved for new members?

**A.** I haven't thought about that. Your call.

**Q17.** What information beyond title and start time must members receive to attend safely, such as meeting point, difficulty, equipment or an organiser's contact details?

**A.** I haven't thought about that. Your call.

**Q18.** Which events or changes (including trip edits, getting a place, joining the waiting list, dropping out and queue position changes) should trigger an email to affected members?

**A.** Anyone who gets a place off the waiting list is emailed, so nobody misses a seat they've been given. Ask me about specifics.

**Q19.** When a trip is cancelled, should all booked and waiting members be emailed immediately?

**A.** Yes. Everyone signed up or waiting is emailed. A trip that just vanishes makes people phone.

**Q20.** When should the reminder email be sent relative to the trip's start?

**A.** Two days before, at 09:00 club time. That gives time to fill a freed place before the 24-hour rule starts. It's `reminder_days` and `reminder_hour` in the config.

**Q21.** Should reminders also go to people on the waiting list, and if so, what should they say about whether they may attend?

**A.** No, reminders go only to people with a place.

**Q22.** If someone gets a place after the reminder time has passed, should they immediately receive a reminder or trip information, and what should it include?

**A.** Yes, they get the reminder at once, one time. It's the normal reminder, including how to drop out.

**Q23.** If a trip is rescheduled after reminders have been sent, should another reminder be sent before the new start time?

**A.** I haven't thought about that. Your call.

**Q24.** Which local time zone should be used when writing trip times in emails?

**A.** The club's own time zone, set once and used everywhere. Everyone is in one place, so "9:00" must mean 9:00. It's `timezone` in `config.json` and defaults to `Europe/London`.

**Q25.** Which member actions, such as signups and dropouts, should organisers be emailed about, rather than checking attendance through the service?

**A.** I haven't thought about that. Your call.

**Q26.** Should members be able to see their own booking status and waiting-list position when viewing trips?

**A.** Yes. A member sees their own state: going, waiting with their own position, offered, or none. They aren't shown how long the list is or who's on it. It's `me` with `status`, plus `position` when waiting.

**Q27.** Should the trip list show only upcoming active trips, or should cancelled and past trips remain visible?

**A.** Cancelled trips stay in the list marked `cancelled: true`, because a trip that vanishes makes people phone. Past trips are left out unless asked for, and the list is soonest first.

**Q28.** Who may grant or remove organiser access?

**A.** I haven't thought about that. Your call.

**Q29.** Should every organiser be able to manage all trips and members (including deleting other organisers), now and later, or should some be restricted to particular trips or tasks?

**A.** Any organiser can do anything on any trip. Each trip also has its `contacts`, which start as the organiser who made it and can be changed. Replies go to those contacts.

**Q30.** Do any members need extra privacy protections, such as children whose contact details belong to a parent or guardian?

**A.** I haven't thought about that. Your call.

**Q31.** What personal information, including attendee names and phone numbers, may be included in notification emails?

**A.** I haven't thought about that. Your call.

**Q32.** When a member is deleted, what information must be erased and what, if anything, should remain in historical records?

**A.** They aren't deleted, they're switched off. The club wants its trip history, so past trips still show them. Beyond that, I haven't thought about it.

**Q33.** How long should completed trips, attendance and waiting lists, and outgoing email files be retained and accessible to organisers?

**A.** I haven't thought about that. Your call.

**Q34.** Which actions need a history of who made the change and when (for example to resolve booking disputes), and who may view it?

**A.** Anything an organiser does for someone else, or to a trip, is recorded with who and when. When a member says "I never dropped out", someone has to be able to check. Organisers can read it at `GET /log`.

**Q35.** Who should be able to immediately block an account and revoke its sessions if an email account or login link is compromised?

**A.** I haven't thought about that. Your call.

**Q36.** What information must organisers have available if the service is unavailable on the day of a trip?

**A.** I haven't thought about that. Your call.

**Q37.** Who will be responsible for keeping the service running and investigating failures?

**A.** I haven't thought about that. Your call.

**Q38.** How much recent booking data could the club tolerate losing if the machine or its storage fails?

**A.** None. A sign-up that's been confirmed must survive the server being killed, because a lost sign-up strands someone.

**Q39.** Which booking rules do you already expect to change after the first version?

**A.** The numbers: the reminder days and hour, the late window, the guest limit. They'll be argued about at the next committee meeting, so they live in `DATA_DIR/config.json`, not in code.

**Q40.** If a member cannot receive email, should they still keep a place allocated to them from the waiting list?

**A.** I haven't thought about that. Your call.

**Q41.** If a member signs up with a guest but only one place is available, should both wait until there are two places, or should the member take the place while the guest waits?

**A.** They wait together. A booking is the member plus their guest, and a guest never holds a place or waits on their own. The pair moves up when two places are free.

**Q42.** If the first waiting booking needs more places than are free, should those places be held until the whole booking fits, or go to a smaller booking further down the list?

**A.** It goes to the smaller booking further down. An empty seat is worse than a skipped turn, so the single gets the place and the pair stays first in line until two are free.

**Q43.** During the late window (the last 24 hours), do waiting members have exclusive access to available places, or may someone not on the waiting list claim one through a new signup?

**A.** I haven't thought about that. Your call.

**Q44.** May a member add or withdraw a guest without losing their own place or waiting-list priority (including where an added guest goes if the trip is full), and if the member drops out, may the guest still attend?

**A.** Adding a guest later is just a second `POST /trips/{id}/signup` with `guest_name`. If the trip is full it's refused with a plain message and their booking stays as it was, because a guest never waits alone. I haven't thought about withdrawing a guest; your call. If the member drops out, the guest goes too.

**Q45.** When a configured booking rule changes, should it apply to trips already open and their existing bookings, or only to trips created or opened afterwards?

**A.** I haven't thought about that. Your call.

**Q46.** Should reminder timing, the late window and guest limits always apply club-wide, or will organisers need different settings for individual trips?

**A.** Club-wide. They're the club's values in `DATA_DIR/config.json`, one rule everywhere, and the committee will argue the numbers, not each organiser.

**Q47.** If someone accepts a last-minute offer after all available places have been claimed, what should they be told, and should they remain on the waiting list?

**A.** They're told plainly that the place has gone. Whether they stay on the waiting list after that I haven't thought about. Your call.

**Q48.** If someone joins the waiting list while a late-window offer is open, should they also receive it and be able to accept immediately?

**A.** I haven't thought about that. Your call.

**Q49.** Can a guest also be a club member, including someone who already has their own booking for that trip?

**A.** I haven't thought about that. Your call.

**Q50.** Should organisers be able to book or withdraw someone after the trip starts, or must the same cutoff apply to everyone?

**A.** Same cutoff for everyone. Nobody signs up for a trip that has started, and once it has started the record still shows them as going.

**Q51.** Which trip edits should trigger an email to booked or waiting members: title, start time, capacity or contact changes?

**A.** Anyone who gets a place because the places went up is emailed, same as anyone else moved off the waiting list. Title, time and contact changes I haven't thought about. Your call.

**Q52.** Should members receive a confirmation email for each signup or dropout they make themselves, including joining or leaving the waiting list?

**A.** I haven't thought about that. Your call.

**Q53.** May a trip's contacts be ordinary club members, or must they be organisers?

**A.** Organisers. The trip's `contacts` are chosen from the organisers, set with `PATCH /trips/{id}`, because replies need to reach someone who can sort things out.

**Q54.** Which parts of the emails, if any, should volunteers be able to change without a developer changing the service?

**A.** All the wording. Each kind of mail has its own text file under `templates/`, so the secretary can reword them without touching code.

**Q55.** Will the screens and backend always be updated together, or must older versions of the screens keep working when the backend changes?

**A.** I haven't thought about that. Your call.
