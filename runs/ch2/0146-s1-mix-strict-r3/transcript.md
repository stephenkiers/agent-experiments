# Questions put to the client, and the client's answers

**Q1.** May only members already added by an organiser log in, or should requesting a login link create a new membership?

**A.** Only people an organiser has added can log in or sign up. Nobody registers themselves, because the club knows its members and open sign-up invites strangers on to trips.

**Q2.** When a place frees up on a full trip, should the first person on the waiting list get it automatically, or be offered it and have to confirm (and if so, how long do they have before it passes to the next person)?

**A.** It goes automatically to the first person waiting, and they're emailed. That's fair and it's no work for the organiser.

**Q3.** What are the deadlines for signing up and for dropping out, is there a point before a trip after which waiting-list people are no longer moved up automatically, and should sign-ups and dropouts be refused once a trip has started?

**A.** Nobody can sign up once a trip has started. Dropping out after the start is refused too, with a plain message saying the trip has started, and they stay listed as going. In the last 24 hours (`late_window_hours` in the config) a freed place isn't given automatically: everyone waiting is emailed and the first to accept with `POST /trips/{id}/accept` gets it, because someone moved up an hour before may never see the email.

**Q4.** Should the waiting list always work in sign-up order, so that someone who drops out and later signs up again goes to the back of the queue?

**A.** Yes, it's sign-up order. Someone who drops off the waiting list and signs up again goes to the back.

**Q5.** If an organiser reduces places below the number already going, should the change be refused, should the last to sign up be moved to the front of the waiting list, or should everyone keep their place?

**A.** Everyone keeps their place. The trip is over-full and takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q6.** If an organiser increases places, should waiting people be moved up automatically and emailed?

**A.** Yes. Waiting people move up by the normal rules and get an email.

**Q7.** Which changes to a trip should email people (date or time, title, number of places, cancellation), and should those emails go to people going, people waiting, or both?

**A.** A cancelled trip stays in the list marked `cancelled: true`, and everyone signed up or waiting is emailed, because a trip that vanishes makes people phone. I haven't thought about the other changes. Your call.

**Q8.** If an organiser moves a trip to a new date or time, should everyone keep their place or waiting position, and should a new reminder be sent even if one has already gone out?

**A.** I haven't thought about that. Your call.

**Q9.** How long before a trip should the reminder go out, and should it go only to those with a place or to the waiting list too?

**A.** One reminder, two days before at 09:00 club time, only to people with a place, and it says how to drop out. Two days gives time to fill a freed place before the last-24-hours rule kicks in. The days and hour are `reminder_days` and `reminder_hour` in the config.

**Q10.** Should members get a confirmation email for their own actions (getting a place, joining the waiting list, dropping out), or only for changes they didn't cause, such as being moved up?

**A.** I haven't thought about that. Your call.

**Q11.** When an organiser removes a member, what should happen to their places and waiting-list entries on future trips (including moving waiting people up), and should they or anyone else be emailed?

**A.** Their places on future trips are freed and passed on to whoever is waiting by the normal rules, with the usual emails. The removed member gets no mail.

**Q12.** Should removing a member immediately invalidate all their login links and sessions?

**A.** Yes, a removed member can't log in any more.

**Q13.** When a member is removed, should their history on past trips and other information be kept, or should their personal details be erased entirely?

**A.** They're switched off, not deleted. Past trips still show them, because the club wants its trip history.

**Q14.** Should ordinary members be able to see who else is going on a trip (names only, or nothing), given that phone numbers are personal?

**A.** A member who has a place sees the others going as first name and initial, like "Mary O.", in a `going` list. A member without a place sees only how many are going. Phone numbers and full names are for organisers only, because phone numbers mustn't get around.

**Q15.** Should members be able to see their own status on each trip (going, or waiting and their position)?

**A.** Yes. Reading a trip, a member gets `me` with their status (going, waiting, offered or none) and their `position` when waiting. They aren't shown how long the waiting list is or who's on it. Organisers see all of it.

**Q16.** Can organisers sign members up or remove them from a trip on their behalf, for example for someone without easy email access?

**A.** Yes, an organiser can sign a member up or drop them out by putting `member_id` in the body, and the member is emailed. Some members phone. A member can't do that for someone else.

**Q17.** Should organisers be able to edit a member's details or make another member an organiser (including when first adding them), and can members update their own name, phone or email?

**A.** I haven't thought about that. Your call.

**Q18.** Should the service prevent deletion of the last organiser account?

**A.** I haven't thought about that. Your call.

**Q19.** How long should an emailed login link remain valid, and should it work only once?

**A.** Seven days, and it can be used more than once. Members open mail days late and click twice, and nothing here is worth stealing.

**Q20.** How long should a member stay logged in before needing a new link?

**A.** Ninety days.

**Q21.** Should requesting a new login link invalidate earlier unused links?

**A.** I haven't thought about that. Your call.

**Q22.** Do you need a way to import your existing 200 members in bulk, or will organisers add them one at a time?

**A.** I haven't thought about that. Your call.

**Q23.** Do trips need any other details, such as meeting point, description, difficulty or cost?

**A.** I haven't thought about that. Your call.

**Q24.** Do you take payment for any trips, and if so does the service need to record who has paid?

**A.** I haven't thought about that. Your call.

**Q25.** Can members bring guests, or is it strictly one place per member?

**A.** A member may bring one guest per trip. The guest is named with `guest_name` and takes a place, so that booking counts as 2 in `places_taken`. Partners come along, and more than one guest would crowd members out.

**Q26.** Can organisers go on trips themselves, and if so do they take up one of the places like any other member?

**A.** I haven't thought about that. Your call.

**Q27.** Should past and cancelled trips remain visible to members (with cancelled ones marked as such), and can a cancelled trip ever be reinstated?

**A.** Past trips are left out of the list unless asked for. Cancelled trips stay in the list marked `cancelled: true`, because a trip that vanishes makes people phone. I haven't thought about bringing a cancelled trip back. Your call.

**Q28.** If someone signs up or gets a place after the reminder time has passed, should they get a reminder straight away as well as their place confirmation?

**A.** Yes, they get the reminder straight away, one time.

**Q29.** If the service was offline when a reminder was due, should it send that reminder when it restarts, provided the trip has not started?

**A.** Yes. Each reminder is sent exactly once, restart or not.

**Q30.** What time zone and wording should dates in emails use, for example UK local time?

**A.** Everything is in the club's own time zone, set once as `timezone` in the config, `Europe/London` if it's not set. Times are written as 24-hour `HH:MM`. Everyone is in one place, so "9:00" must mean 9:00.

**Q31.** If accepting a waiting-list offer is required, may we add an API endpoint for acceptance beyond those in the contract?

**A.** Yes. Make it `POST /trips/{id}/accept` with `{}`, answering 200 with `{"status": "going"}`.

**Q32.** Can a member be signed up for two trips on the same day or at overlapping times, or should that be blocked?

**A.** I haven't thought about that. Your call.

**Q33.** Is there any limit on how many trips or waiting lists a member can be on at once?

**A.** I haven't thought about that. Your call.

**Q34.** Is there any penalty or priority rule, for example for late dropouts, no-shows, or people who missed out on the last trip?

**A.** No. It's first come, first served.

**Q35.** Do sign-ups for a trip open immediately when it is created, or should organisers be able to set an opening date?

**A.** I haven't thought about that. Your call.

**Q36.** Should all members be emailed when a new trip is posted?

**A.** I haven't thought about that. Your call.

**Q37.** Should organisers be emailed about anything, for example a late dropout or a trip becoming full?

**A.** I haven't thought about that. Your call.

**Q38.** Should waiting members receive an email whenever their queue position changes?

**A.** I haven't thought about that. Your call.

**Q39.** Can a removed member be added again later with the same email address, and if so should they be treated as new?

**A.** I haven't thought about that. Your call.

**Q40.** Do organisers need a record of who did what and when (for example, when someone dropped out), to settle disputes?

**A.** Yes. Anything an organiser does for someone else, or to a trip, is recorded with who did it and when, and organisers can read it at `GET /log`. When a member says "I never dropped out", someone has to be able to check.

**Q41.** If a member with a guest (2 places) is first on the waiting list and only 1 place frees up, should it go to the next booking that fits, be held empty until 2 are free, or be offered to the member to take first (going without the guest, or leaving the guest waiting)?

**A.** It goes to the next booking that fits, so a single behind them gets it and the pair stays first in line. An empty seat is worse than a skipped turn. If only member-plus-guest bookings are waiting, the place is offered to them one at a time in order. Each has `claim_hours` (24 unless changed) to take it, and they can go without the guest.

**Q42.** If someone signs up with a guest when only 1 place is left, should both go on the waiting list, or should the member get the place without the guest (or should the request be refused)?

**A.** I haven't thought about that. Your call.

**Q43.** In the last 24 hours, while a freed place is on offer to the waiting list, can someone not on the list take it by signing up, or is it reserved for those it was offered to until the trip starts?

**A.** I haven't thought about that. Your call.

**Q44.** Should an unaccepted last-24-hours offer stay open to everyone waiting (including later joiners) until someone accepts or the trip starts, including when places were already free as that period began or an earlier waiter couldn't use them, or should it expire sooner?

**A.** The offer stays open until the trip starts. If the place is still empty `empty_place_alert_hours` before the start (6 unless changed), the trip's organisers are emailed so a person can sort it. I haven't thought about the other parts. Your call.

**Q45.** If an organiser reduces capacity after offers have been sent, should offers that can no longer be honoured be withdrawn with an email?

**A.** I haven't thought about that. Your call.

**Q46.** When several waiting members receive an offer and someone else takes the last available place, should the others return to ordinary waiting status and receive an email?

**A.** As soon as the place is taken, everyone else who was sent the offer is emailed that it has gone. If one of them tries to accept after that, they're told plainly the place has gone.

**Q47.** Can a member who has already signed up add, remove or rename a guest without losing their place or queue position, and if so, by what request (for example, calling signup again with or without `guest_name`)?

**A.** Adding a guest later is just a second `POST /trips/{id}/signup` with `guest_name`. I haven't thought about removing or renaming a guest. Your call.

**Q48.** How should guests appear in the `going` list or trip roster, both for organisers (e.g. a `guest_name` on the member's entry) and for other members, including those with a place (e.g. an abbreviated name such as "Sam T.", or not named at all)?

**A.** For organisers, the member's entry in the `going` and `waiting` lists carries `guest_name`. I haven't thought about how guests show to other members. Your call.

**Q49.** Should `GET /log` also record members' own sign-ups, dropouts and accepts (not just organisers' actions), so that "I never dropped out" can be checked either way?

**A.** What I need recorded is what an organiser does for someone else or to a trip. I haven't thought about members' own actions. Your call.

**Q50.** Where should the config settings (`late_window_hours`, `reminder_days`, `reminder_hour`, `timezone`) live, for example a `config.json` in the repository root or in `DATA_DIR`, and do you or your screen builder already expect a particular file name?

**A.** In `DATA_DIR/config.json`, with every key optional, read at start. The numbers will be argued about at the next committee meeting, so they mustn't be in the code.

**Q51.** Does whoever is building the screens (or testing) expect a particular shape for `GET /log` entries, and if so, what field names?

**A.** Yes: `GET /log` returns `{"log": [...]}`, and each entry has `at`, `by`, `action`, `member` and `trip_id`. `by` and `member` are email addresses.

**Q52.** How should a request ask for past trips to be included in `GET /trips`, for example `?past=true`, or is that the developer's choice?

**A.** That's up to you.
