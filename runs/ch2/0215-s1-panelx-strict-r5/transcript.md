# Questions put to the client, and the client's answers

**Q1.** Can anyone join by requesting a login link, or must an organiser add them as a member first?

**A.** An organiser has to add them first; nobody registers themselves. The club knows its members, and open sign-up would let strangers on to trips.

**Q2.** When a place becomes available, should the next person waiting get it automatically, or receive an offer they must accept? If an offer, how long should it stay open before passing to the next person, and might this differ by trip?

**A.** Normally it's automatic: the first person waiting gets the place and is emailed. That's fair, and it's no work for the organiser. In the last 24 hours before a trip it's different: everyone waiting is emailed and the first to accept gets it, using `POST /trips/{id}/accept`. That window is one club-wide setting, `late_window_hours` in the config, not something set per trip.

**Q3.** Should waiting-list places always go in signup order, or are there priority rules (by trip or membership type) that organisers need to apply?

**A.** Signup order, first come first served. I don't want any priority rules.

**Q4.** What should happen if an organiser reduces a trip's capacity below the number already booked, and should this be a fixed club rule or an organiser's choice?

**A.** Nobody is removed. The trip is just over-full and takes no more sign-ups, and the organiser sorts it out. That's a fixed rule, because the tool doesn't throw anyone off a trip by itself.

**Q5.** How close to a trip's start should members be allowed to sign up, and should organisers be able to set this deadline separately for each trip?

**A.** Members can sign up right up until the trip starts, and not after. I haven't thought about per-trip deadlines. Your call.

**Q6.** How close to departure may members drop out, or is there a withdrawal cutoff after which they must contact an organiser? Should this be settable per trip?

**A.** They can drop out themselves any time before the trip starts, with no earlier cutoff. I haven't thought about making it settable per trip. Your call.

**Q7.** How close to departure should the service stop offering or promoting places from the waiting list?

**A.** It doesn't stop. In the last 24 hours it just changes how places are given out: everyone waiting is emailed and the first to accept gets it. Someone moved up an hour before may never see the email, and then the seat goes empty. The hours are `late_window_hours` in the config.

**Q8.** If a trip's date or start time changes, should existing bookings remain confirmed or must members confirm again, and should reminders be rescheduled for the new time (including when reminders have already been sent)?

**A.** I haven't thought about that. Your call.

**Q9.** Is each booking always for one member, or do members need to book places for guests, family or groups?

**A.** A member can bring one guest per trip. The guest is named and takes a place, so the sign-up carries `guest_name`. Partners come along, but more than one guest would crowd members out.

**Q10.** Should every organiser be able to manage every trip and member, or should management be restricted to assigned organisers or particular actions? Will this stay club-wide?

**A.** Any organiser can do anything on any trip, and that's club-wide. Each trip has a list of `contacts` chosen from the organisers, and replies to its mail go to them.

**Q11.** Do organisers need to book or withdraw places on behalf of members, for example those who cannot use the online service?

**A.** Yes. An organiser can sign a member up or drop them out by sending `member_id`, and the member gets an email about it. Some members phone rather than use it.

**Q12.** Can organisers book places for themselves, and do walk leaders count towards a trip's capacity?

**A.** I haven't thought about that. Your call.

**Q13.** Who may grant organiser privileges, what should happen if someone tries to remove the club's last organiser, and who restores access when an organiser loses access to their email account?

**A.** I haven't thought about that. Your call.

**Q14.** May two members share an email address, given that anyone with access to that inbox could log in as either person?

**A.** No, every member has their own address. Addresses are compared ignoring case and spaces, and adding a second member with the same address is refused.

**Q15.** What should someone requesting a login link see if their email address is not on the membership list, and who should members contact if they cannot log in or need help with a booking?

**A.** They see exactly the same reply as a member would. Otherwise anyone could find out who's in the club. I haven't thought about who they should contact for help. Your call.

**Q16.** When a member leaves or is removed, should their future bookings be withdrawn immediately and their places passed to people waiting?

**A.** Yes. They're switched off rather than deleted, and their places on future trips are freed and passed to whoever is waiting. Their past trips still show them.

**Q17.** When a trip is cancelled, should everyone confirmed or waiting receive a cancellation email, and should the trip remain visible to members with a cancelled label?

**A.** Yes to both. Everyone signed up or waiting gets an email, and the trip stays in the list with `cancelled: true`. A trip that just vanishes makes people phone.

**Q18.** Which events should trigger an email to members (joining the waiting list, every change in queue position, getting a place, dropping out, trip detail edits)?

**A.** The one that matters most is getting a place: when someone moves up from the waiting list, they're emailed. Ask me about specifics.

**Q19.** Which booking changes or events, such as late withdrawals or cancellations, should also trigger an email to organisers?

**A.** I haven't thought about that. Your call.

**Q20.** How long before a trip's start should the reminder email be sent, and should this be a club-wide setting or chosen by organisers per trip?

**A.** Two days before, at 09:00 club time. It's club-wide, set in the config as `reminder_days` and `reminder_hour`. Two days leaves time to fill a freed place before the 24-hour rule starts.

**Q21.** Should reminders go only to confirmed attendees, or also to people still on the waiting list, and what should the waiting-list reminder tell them to do?

**A.** Only to people with a place, so there's no waiting-list reminder at all. The reminder tells people how to drop out.

**Q22.** If someone gets a place after the normal reminder time, or the service restarts after missing a reminder time, what reminder or joining information should they receive, and when is it too late to send?

**A.** If someone gets a place after the reminder time, they're sent the reminder straight away, once. If the server restarts or the clock jumps past the reminder time, each reminder still goes out exactly once. I haven't thought about when it's too late to send. Your call.

**Q23.** What information should members see about a trip before committing (e.g. meeting point, difficulty, expected duration), and should they always see their own booking status and waiting-list position?

**A.** I haven't thought about the trip details. Your call. They should always see their own state under `me`: going, waiting with their own `position`, offered, or none. They aren't shown how long the waiting list is or who's on it.

**Q24.** Which signup restrictions, such as membership status or walking experience, are likely to vary between trips?

**A.** I haven't thought about that. Your call.

**Q25.** Will trips need separate place limits for categories such as transport options or walking groups?

**A.** I haven't thought about that. Your call.

**Q26.** If someone drops out and later signs up again, should they join the back of any waiting list?

**A.** Yes, they go to the back.

**Q27.** Which time zone should be used in emails and when showing trip times to members?

**A.** The club's own time zone, set once as `timezone` in the config, `Europe/London` if it's not set. It's used everywhere, in emails and on screen. Everyone is in one place, so 9:00 has to mean 9:00.

**Q28.** When a member leaves or is removed, what information must the club retain and for how long (including past bookings and deleted members' details), and might these retention periods need to change?

**A.** They're switched off, not deleted, and past trips still show them, because the club wants its trip history. I haven't thought about retention periods. Your call.

**Q29.** How long should attendance lists and waiting lists remain available after a trip?

**A.** I haven't thought about that. Your call.

**Q30.** What personal information may notification emails contain about other members, are any trips sensitive enough to hide their details from uninvited members, and does the club include children or members whose contact details need extra access restrictions?

**A.** Other members are only ever shown as first name and initial, like "Mary O.". Phone numbers and full names are for organisers only, because phone numbers must not get around. I haven't thought about sensitive trips or children. Your call.

**Q31.** Which organiser actions must be recorded for accountability (e.g. viewing contact details, deleting members, granting organiser access), and who may inspect those records?

**A.** Anything an organiser does for someone else, or to a trip, is recorded with who did it and when. Organisers can read the record at `GET /log`. When a member says "I never dropped out", someone has to be able to check.

**Q32.** Who will have access to the server's saved data and outgoing email files (which include usable login links), and what backup and recovery arrangements will the club have for DATA_DIR?

**A.** I haven't thought about that. Your call.

**Q33.** Are there privacy commitments or legal requirements the club has already agreed to that this service must meet?

**A.** I haven't thought about that. Your call.

**Q34.** How will volunteers collect and send the email files in the outbox, so we can agree when those files may be removed?

**A.** Writing to the outbox is only the default. How mail is sent should be swappable with the `MAIL_SENDER` setting, which names a Python module with `send(message)`, because the club will move to a mail service later. I haven't thought about when the files can be removed. Your call.

**Q35.** Will member records continue to be maintained here, or is there an existing membership system this service will eventually need to follow?

**A.** I haven't thought about that. Your call.

**Q36.** Is email-link login likely to remain the only login method, or is another method already planned?

**A.** Another one is planned: the national association wants one login for all clubs. So login should be swappable by a setting, `AUTH=header`, which trusts the `X-Member-Email` header and sends no links.

**Q37.** Should notification choices be controlled by the club, by each member, or per trip, and will volunteers need to edit email wording without changing the code?

**A.** I haven't thought about notification choices. Your call. On wording, yes: every email's text lives in files under `templates/`, one per kind of mail, so the secretary can reword them without touching code.

**Q38.** Is this service likely to support other clubs that need their own members, organisers and rules?

**A.** I haven't thought about that. Your call.

**Q39.** Are any other changes planned for the first year that could affect how trips or bookings work, such as recurring or multi-session trips, booking fees or payments, or communication channels besides email?

**A.** I haven't thought about that. Your call.

**Q40.** Will future API changes need to keep older versions of the screens working during a transition?

**A.** I haven't thought about that. Your call.

**Q41.** If a member signs up with a guest but only one place is available, should both wait until two places are free, or may the member take the place while the guest waits?

**A.** They wait together until two places are free. A member and their guest are one booking, and the guest never holds or waits for a place on their own.

**Q42.** If the first waiting booking needs two places but only one is free, should that place stay empty/reserved for them until another opens, or go to the next booking that fits?

**A.** It goes to the next booking that fits, so a single person behind them gets it, and the pair stays first in line. An empty seat is worse than a skipped turn.

**Q43.** During the late acceptance window, may a newly signing-up member (not already waiting) take an available place immediately, or must they join the waiting list and accept an offer, with waiting members having exclusive access?

**A.** I haven't thought about that. Your call.

**Q44.** Should members be able to add, remove or rename a guest after signing up while keeping their own confirmed place or waiting-list position? If the trip is full when a guest is added, should the member keep their place while the guest waits, or must both withdraw and rejoin the queue together?

**A.** I haven't thought about removing or renaming a guest. Your call. Adding one is a second `POST /trips/{id}/signup` with `guest_name`. If the trip is full, that's refused with a plain message and their booking stays as it was, because a guest never waits alone.

**Q45.** If another place opens during the late acceptance window, should everyone still waiting receive another invitation, even if they received one earlier?

**A.** Yes. Every place freed in that window goes out to everyone still waiting, and the first to accept gets it, whether or not they had an earlier email.

**Q46.** When all available places from a late offer have been claimed, should the remaining recipients receive an email telling them the offer is no longer available?

**A.** Yes. As soon as the place is taken, everyone else who was sent the offer gets an email saying it has gone.

**Q47.** When association login arrives, will everyone switch together, or must email-link login remain available for some members during a transition?

**A.** I haven't thought about that. Your call.

**Q48.** Will the national association verify that members control the email address it supplies, and will that address match the one on the club's membership list?

**A.** I haven't thought about that. Your call.

**Q49.** For AUTH=header, will a trusted sign-in gateway remove any caller-supplied X-Member-Email header and prevent callers from reaching the backend around that gateway?

**A.** I haven't thought about that. Your call.

**Q50.** Should every signup send an email confirming whether the member has a place or is waiting?

**A.** I haven't thought about that. Your call.

**Q51.** Should every withdrawal send the member an email confirmation, including withdrawals they make themselves?

**A.** When an organiser drops a member out for them, the member is emailed. I haven't thought about members who drop out themselves. Your call.

**Q52.** Which trip edits should trigger an email to confirmed and waiting members: title, start time, capacity, or trip contacts?

**A.** I haven't thought about which edits should email everyone. Your call. If raising the places moves people up from the waiting list, those people get the normal email that they have a place.

**Q53.** Should members receive an email whenever their waiting-list position changes, or only when they join the queue, receive an offer, or get a place?

**A.** Getting a place definitely sends an email. I haven't thought about emails for position changes. Your call.

**Q54.** If sending a booking notification fails, should the booking change still stand while the service retries the email? And if a mail provider stops responding and we cannot tell whether an email was sent, is a possible duplicate preferable to risking a missed notification?

**A.** Yes, the booking change stands. A sign-up mustn't be lost because the mail is down. I hadn't pictured the service retrying, though. The failed mail is kept, and organisers can list failures at `GET /mail/failures`. I haven't thought about duplicates versus missed mail. Your call.

**Q55.** When the club changes reminder settings or late_window_hours, should the new rules apply to existing trips or only to trips created afterwards?

**A.** I haven't thought about that. Your call.
