# Questions put to the client, and the client's answers

**Q1.** When a place frees up on a full trip, should the first person waiting get it automatically (and be emailed), or be offered it and have to accept within a time limit?

**A.** They get it automatically and are emailed. It's fair and it's no work for the organiser.

**Q2.** Is there a cutoff before a trip after which members can't drop out or sign up, or after which the waiting list no longer moves people up? If so, how long before, and what should happen to late dropouts?

**A.** There's no cutoff for dropping out before the start, and nobody can sign up once a trip has started. In the last 24 hours a freed place isn't handed out automatically. Everyone waiting is emailed and the first to accept with `POST /trips/{id}/accept` gets it, because someone moved up an hour before may never see the email. Put the hours in the config as `late_window_hours`.

**Q3.** When should the reminder go out (for example, 24 or 48 hours before the start), and should it go only to people with a place or also to those waiting?

**A.** Two days before, at 09:00 club time, and only to people with a place. It should say how to drop out. That leaves time to fill a freed place before the 24-hour rule starts. The config keys are `reminder_days` and `reminder_hour`.

**Q4.** If someone gets a place after the reminder time has passed (a late signup or a move up from the waiting list), should they still get a reminder straight away?

**A.** Yes, send it straight away, once.

**Q5.** If an organiser reduces the number of places below the number already going, what should happen: refuse the change, move the latest signups to the front of the waiting list, or leave everyone going and just stop new signups?

**A.** Leave everyone going. The trip is over-full and takes no more sign-ups until it's back under the limit, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q6.** If a trip's date or time changes, what should happen besides emailing people: does everyone keep their place, and should a new reminder be sent even if one already went out?

**A.** I haven't thought about that. Your call.

**Q7.** Which changes should trigger an email? For example, do title-only or places-only changes matter, and should members get a confirmation for their own signup or dropout?

**A.** I haven't thought about which trip edits should send mail, or about confirmations for their own sign-up or drop-out. Your call.

**Q8.** Should organisers be emailed about anything, such as a late dropout or a trip filling up?

**A.** I haven't thought about that. Your call.

**Q9.** Can organisers add or remove people on a trip themselves (for members who phone in), including moving someone up the waiting list or going over the limit?

**A.** Yes, an organiser can sign a member up or drop them out on their behalf by passing `member_id`, and the member is emailed. Some members phone. I haven't thought about moving someone up the waiting list or going over the limit. Your call.

**Q10.** When a member is removed from the club, should they be taken off all future trips with waiting people moved up, and should any record of them be kept on past trips?

**A.** Switch them off, don't delete them. Their places on future trips are freed and go to whoever's waiting by the normal rules, and past trips still show them. The club wants its trip history.

**Q11.** Can a removed member be added again later with the same email, and should their old history come back?

**A.** I haven't thought about that. Your call.

**Q12.** Should members be able to see who else is going or waiting on a trip (names only, say), or only organisers? Phone numbers will be shown only to organisers.

**A.** A member with a place sees the others going as first name and initial, like "Mary O.", in a `going` list. A member without a place only sees how many are going. Nobody but organisers sees who's waiting. Phone numbers must not get around.

**Q13.** Should members be able to see their own status on each trip (going, or waiting and their position) in the trip list?

**A.** Yes, when they open a trip. Give it a `me` field with status going, waiting, offered or none, and `position` when waiting. They aren't shown how long the waiting list is or who's on it.

**Q14.** Should the trip list include past and cancelled trips, or only upcoming ones?

**A.** Upcoming trips, soonest first, with past ones left out unless asked for. Cancelled trips stay in the list marked `cancelled: true`, because a trip that vanishes makes people phone.

**Q15.** How long should an emailed login link stay valid, and should it work only once?

**A.** Seven days, and it can be used more than once. Members open mail days late and click twice, and nothing here is worth stealing.

**Q16.** How long should a member stay logged in before needing a new link (for example, 30 days)?

**A.** Ninety days.

**Q17.** Can organisers make other members organisers or change members' details (email, name, phone) after adding them?

**A.** I haven't thought about that. Your call.

**Q18.** Are there limits on how many trips a member can be signed up to, or rules such as no overlapping trips or priority for people who missed out before?

**A.** I haven't thought about that. Your call.

**Q19.** Do you need signups to open at a set date and time, rather than as soon as the trip is created?

**A.** I haven't thought about that. Your call.

**Q20.** Can a member bring a guest or sign up someone else, such as a partner, or is it strictly one place per member?

**A.** One guest per trip, named, sent as `guest_name`, and the guest takes a place. Partners come along, and more than one crowds members out.

**Q21.** Should organisers be able to mark who actually turned up or see who dropped out, and do repeated late dropouts or no-shows have any consequence?

**A.** I haven't thought about that. Your call.

**Q22.** What time zone is the club in, so that times in emails read correctly to members?

**A.** Every time should be in the club's own zone, set once in the config as `timezone`, and Europe/London if it's not set. Everyone's in one place, so 9:00 must mean 9:00.

**Q23.** Do trips need any other details, such as meeting point, description, cost or leader, that should be stored and included in emails?

**A.** I haven't thought about that. Your call.

**Q24.** If a member with a guest needs two places and only one is free (at sign-up, or when they're first on the waiting list), should they both wait, should the member go alone with the guest waiting, or should the next person who fits jump ahead?

**A.** They both wait, and the next person who needs only one place goes ahead of them, while the pair keeps their spot at the front. An empty seat is worse than a skipped turn.

**Q25.** Can a member add or remove their guest after signing up (keeping their own place), and if adding a guest when the trip is full, what should happen to the guest?

**A.** Adding a guest is a second `POST /trips/{id}/signup` with `guest_name`. If the trip is full it's refused with a plain message and the booking stays as it was, because a guest never waits on their own. I haven't thought about removing a guest. Your call.

**Q26.** In the last 24 hours, while a freed place is on offer to the waiting list and nobody has accepted yet, can someone who isn't waiting take it by signing up, or is it reserved for those waiting?

**A.** I haven't thought about that. Your call.

**Q27.** Where should the config settings (`late_window_hours`, `reminder_days`, `reminder_hour`, `timezone`) live, for example a `config.json` in the data folder or next to `server.py`, or do you have a file format already in mind?

**A.** In `DATA_DIR/config.json`, with every key optional and read at start. The numbers will be argued about at the next committee meeting, so they can't live in the code.

**Q28.** Should guests' names appear to other members in the `going` list (in the same "Mary O." style), or only to organisers?

**A.** I haven't thought about that. Your call.
