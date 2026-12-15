# Questions put to the client, and the client's answers

**Q1.** Should only members already added by an organiser be able to log in, or can someone join the club by requesting a login link with a new email address?

**A.** Only people an organiser has added. Nobody registers themselves. The club knows its members, and open sign-up invites strangers on to trips.

**Q2.** Does every member have a unique email address, or must people sharing an email address be able to hold separate memberships and book separately?

**A.** Every member has their own address. Treat addresses as the same if they differ only in case or spaces, and refuse a second member with an address that's already taken.

**Q3.** Should every organiser be able to manage every trip (and see its attendee details) and all members, or should some organisers have restricted responsibilities?

**A.** Any organiser can do anything on any trip. There are only six of them, and they cover for each other.

**Q4.** When a place frees up on a full trip, should the first person waiting get it automatically, or be offered it and have to accept within a time limit (and if so, how long)?

**A.** The first person waiting gets it automatically, and they're emailed. It's fair, and it's no work for the organiser.

**Q5.** If freed places are offered for acceptance, what should happen to someone's waiting-list entry when they decline or miss the deadline?

**A.** I haven't thought about that. Your call.

**Q6.** Are all trips and places open equally to all members, or are there eligibility rules, reserved places or priority groups? Should waiting-list priority always follow sign-up order?

**A.** Everyone is equal: first come, first served, and the waiting list follows the order people signed up. No reserved places or priority groups.

**Q7.** Is there a cut-off after which members can no longer drop out or sign up (e.g. a set time before the start), and what should happen to a late drop-out's place?

**A.** The cut-off is the start of the trip. Nobody signs up after that, and a drop-out after the start is refused with a plain message and they still show as going. Inside the last 24 hours (`late_window_hours` in the config), a freed place isn't handed out automatically. Everyone waiting is emailed and the first to accept with `POST /trips/{id}/accept` gets it, because someone moved up an hour before may never see it.

**Q8.** When a trip's start time changes, should existing bookings and waiting-list positions carry over automatically, or must members reconfirm?

**A.** I haven't thought about that. Your call.

**Q9.** Should cancelling a trip be permanent, or should organisers be able to reopen it with its previous bookings and waiting list restored?

**A.** I haven't thought about reopening. Your call.

**Q10.** If an organiser reduces the number of places below the number already going, should the change be refused, should the latest sign-ups move to the front of the waiting list, or should everyone keep their place?

**A.** Everyone keeps their place. The trip is over-full, takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q11.** Can organisers add a member to a trip or remove one from it on their behalf, and may they go over the places limit when doing so?

**A.** Yes, an organiser can sign a member up or drop them out by sending `member_id` in the body, and the member is emailed. Some members phone rather than click. Going over the limit I haven't thought about. Your call.

**Q12.** Does a trip's places limit include walk leaders, or are their places accounted for separately?

**A.** I haven't thought about that. Your call.

**Q13.** Do members ever bring guests, so that one sign-up could take more than one place?

**A.** Yes. A member may bring one named guest per trip, sent as `guest_name`, and the guest takes a place, so that booking counts 2 in `places_taken`. Partners come along, but more than one guest would crowd members out.

**Q14.** Should waiting-list members be emailed whenever their queue position changes, or only when they get a place?

**A.** They're emailed when they get a place. Mail for position changes I haven't thought about. Your call.

**Q15.** Which trip changes should email people (new start time, title, number of places, cancellation), and should waiting-list members get these too?

**A.** A cancellation emails everyone signed up or waiting. A trip that vanishes without a word makes people phone. The other changes I haven't thought about. Your call.

**Q16.** How long before a trip should the reminder be sent, and should only people with a place get it, or those on the waiting list too?

**A.** Two days before, at 09:00 club time, and only to people with a place. Make those `reminder_days` and `reminder_hour` in the config. Two days gives time to fill a freed place before the 24-hour rule starts.

**Q17.** If someone signs up after the reminder time has passed, or a trip is moved to a new date, should they get a reminder (again)?

**A.** If they get a place after the reminder time has passed, send them the reminder at once, one time. A trip moved to a new date I haven't thought about. Your call.

**Q18.** If the service is temporarily offline when a reminder is due, should it send the reminder when it restarts, provided the trip has not started?

**A.** Yes. Each reminder is sent exactly once, whatever happens with restarts.

**Q19.** Who should see names and phone numbers: only organisers, or may ordinary members see who else is going on a trip (names only, or phones too)?

**A.** A member with a place sees the others going as first name and initial, like "Mary O." Phone numbers and full names are for organisers only. A member without a place sees only how many are going, because the committee doesn't want phone numbers getting around.

**Q20.** How long should an emailed login link stay valid, and should it work only once?

**A.** Seven days, and it can be used more than once. Members open mail days late and click twice, and nothing here is worth stealing.

**Q21.** How long should a member stay logged in before needing a new link?

**A.** Ninety days.

**Q22.** Should adding a member automatically send them a welcome email with a login link, or should they request their first link themselves?

**A.** I haven't thought about that. Your call.

**Q23.** When a member is removed from the club, should they be dropped from upcoming trips (with waiting people moving up), and should their past trip records and personal details be kept or erased?

**A.** Switch them off, don't delete them. Their places on future trips are freed and passed on in the normal way, and past trips still show them, because the club wants its trip history. The removed member gets no mail.

**Q24.** Which time zone should be used when displaying trip times in emails?

**A.** The club's own time zone, set once as `timezone` in the config, with `Europe/London` if it's not set. Everyone is in one place, so "9:00" must mean 9:00.

**Q25.** Besides title, start time and places, is there other trip information members need, such as meeting point, difficulty, cost or a description?

**A.** I haven't thought about that. Your call.

**Q26.** Can members sign up as soon as a trip is created, or does booking open at a set time, and should members be emailed when a new trip is added?

**A.** I haven't thought about that. Your call.

**Q27.** Should organisers be emailed when something happens, such as a drop-out close to the trip or a waiting-list person moving up, and if so which events and which organisers?

**A.** I haven't thought about that. Your call.

**Q28.** Should people get an email confirming their own actions (signing up, joining the waiting list, dropping out), or only changes made by others or by the system?

**A.** When an organiser acts for a member, the member is emailed. Confirmations for their own actions I haven't thought about. Your call.

**Q29.** Should members be limited in any way, such as not being booked on two trips on the same day or a maximum number of upcoming trips?

**A.** I haven't thought about that. Your call.

**Q30.** If someone drops out and signs up again, is it fine that they go to the back of the queue?

**A.** Yes, they go to the back.

**Q31.** Should organisers be able to correct or cancel trips after they have started or finished?

**A.** I haven't thought about that. Your call.

**Q32.** Should cancelled and past trips still appear in the trip list for members, or only upcoming ones?

**A.** Past trips are left out unless someone asks for them. Cancelled ones stay in the list marked `cancelled: true`, so nobody is left wondering where a trip went.

**Q33.** Do you have an existing member list to load in, and if so in what format?

**A.** I haven't thought about that. Your call.

**Q34.** Do you need organisers to be able to promote or demote other organisers, or edit a member's name, phone or email, after they've been added?

**A.** I haven't thought about that. Your call.

**Q35.** Should members be able to update their own name, phone number or email address?

**A.** I haven't thought about that. Your call.

**Q36.** Is payment involved for any trip, or do you need to record attendance or no-shows afterwards?

**A.** I haven't thought about that. Your call.

**Q37.** Should waiting lists have a maximum size, or may any number of members join them?

**A.** I haven't thought about that. Your call.

**Q38.** How long should completed trips and their booking histories be kept?

**A.** I haven't thought about that. Your call.

**Q39.** Do you need a history showing which organiser changed a trip or member record and when?

**A.** Yes. Anything an organiser does for someone else, or to a trip, is recorded with who and when, and organisers can read it at `GET /log`. When a member says "I never dropped out", someone has to be able to check.

**Q40.** If a member signs up with a guest but only one place is available, should both wait together, or should the member get the place while the guest waits?

**A.** They wait together. A member and their guest are one booking, and a guest never holds a place on their own.

**Q41.** If the first waiting booking includes a guest and only one place becomes free, should that place stay reserved until both can go, go to the next waiting booking that needs only one place, or go to the member alone without their guest?

**A.** It goes to the next waiting booking that needs only one place, and the pair stays first in line until two places are free. An empty seat is worse than a skipped turn.

**Q42.** During the last 24 hours, may a newly signing-up member take a freed place immediately, or must freed places be reserved for people already waiting, who claim them through /accept?

**A.** I haven't thought about that. Your call.

**Q43.** If an organiser increases a trip's capacity during the last 24 hours, should the extra places be handled like places freed by drop-outs (waiting members emailed an invitation to claim them through /accept), or should waiting members be promoted automatically in waiting-list order?

**A.** Treat them like any other freed places, by the normal rules. Inside the last 24 hours that means everyone waiting is emailed and the first to accept with `POST /trips/{id}/accept` gets it.

**Q44.** Can a member add or remove a guest after signing up, and should that change affect their existing place or their waiting-list priority?

**A.** Yes, a member can add a guest later by signing up again with `guest_name`. Removing a guest, and whether any of it changes their place or priority, I haven't thought about. Your call.

**Q45.** Where should the service read its configuration (timezone, late_window_hours, reminder_days, reminder_hour)? Is DATA_DIR/config.json suitable, or does your deployment require another location or format?

**A.** `DATA_DIR/config.json` is right, read at start, with every key optional. The numbers will be argued about at the next committee meeting, so they can't live in the code.

**Q46.** If a trip's start time changes after reminders have already been sent, should everyone going receive a new reminder at the rescheduled reminder time?

**A.** I haven't thought about that. Your call.
