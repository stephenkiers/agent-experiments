# Questions put to the client, and the client's answers

**Q1.** When a place frees up and people are waiting, should the first in line get it automatically (and be emailed) or be offered it with a time limit to accept, and should automatic moves stop at some point before the trip so nobody gets a place too late to use it?

**A.** Automatically: the first person waiting is put on the trip and emailed, which is fair and gives the organiser no work. In the last 24 hours that stops. Everyone waiting is emailed and the first to accept gets it with `POST /trips/{id}/accept`, because someone moved up an hour before may never see it. The 24 is `late_window_hours` in the config.

**Q2.** How do people get accounts: do organisers add each member (with a bulk import of your existing 200?) or can people register themselves, should new members get a welcome email, and should a login request from an unknown address send nothing while showing the same reply as for a known one?

**A.** Organisers add each member with `POST /members`, and nobody registers themselves, because open sign-up invites strangers on to trips. I haven't thought about a bulk import or a welcome email. Your call. Yes, an unknown address gets nothing sent, and the reply is the same as for a member, otherwise anyone can find out who is in the club.

**Q3.** Do any members share an email address (couples, for example) or have none at all, and if so how should they log in and sign up?

**A.** Every member has their own address. Addresses are compared ignoring case and spaces, and a second member with the same address is refused. As for members with no email at all, I haven't thought about that. Your call.

**Q4.** Is there a cut-off for dropping out (say 48 hours before the start), what happens to someone who tries after it (refused, or allowed but flagged to the organiser), and can people still leave or join the waiting list after the cut-off or after sign-ups close?

**A.** I haven't thought about a drop-out cut-off before the start. Your call. Nobody can sign up after the trip has started, and that includes the waiting list.

**Q5.** Do sign-ups open as soon as a trip is created, or at a date and time the organiser sets so everyone has a fair chance?

**A.** I haven't thought about that. Your call.

**Q6.** Is it strictly first come, first served, or should some people get priority or need to be eligible, such as newer members, those who missed out last time, the trip leader or people with a certain fitness level?

**A.** Strictly first come, first served, and a member can see where they stand. No priority.

**Q7.** Do any trips involve a fee or deposit, and if so must the service record who has paid, and does payment affect who holds a place or what happens when someone drops out?

**A.** I haven't thought about that. Your call.

**Q8.** What time zone is the club in, so that emails and any time-of-day rules use local time, including across daylight saving changes?

**A.** Every time is in the club's own zone, set once in `timezone` in `config.json`, which is `Europe/London` if you don't set it. That applies to what is sent and what is shown, and it follows daylight saving, because everyone is in one place and 9:00 must mean 9:00.

**Q9.** Besides title, start time and places, what must members know about a trip (meeting point, description, difficulty, length, cost, what to bring, leader's name and phone, how to drop out), and which of these belong in reminder and change emails?

**A.** The reminder must say how to drop out. I haven't thought about the rest. Your call.

**Q10.** Can every organiser edit, cancel and see names and phone numbers for every trip at any time, or should this be limited to the trip's creator or leader (and, for phone numbers, only until the trip is over)?

**A.** Any organiser can do anything on any trip, including seeing phone numbers. There are six of us and anyone might be the one taking the phone call. I haven't thought about hiding phone numbers once a trip is over. Your call.

**Q11.** If someone drops out and later signs up again for a full trip, do they go to the back of the queue like anyone else, or is there any priority or restriction?

**A.** They go to the back like anyone else.

**Q12.** If an organiser adds places to a full trip, or removes someone from it, should waiting members be moved up automatically in order, as after a drop-out?

**A.** Yes. If places are added, waiting people move up by the normal rules and are emailed. If an organiser drops someone out, that frees a place and it goes on in the same way.

**Q13.** Should members get a confirmation email for their own actions (signing up, joining the waiting list, dropping out), or only for changes made by others or by the system?

**A.** When an organiser acts on a member's behalf, the member is emailed. For a member's own actions I haven't thought about it. Your call.

**Q14.** Can organisers add or remove a member on a trip, for example on request by phone or in person, including adding someone beyond the limit?

**A.** Yes, an organiser can sign a member up or drop them out on their behalf by sending `member_id`, and the member is emailed, because some members phone. As for adding someone beyond the limit, I haven't thought about that. Your call.

**Q15.** Which changes to a trip (date or time, title, number of places, cancellation) should email people, including the waiting list, and if the date moves should people keep their places and get a fresh reminder?

**A.** A cancellation emails everyone signed up or waiting, and the trip stays in the list marked `cancelled: true`, because a trip that vanishes makes people phone. I haven't thought about the other changes. Your call.

**Q16.** If an organiser reduces the places below the number already going, should the latest sign-ups move to the front of the waiting list, should everyone keep their place, or should the change be refused?

**A.** Everyone keeps their place, because the tool doesn't throw anyone off a trip by itself. The trip is over-full, takes no more sign-ups, and the organiser sorts it out.

**Q17.** When do sign-ups close: at the trip's start, some time before, or on a date the organiser sets?

**A.** At the trip's start. Nobody can sign up once it has started.

**Q18.** How long before a trip should the reminder go out, should it be just one, should the waiting list get it too, and should someone given a place after that time get it straight away?

**A.** One reminder, 2 days before at 09:00 club time, only to people with a place, and it says how to drop out. Two days leaves time to fill a freed place before the 24-hour rule starts. The days and hour are `reminder_days` and `reminder_hour` in the config. Someone given a place after that time gets it straight away, once.

**Q19.** Can organisers give or take away the organiser role, and should the last remaining organiser be protected from being removed or demoted?

**A.** I haven't thought about that. Your call.

**Q20.** Who can change a member's name, phone number or email address: the member, an organiser, or both?

**A.** I haven't thought about that. Your call.

**Q21.** Should members see the names of who else is going or waiting, or only the numbers plus their own status and waiting position?

**A.** A member with a place sees the others going as first name and initial, like "Mary O.", in the `going` list. A member without a place sees only how many are going. Nobody but organisers sees who is waiting or how many, and a member gets only their own state and position in `me`. Phone numbers must not get around.

**Q22.** Can members bring guests, or is it strictly one place per member?

**A.** One guest per trip, named in `guest_name`, and the guest takes a place. Partners come along, and more than one would crowd members out.

**Q23.** When someone leaves the club or asks for erasure, what personal details must be deleted (including from past trips), and how long may records be kept?

**A.** Someone who leaves the club is switched off, not deleted, and past trips still show them, because the club wants its trip history. I haven't thought about erasure requests or how long records are kept. Your call.

**Q24.** When a member is removed, should they be dropped from upcoming trips (with waiting people moved up) and emailed, and can they later be re-added with the same email and past history?

**A.** Yes, their places on future trips are freed and passed on to the people waiting by the normal rules. The removed member gets no mail. I haven't thought about re-adding them later. Your call.

**Q25.** Do organisers need to send their own message or reason to everyone on a trip (and perhaps the waiting list), such as a weather warning, new meeting point or why it was cancelled?

**A.** I haven't thought about that. Your call.

**Q26.** Can a cancelled trip be reinstated with its previous sign-ups and waiting list, or would you just create a new one?

**A.** I haven't thought about that. Your call.

**Q27.** Do organisers need safety information such as an emergency contact or medical notes, and if so who may see it?

**A.** I haven't thought about that. Your call.

**Q28.** Are there any trips lasting more than a day, so that a trip needs an end date as well as a start time?

**A.** I haven't thought about that. Your call.

**Q29.** Should organisers be emailed about events such as a late drop-out or a trip filling up, and if so which organisers?

**A.** I haven't thought about that. Your call.

**Q30.** Should all members be emailed when a new trip is posted or sign-ups open?

**A.** I haven't thought about that. Your call.

**Q31.** Can a member hold places on trips that overlap or fall on the same day, and is there a limit on how many upcoming trips one person can sign up to?

**A.** I haven't thought about that. Your call.

**Q32.** Do organisers who go on a trip take up one of the limited places like anyone else?

**A.** I haven't thought about that. Your call.

**Q33.** Should people still waiting when sign-ups close or the trip is about to start be told they didn't get a place, and should they be emailed when their queue position changes?

**A.** I haven't thought about that. Your call.

**Q34.** Do you need to record who actually turned up, and should no-shows or repeated late drop-outs have any consequence?

**A.** I haven't thought about that. Your call.

**Q35.** Do organisers need a history of who signed up, dropped out or was moved up and when, to settle disputes?

**A.** Yes, for anything an organiser does for someone else or to a trip. It's recorded with who did it and when, and organisers read it at `GET /log`. When a member says "I never dropped out", someone has to be able to check.

**Q36.** How long should an emailed login link stay valid, should it work only once, and how long should a member stay logged in before needing a new one?

**A.** A link works for 7 days and can be used more than once, and staying logged in lasts 90 days. Members open mail days late and click twice, and nothing here is worth stealing.

**Q37.** Should organisers be able to create or edit trips dated in the past, or change or cancel a trip after it has started, or should that be refused?

**A.** I haven't thought about that. Your call.

**Q38.** Should cancelled and past trips still appear in the trip list, or only upcoming ones?

**A.** Past trips are left out unless asked for, and trips are listed soonest first. A cancelled trip stays in the list marked `cancelled: true`.

**Q39.** Is there a minimum number of walkers for a trip, and if it isn't met should organisers just be warned or should something happen automatically?

**A.** I haven't thought about that. Your call.

**Q40.** Do members have to renew their membership, and should anyone lapsed or suspended be blocked from signing up without being removed?

**A.** I haven't thought about that. Your call.

**Q41.** When a member with a guest needs two places (at sign-up, or when first on the waiting list) and only one is free, should they both wait while the next person who fits takes it, should everyone behind them wait until two are free, or can the member take the place without the guest (and if so, does the guest wait or get dropped, and does the member choose)?

**A.** If one place frees and the first in line is a member with a guest, the next person who needs only one place gets it. The pair stays first in line until two places are free. An empty seat is worse than a skipped turn.

**Q42.** Can a member who is already going or waiting add, rename or remove their guest later (with `guest_name`), and if they add one when no place is free, does the member keep their own place or waiting spot, and what happens to the guest (including where in the queue they go)?

**A.** Adding a guest later is a second `POST /trips/{id}/signup` with `guest_name`. If the trip is full, it's refused with a plain message and their booking stays exactly as it was, because a guest never waits alone. I haven't thought about renaming or removing a guest. Your call.

**Q43.** In the last 24 hours, or whenever people are still waiting, if a place is free but not yet accepted, can a member who isn't on the waiting list sign up and take it, or is it held for those waiting until the trip starts?

**A.** It's held for the people it was offered to. In the last 24 hours the offer stays open until the trip starts, and nobody else can take a place while an offer on it is being held.

**Q44.** If an organiser signs a member up for a trip that is full or already has people waiting, should that member join the back of the queue like anyone else, or can the organiser put them straight on?

**A.** An organiser's sign-up with `member_id` works like the member doing it themselves, so on a full trip they join the waiting list. I haven't thought about letting an organiser put someone straight on. Your call.

**Q45.** Who should see guest names: only organisers, or also other members with a place, and if members can, how should guests appear in the `going` list (first name and initial like members, or just "Mary O. + guest")?

**A.** Organisers see the guest, as `guest_name` on the entry in their `going` and `waiting` lists. I haven't thought about whether other members see guests or how. Your call.

**Q46.** What exact shape should `me` and the members' view of `going` have in replies (for example `"me": {"status": "waiting", "position": 2}` and `"going": [{"name": "Mary O."}]`), and what should they show for someone not signed up or for a guest?

**A.** Yes, those shapes. For a member, `me` is `{"status": "going" | "waiting" | "offered" | "none"}`, with `position` only when waiting, and someone not signed up gets `"none"`. Only a member with a place also gets `going` as a list of `{"name": "Mary O."}`. How a guest appears there I haven't thought about. Your call.

**Q47.** Should API times such as `starts_at` be given in club local time with its offset (for example `2027-05-01T09:00:00+01:00`) or in UTC as the tests send them, leaving local time to the screens and emails?

**A.** Everything a member is sent or shown is in the club's own time zone, because 9:00 must mean 9:00, and times in mail are 24-hour `HH:MM`. The format of the times in the API itself I haven't thought about. Your call.

**Q48.** Where should `config.json` live: next to `server.py` in the repository, or inside `DATA_DIR`?

**A.** Inside `DATA_DIR`, as `DATA_DIR/config.json`. Those values will be argued about at committee, so they belong with the club's data, not the code.
