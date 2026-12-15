# Questions put to the client, and the client's answers

**Q1.** Is signup restricted to members already added by an organiser, or may anyone become a member by requesting a login link (and if someone unregistered requests a link, what should they be told)?

**A.** Only people an organiser has added can log in or sign up, through `POST /members`, which only an organiser can call. Nobody registers themselves, because open sign-up puts strangers on trips. Someone who isn't a member gets exactly the same reply as a member would and no mail is sent, so nobody can find out who's in the club.

**Q2.** When a place opens, should the first person waiting get it automatically, or receive an offer they must accept within a time limit (and how long should that limit be before it passes to the next person)?

**A.** Automatically. The first person waiting gets the place and is emailed. It's fair and it's no work for the organiser, so there's no time limit to pass it on.

**Q3.** Is the waiting list strictly first come, first served, or might some members get priority, reserved places or a ballot; and if someone leaves the list and rejoins, do they go to the back or keep their position?

**A.** Strictly first come, first served. No priority, no reserved places and no ballot. Someone who leaves the waiting list and signs up again goes to the back.

**Q4.** Until when may members sign up for and drop out of a trip relative to its start time, should organisers be able to set a future opening time for signups, and can these deadlines differ between trips?

**A.** Signing up and dropping out both stop when the trip starts. Dropping out after the start is refused with a plain message, and they still show as going. I haven't thought about opening times for sign-up or different deadlines per trip. Your call.

**Q5.** How close to departure should the service stop offering or automatically giving available places to people on the waiting list?

**A.** In the last 24 hours before a trip, a freed place isn't given automatically. Everyone waiting is emailed and the first to accept gets it, through `POST /trips/{id}/accept`. Someone moved up an hour before might never see the email, and then the seat goes empty. The 24 is `late_window_hours` in the config.

**Q6.** If an organiser reduces a trip's capacity below the number already booked, should the change be refused or should some bookings be removed (and which ones)?

**A.** Neither. Nobody is removed. The trip is over-full and takes no more sign-ups, and nobody moves up until it drops below the new number. The organiser sorts it out, because the tool doesn't throw anyone off a trip by itself.

**Q7.** If a trip's date or time changes, should existing bookings remain confirmed or should members have to confirm again?

**A.** I haven't thought about that. Your call.

**Q8.** Can members book only for themselves, or must the service support guests, household members or multiple places per booking?

**A.** A member can bring one named guest per trip, and the guest takes a place. Partners come along, but more than one guest crowds members out. Put the guest in `guest_name` on the sign-up; the limit is `guest_limit` in the config.

**Q9.** Should organisers be able to sign someone up or withdraw them on their behalf, for example after a phone call?

**A.** Yes. Some members phone. The organiser sends `member_id` with the sign-up or drop-out, and the member is emailed. A member can't do that for someone else.

**Q10.** Does each trip have one shared capacity, or might you need separate limits (e.g. transport and walking groups); and does an organiser leading a trip count towards the available places?

**A.** I haven't thought about that. Your call.

**Q11.** Will all members have the same booking eligibility, or might it depend on membership status, experience or qualifications; and is there an existing or planned membership system this service must follow for member details and status?

**A.** I haven't thought about eligibility. Your call. On a membership system: the national association plans one login for all clubs, so how a member is identified has to be swappable by a setting. `AUTH=header` trusts the `X-Member-Email` header and sends no login links.

**Q12.** Should every organiser be able to manage every trip, or should each trip have designated organisers; and who may grant and remove organiser access (any organiser or only a designated club administrator)?

**A.** Any organiser can do anything on any trip. Each trip also has a list of `contacts`, chosen from the organisers. It starts as whoever made the trip, can be changed with `PATCH /trips/{id}`, and replies to that trip's mail go to them. I haven't thought about who grants organiser access. Your call.

**Q13.** When a member is removed from the club or deleted, should their future bookings be withdrawn automatically and their places given to people waiting?

**A.** Yes. They're switched off, not deleted. Their places on future trips are freed and passed on by the normal rules, and they get no mail. Past trips still show them, because the club wants its history.

**Q14.** What trip information beyond the title and start time do members need (meeting point, route, difficulty, equipment, organiser contact), and will this service or another club channel provide it?

**A.** I haven't thought about that. Your call.

**Q15.** Are there limits on how many trips a member may join, such as preventing bookings for overlapping trips?

**A.** I haven't thought about that. Your call.

**Q16.** What should members see about their own booking (including waiting-list position), and can they see who else is attending or only the number of places taken?

**A.** They see their own state in `me` on the trip: going, waiting with their own `position`, offered, or none. They aren't told how long the waiting list is or who's on it. Someone with a place sees the others going as first name and initial, like "Mary O.". Someone without a place sees only how many are going, because phone numbers and full names must not get around.

**Q17.** Should past and cancelled trips remain visible to members, for how long, and what should members see after a trip is cancelled?

**A.** Past trips are left out of the list unless asked for. A cancelled trip stays in the list with `"cancelled": true`, and everyone signed up or waiting is emailed, because a trip that vanishes makes people phone. I haven't thought about how long they stay. Your call.

**Q18.** Which changes should trigger an email to affected members (joining, withdrawing, waiting-list movement, gaining a place, trip edits, cancellation), and should both booked and waiting members get cancellation emails?

**A.** The one that matters most is that a member who gets a place is emailed. And yes, on a cancellation both booked and waiting members get an email. Ask me about specifics.

**Q19.** How long before departure should the trip reminder be sent, and should the schedule be the same for every trip or chosen by organisers per trip?

**A.** Two days before, at 09:00 club time, set once for the club in the config as `reminder_days` and `reminder_hour`. Two days gives time to fill a freed place before the 24-hour rule starts.

**Q20.** Should reminders go only to confirmed attendees, or also to people on the waiting list (and if so, what should it tell them about whether they may attend)?

**A.** Only people with a place. It tells them how to drop out.

**Q21.** If someone gains a place or joins after the normal reminder time, should they receive a reminder immediately?

**A.** Yes. They get the reminder at once, one time.

**Q22.** If the service restarts after a reminder was due, how late is it still useful to send it; and if a trip's start time changes after reminders have gone out, when should another be sent?

**A.** Each reminder goes out exactly once, restart or not. I haven't thought about how late is still useful or what to do when the start time changes. Your call.

**Q23.** Should organisers receive emails about individual signups and withdrawals, or only about events needing their attention (or is checking the attendance list sufficient)?

**A.** I haven't thought about that. Your call.

**Q24.** Which parts of notification emails, such as wording and club contact details, should volunteers be able to edit themselves?

**A.** The wording of every email lives in files under `templates/`, one per kind of mail, so the secretary can reword them without touching code. The club contact address goes in `config.json` as `club_contact`.

**Q25.** Does each member have a separate email address, or must we support people sharing an inbox who would consequently be able to access one another's accounts?

**A.** Every member has their own address. Addresses are compared ignoring case and spaces, and a second member with the same address is refused.

**Q26.** Who is authorised to restore access when a member or the sole organiser loses access to their email address, and how should members correct their contact details?

**A.** I haven't thought about that. Your call.

**Q27.** When a member is deleted, should their personal details and attendance history be erased (including from historical records and stored email files), or retained; and how long should former members' details and completed trips' attendance records be kept?

**A.** They're switched off, not deleted, and past trips still show them, because the club wants its trip history. I haven't thought about how long to keep things. Your call.

**Q28.** Does the club need a record of which organiser changed membership, organiser permissions or trip details, and how long should that record be kept?

**A.** Yes. Anything an organiser does for someone else, or to a trip, is recorded with who and when, and organisers can read it at `GET /log`. When a member says "I never dropped out", someone has to be able to check. I haven't thought about how long to keep it. Your call.

**Q29.** If a booking can be saved but its email cannot be written, should the booking stand while the service retries; and if a crash leaves it uncertain whether an email was produced, is a possible duplicate preferable to a possibly missed message?

**A.** The booking stands. The failed mail is kept and organisers can list failures at `GET /mail/failures`, because a sign-up must not be lost just because mail is down. I haven't thought about retrying or duplicates. Your call.

**Q30.** Who will collect the files in the outbox, and will they leave those files in place or remove them?

**A.** I haven't thought about that. Your call.

**Q31.** If a member reports that an email never arrived, what recovery action should an organiser be able to take?

**A.** I haven't thought about that. Your call.

**Q32.** Who should be alerted when the service cannot save data or produce emails?

**A.** I haven't thought about that. Your call.

**Q33.** Where will the service run, and who will be responsible for restarting it after a failure?

**A.** I haven't thought about that. Your call.

**Q34.** How much recent booking activity could the club tolerate losing if the host's storage fails?

**A.** A sign-up that's been confirmed must survive the server being killed, because a lost sign-up strands someone. I haven't thought about the disk itself failing. Your call.

**Q35.** Should an accidentally cancelled trip be recoverable with its bookings and waiting-list order intact?

**A.** I haven't thought about that. Your call.

**Q36.** What changes to how the club runs trips are already planned or likely within the next year, and which trip rules should organisers be able to change themselves without asking a developer?

**A.** The numbers will be argued about at the next committee meeting, so they live in `DATA_DIR/config.json`, not in code. That covers the club name, time zone, reminder days and hour, the late window and the guest limit.

**Q37.** Are paid trips or deposits likely to become part of booking, and do you expect recurring walks or trips with separately bookable sessions rather than individual events?

**A.** I haven't thought about that. Your call.

**Q38.** In AUTH=header mode, will a trusted login gateway verify each person's identity, replace any caller-supplied X-Member-Email header, and prevent people from reaching this service directly, or must we provide that protection?

**A.** I haven't thought about that. Your call.

**Q39.** If only one place is available when a member signs up with a guest, should the member take it while the guest waits, or should both wait together until two places are free?

**A.** They wait together. A member and their guest are one booking, and the guest never holds a place or waits on their own.

**Q40.** If the first waiting booking needs two places but only one is free, should that place stay reserved until both can go, or go to the next booking that fits?

**A.** It goes to the next booking that fits, so a single behind them gets it. The pair stays first in line. An empty seat is worse than a skipped turn.

**Q41.** During the final 24 hours (late window), can a new signup take a place that has been offered to the waiting list, or is it reserved for waiting members to accept?

**A.** I haven't thought about that. Your call.

**Q42.** After signing up, should members be able to add, cancel or change a guest (including when accepting a late offer) while keeping their own confirmed place or waiting-list position? If a waiting member adds a guest later, should the booking keep its position or move to the back?

**A.** I haven't thought about changing guests later or what it does to someone's position. Your call.

**Q43.** If a trip is postponed after waiting members have been offered a place, putting it outside the final 24 hours again, should the service return to automatically assigning places in waiting-list order?

**A.** I haven't thought about that. Your call.

**Q44.** Is guest_limit intended only to switch between no guests and one guest, or should raising it later allow several named guests on one booking?

**A.** A booking is a member plus at most one guest. `guest_limit` in the config is there so the committee can set it to 0 and turn guests off. I haven't thought about allowing more than one. Your call.

**Q45.** Will the national association identify members using the same email addresses the club holds, or might it use different addresses or permanent membership numbers?

**A.** I haven't thought about that. Your call.

**Q46.** Which time zone should the club use for its 09:00 reminders?

**A.** The club's own time zone, set once as `timezone` in the config. It's `Europe/London` unless someone changes it. Everyone is in one place, so 9:00 has to mean 9:00 there.

**Q47.** When the committee changes the reminder settings, late window or guest limit, should the new rules apply to existing trips or only to trips created afterwards?

**A.** I haven't thought about that. Your call.

**Q48.** Which waiting-list events should trigger emails: confirmation when joining the waiting list, confirmation when withdrawing (including self-initiated changes), and notification whenever a queue position improves even if no place is available, or only when a place is offered or given?

**A.** A member who is given a place is emailed. In the last 24 hours, everyone waiting is emailed that a place is free. I haven't thought about confirmations for joining or leaving the waiting list, or about mail when someone's position improves. Your call.

**Q49.** If an organiser moves a trip's start time into the past, should that change be refused or should the trip immediately be treated as having started?

**A.** I haven't thought about that. Your call.

**Q50.** Should every title or start-time change be emailed to everyone booked or waiting, or only changes to the start time?

**A.** I haven't thought about that. Your call.

**Q51.** If someone drops out after receiving a reminder and later rejoins the same trip, should they receive a fresh reminder?

**A.** Yes. Anyone who gets a place after the reminder time gets the reminder at once, one time.

**Q52.** If a trip's only contact organiser is removed from the club, which organiser or club address should take over as its contact?

**A.** If a trip has no contacts left, replies go to the club contact address, `club_contact` in the config.
