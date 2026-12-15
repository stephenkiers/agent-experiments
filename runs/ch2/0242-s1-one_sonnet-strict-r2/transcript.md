# Questions put to the client, and the client's answers

**Q1.** When a trip's places are reduced below the number already going (PATCH places), should the extra people at the end be bumped to the waiting list (and emailed), or should the change be refused?

**A.** Neither. Nobody is removed. The trip just sits over-full, takes no more sign-ups, and the organiser sorts it out, because the tool doesn't throw anyone off a trip by itself.

**Q2.** When a trip's places are increased, or someone drops out, should waiting people be promoted automatically in order (with an email), or should an organiser confirm promotions?

**A.** Automatically, in order, with an email to the person who gets the place. It's fair, and it's no work for the organiser.

**Q3.** How long before a trip starts should the reminder email be sent (e.g. 24 hours), and should it go only to those going, not those waiting?

**A.** Two days before, at 09:00 club time, and only to people with a place. Two days leaves time to fill a freed place. Put the numbers in the config as `reminder_days` and `reminder_hour`.

**Q4.** If the trip's start time is changed via PATCH, should the reminder be rescheduled and everyone going/waiting be emailed about the change?

**A.** I haven't thought about that. Your call.

**Q5.** When a trip is cancelled, should everyone going or waiting get a cancellation email, and should signup/dropout on it be refused?

**A.** Yes, everyone signed up or waiting gets an email, and the trip stays in the list marked `cancelled: true` so nobody has to phone to find out. I haven't thought about refusing sign-up or drop-out on it. Your call.

**Q6.** How long should a login link stay valid, and should it be single-use?

**A.** Seven days, and it can be used more than once. Members open mail days late and click twice, and there's nothing here worth stealing.

**Q7.** How long should a session stay valid before the member must log in again?

**A.** Ninety days. I don't want them logging in again every week.

**Q8.** Should POST /login/request for an unknown email still return 200 (without sending mail) to avoid revealing who is a member?

**A.** Yes. The reply has to be exactly the same whether or not the address belongs to a member, otherwise anyone can find out who's in the club.

**Q9.** When an organiser deletes a member, should their trip places be released (promoting waiters) and their sessions and login links revoked?

**A.** We don't delete them, we switch them off, because the club wants its trip history. They can't log in any more. Their places on future trips are freed and passed on to whoever is waiting, and past trips still show them.

**Q10.** Can organisers create other organisers via POST /members with organiser: true, and can an organiser delete themselves or the last organiser?

**A.** I haven't thought about that. Your call.

**Q11.** Should members be able to sign up for trips that have already started or been cancelled, or is that refused?

**A.** Once a trip has started, nobody can sign up for it. I haven't thought about cancelled trips. Your call.

**Q12.** If a member signs up twice for the same trip (going or waiting), should it be refused with an error or return their current status idempotently?

**A.** Return their current status with a 200: the same place, or the same waiting position. They click twice, and an error makes them phone.

**Q13.** Should dropout by someone not signed up be refused (4xx) or succeed quietly?

**A.** Succeed quietly and return where they stand. An error just makes them phone the organiser.

**Q14.** Should places and starts_at be validated (places a positive integer, starts_at in the future), and may a trip be created with places of 0?

**A.** I haven't thought about that. Your call.

**Q15.** Should GET /trips list cancelled and past trips, or hide them from members?

**A.** Past trips are left out unless someone asks for them. A cancelled trip stays in the list marked cancelled, because a trip that vanishes makes people phone.

**Q16.** Should places_taken count only people going (not waiting)?

**A.** Yes, only places actually held. A member bringing a guest counts as two in `places_taken`.

**Q17.** Should members who are not organisers see going/waiting lists at all, or only their own status on the trip?

**A.** A member sees their own status under `me`, with their position if they're waiting, and never the waiting list or how long it is. If they have a place they also see who else is going, as first name and initial, like "Mary O.". Phone numbers must not get around.

**Q18.** Is member email required to be unique (case-insensitively), and should duplicates be refused with 409?

**A.** Yes, everyone has their own address, compared ignoring case and spaces, and a second member with the same address is refused with a plain message. The status code is your call.

**Q19.** Should a member whose waiting-list position changes (someone ahead of them dropped) get an email, or only when they get a place?

**A.** I haven't thought about that. Your call.

**Q20.** Should a dropout email confirm to the member who dropped out, and should organisers get any notices (e.g. when a trip fills)?

**A.** I haven't thought about that. Your call.

**Q21.** Should data persist across restarts (files under DATA_DIR) so reminders already sent are not repeated?

**A.** Yes. A sign-up that was confirmed must still be there after the server is killed, and each reminder goes out exactly once, restart or not. How you store it is up to you.

**Q22.** What is 'club time' (which timezone, e.g. Europe/London with daylight saving) for the 09:00 reminder, and should trip times shown to members use it too?

**A.** Club time is the club's own time zone, set once in `config.json` as `timezone` with an IANA name, `Europe/London` if it's absent, so yes, with daylight saving. Use it for every time we show or send, written as 24-hour HH:MM. Everyone is in one place, so 9:00 has to mean 9:00.

**Q23.** Guests: how does a member bring a guest (e.g. a `guests` field on signup, max 1?), and if a member with a guest only fits one place, should they be refused, waitlisted, or take one place without the guest?

**A.** One guest per trip, named, and the guest takes a place. Send it as `guest_name` on the sign-up, not a count, and a second guest is refused, because more than one crowds members out. As for a pair turning up when only one place is left, I haven't thought about that. Your call.

**Q24.** Should a waiting person be skipped when the freed places are fewer than their party size (e.g. a member plus guest needs 2 but only 1 is free), or should the queue block until 2 are free?

**A.** Skip them for that place. The pair stays first in line and moves up only when two places are free, and someone behind them who needs one place gets it. An empty seat is worse than a skipped turn.

**Q25.** If a trip's start time is changed, may I decide myself: reschedule the reminder, email everyone going and waiting, and if the new reminder time has already passed, send no reminder (OK)?

**A.** I haven't thought about that. Your call.

**Q26.** Can organisers sign members up or remove them from a trip on behalf of the member, or only manage trips and members?

**A.** Yes, an organiser can sign a member up or drop them out on their behalf, and the member is emailed. Put `member_id` in the body, plus `guest_name` if wanted. Some members phone rather than use it.

**Q27.** May I decide that cancelled trips refuse sign-up (4xx), dropout on them succeeds quietly, and that organisers can create other organisers but cannot deactivate themselves or the last active organiser?

**A.** Yes, I haven't thought about any of those. Your call.

**Q28.** Should 'past trips' for GET /trips be those whose start time has passed, with an optional query such as `?include_past=true` to show them (OK for me to choose that)?

**A.** Yes. Past trips are left out unless someone asks for them, and how they ask is your call.

**Q29.** Is a member's `me` status on a trip to be returned as `{"status": "going"|"waiting", "position": n}` or null when not signed up, and should the going names list use the key `going_names`?

**A.** Not quite. `me` is always there as `{"status": ...}`, with status `going`, `waiting`, `offered` or `none` rather than null, and `position` only when waiting. The names list is called `going`, a list of `{"name": "Mary O."}`, not `going_names`.

**Q30.** If a trip is created with a start time in the past or places that are not a whole number of at least 1, may I refuse it with a 400 (places of 0 refused)?

**A.** I haven't thought about that. Your call.

**Q31.** Should email addresses in outgoing mail and login be matched ignoring case and spaces, and may a deactivated member's address be reused for a new member (or must it stay blocked)?

**A.** Yes, compare addresses ignoring case and spaces, so a link request typed "Ann@x.com" works for ann@x.com. Whether a switched-off member's address can be reused, I haven't thought about that. Your call.
