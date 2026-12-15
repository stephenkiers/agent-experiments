# Questions put to the client, and the client's answers

**Q1.** When a member drops out of a full trip and people are waiting, should the first waiting person be promoted automatically (and emailed), or should an organiser decide?

**A.** Automatically. The freed place goes to the first person waiting and they get an email. It's fair, and it's no work for the organiser.

**Q2.** When an organiser increases a trip's places, should waiting people be promoted automatically in order, up to the new capacity, each with an email?

**A.** Yes. They move up by the normal rules, each with an email.

**Q3.** If an organiser reduces a trip's places below the number already going, should the change be refused, should everyone keep their place (no one bumped, just no new signups), or should the last sign-ups be moved to the waiting list (with an email)?

**A.** Everyone keeps their place. The trip is over-full, takes no more sign-ups, and the organiser sorts it out. The tool doesn't throw anyone off a trip by itself.

**Q4.** If a member signs up for a trip they are already going to or waiting for (or drops out when not signed up), should the server refuse with an error and change nothing, or just return their current status?

**A.** Just return their current status with a 200, the same as the first time, including waiting position if they're waiting. They click twice, and an error makes them phone.

**Q5.** Should signing up or dropping out be refused (4xx, nothing changed) for a trip that has already started, is in the past, or is cancelled?

**A.** Yes, nobody can sign up once a trip has started. Dropping out after the start is refused too, with a plain message that the trip has started, and they stay listed as going. For cancelled trips I haven't thought about that. Your call.

**Q6.** Can a trip be created with zero places or a start time in the past, and what limits (e.g. maximum) should apply to places?

**A.** I haven't thought about that. Your call.

**Q7.** When a trip is cancelled, should everyone going or waiting be emailed, should the trip stay visible in GET /trips marked as cancelled or disappear, and should its reminder be dropped?

**A.** Everyone signed up or waiting gets an email, and the trip stays in the list marked `cancelled: true`. A trip that vanishes makes people phone. Whether the reminder is dropped I haven't thought about. Your call.

**Q8.** If an organiser changes a trip's start time, should everyone going and waiting be emailed, and should the reminder move to the new time (with a fresh reminder if one was already sent)?

**A.** I haven't thought about that. Your call.

**Q9.** How long before a trip should the reminder go out (e.g. 24 or 48 hours), should it go only to people going or also to those waiting, and might lead times need to differ per trip or member?

**A.** One reminder, two days before at 09:00 club time, only to people with a place, and it says how to drop out. Two days gives time to fill a freed place before the last-24-hours rule starts. The days and hour are club settings in `config.json`, `reminder_days` and `reminder_hour`, not per trip or member.

**Q10.** If someone signs up late (inside the reminder window) or is promoted from the waiting list after the reminder time has passed, should they still get a reminder?

**A.** Yes. If they get a place after the reminder time has passed, the reminder goes to them at once, one time.

**Q11.** If the server was down when a reminder came due (or the clock jumps past several reminder times), should it send the missed reminders on restart as long as the trip hasn't started, and never send the same reminder twice?

**A.** Yes. Each reminder is sent exactly once, whatever the restarts or clock jumps.

**Q12.** How long should login links stay valid, should they be single-use, and how long should a session last before the member must log in again?

**A.** A link works for 7 days and can be used more than once, and staying logged in lasts 90 days. Members open mail days late and click twice, and nothing here is worth stealing.

**Q13.** Should POST /login/request return the same 200 reply for an email that isn't a member (sending nothing), so outsiders can't discover who is a member, rather than a 'not a member' error?

**A.** Yes, the same status and body whether or not the address belongs to a member. Otherwise anyone can find out who's in the club.

**Q14.** Should only people an organiser has added via POST /members be able to log in (no self-registration)?

**A.** Yes. Only people an organiser has added with `POST /members` can log in or sign up, and only organisers can add them. Open sign-up invites strangers on to trips.

**Q15.** Should an email address be unique across members, and should it be matched case-insensitively at login?

**A.** Yes. Every member has their own address, compared ignoring case and spaces, so a second member with the same address is refused and a login in a different case works.

**Q16.** Can an organiser make another member an organiser (or remove that status) after creation, can organisers delete other organisers or themselves, and should the last organiser be protected from removal?

**A.** I haven't thought about that. Your call.

**Q17.** When an organiser removes a member, should their sessions and login links stop working immediately, should they be taken off all upcoming trips (freeing places and promoting waiting people), and should the member be notified?

**A.** They're switched off, not deleted, so they can't log in. Their places on future trips are freed and passed on to whoever's waiting, past trips still show them, and the removed member gets no mail. The club wants its history and the places must go to others.

**Q18.** Can members see who else is going (names only), or only counts, with names and phones visible to organisers only?

**A.** A member who has a place sees the others going as first name and initial, like "Mary O.". A member without a place sees only how many are going. Full names and phone numbers are for organisers only, because phone numbers mustn't get around.

**Q19.** Should members see their own status on each trip (going, waiting with position, or not signed up) in GET /trips and GET /trips/{id}?

**A.** Yes, on `GET /trips/{id}` a member gets `me` with their `status`: going, waiting, offered or none, plus their `position` when waiting. They aren't shown how long the waiting list is or who's on it.

**Q20.** Which events should trigger an email beyond login and reminder (signup confirmed, moved to waiting, promoted, dropout, cancellation, time change, member removed), including confirmations of a member's own actions, and should any be configurable per member or trip?

**A.** The one that matters most: whoever gets a place off the waiting list is emailed straight away. Ask me about specifics.

**Q21.** Should a member whose waiting-list position improves (someone ahead dropped out) be emailed or told the new position, or only be notified when they actually get a place?

**A.** I haven't thought about that. Your call.

**Q22.** If someone drops out and then signs up again, should they go to the back of the waiting list/queue rather than regain their old spot?

**A.** Yes, they go to the back.

**Q23.** Should organisers be able to sign members up, remove them from a trip, or promote someone manually on the member's behalf (e.g. someone who phones in)?

**A.** Yes, an organiser can sign a member up or drop them out on their behalf by passing `member_id` (and `guest_name` if wanted), and the member is emailed. Some members phone. A manual promote I haven't thought about. Your call.

**Q24.** If the server restarts or crashes mid-run, must all trips, signups, waiting lists, sessions, login tokens and pending reminders survive exactly as they were (persisting to disk on every change)?

**A.** Yes. Anything that was confirmed must survive the server being killed. A lost sign-up strands someone. How you store it is up to you.

**Q25.** Is it fine to handle simultaneous signups strictly one at a time, so a trip can never be overbooked even under load?

**A.** How you do it is up to you. What matters is that two people asking for the last place get exactly one booking, never more bookings than places, and the waiting order follows arrival.

**Q26.** If an email file can't be written (disk full etc.), should the triggering change still go through with the email retried later, or should the whole change be refused?

**A.** The change still goes through. The failed mail is kept and organisers can list failures at `GET /mail/failures`. A sign-up mustn't be lost because the mail is down.

**Q27.** Should past and cancelled trips remain in GET /trips, be hidden after some time, and how long should their data be kept?

**A.** Past trips are left out of the list unless asked for, soonest first. Cancelled trips stay in the list marked cancelled. How long data is kept I haven't thought about. Your call.

**Q28.** Should members be able to view and edit their own details (name, phone, email), and should organisers be able to list all members (including emails)?

**A.** I haven't thought about that. Your call.

**Q29.** Is there a cap on how many trips a member can be signed up for, or a rule such as no overlapping trips, or is it simply one place per member per trip?

**A.** Simply one place per member per trip. No cap or overlap rule.

**Q30.** When a member is deleted, should their personal data and history (past signups, outbox emails) be erased entirely, or may some be kept for records?

**A.** Members aren't deleted, they're switched off. The club wants its trip history, so past trips still show them.

**Q31.** Should login requests be rate-limited per email and per client (e.g. at most 5 per hour) to prevent email flooding and token guessing?

**A.** At most 3 login links per email address per hour, counting addresses that aren't members too, and the reply stays the same. That stops someone filling a member's inbox. A per-client limit I haven't thought about. Your call.

**Q32.** Is it acceptable to store only hashes of login tokens and sessions, and keep member data in plain files under DATA_DIR with restrictive file permissions?

**A.** That's up to you.

**Q33.** Should actions (signups, deletions, trip changes) be logged with who did them for organisers to review, or should no audit trail be kept to minimise personal data?

**A.** Yes. Anything an organiser does for someone else, or to a trip, is recorded with who and when, and organisers can read it at `GET /log`. When a member says "I never dropped out", someone has to be able to check.

**Q34.** Should the server keep an operational log (emails sent, errors) in a file under DATA_DIR?

**A.** That's up to you.

**Q35.** Is there any limit on disk space for data and outbox over time, and should outbox files be kept forever?

**A.** I haven't thought about that. Your call.

**Q36.** Does the front-end developer need anything beyond the contract soon (members listing, 'my trips', editing own profile, trip descriptions/location) that the API should be shaped to grow towards?

**A.** Nothing comes to mind. Ask me about anything specific.

**Q37.** Are additional trip rules likely later (signup deadlines, level restrictions, guests, costs/payments, per-member limits) that I should leave room for?

**A.** Guests aren't for later, they're now: a member may bring one named guest per trip, who takes a place, sent as `guest_name` on sign-up. The rest I haven't thought about. Your call.

**Q38.** Should email wording be editable by organisers (templates stored as data/config), or is changing it in code acceptable?

**A.** The wording of every email lives in files under `templates/`, one per kind of mail, changeable without touching code. The secretary will want to reword them.

**Q39.** Will other notification channels (SMS, push, WhatsApp) be needed later, or is email the only one for the foreseeable future?

**A.** I haven't thought about that. Your call.

**Q40.** Will the service ever need to run on more than one server or move to a real database/mail server, or stay a single process with file storage?

**A.** The club will move to a mail service later, so how mail is sent must be swappable by a setting, `MAIL_SENDER`, naming a Python module with `send(message)`. The rest I haven't thought about. Your call.

**Q41.** How should a guest be handled? Is the guest tied to the member's place so both move together, or a separate named person? If a member signs up with a guest and only one place is free, should the pair wait together, or should the member go and the guest wait separately? Can a member add, change or remove a guest after signing up (for example by calling signup again with a guest_name), and can the guest drop out while the member keeps their place, or does dropping out always release both?

**A.** The guest is tied to the member as one booking: they take two places together, and the guest goes when the member drops out. They never hold a place on their own, so the pair waits together. Adding a guest later is a second `POST /trips/{id}/signup` with `guest_name`. Changing or removing a guest, or the guest dropping out alone, I haven't thought about. Your call.

**Q42.** When a place is freed and the first person waiting needs two places (member plus guest) but only one is free, should they keep their spot and wait for a second place (holding the place), or should the next person who needs only one place be promoted?

**A.** The single person behind them gets the place, and the pair stays first in line until two places are free. An empty seat is worse than a skipped turn.

**Q43.** What is the 'offered' status in me.status (your answer to Q19)? Promotion is automatic, so is there an offer/accept step I must build, or is it only ever going/waiting/none so I can leave 'offered' out?

**A.** There is an offer step. In the last 24 hours before a trip, a freed place isn't given automatically. Everyone waiting is emailed, and the first to accept gets it with `POST /trips/{id}/accept` and `{}`, which answers 200 `{"status": "going"}`. Someone moved up an hour before might never see it, and the seat would go empty.

**Q44.** What is the 'last-24-hours rule' you mentioned when explaining the two-day reminder? For example, is dropping out refused or treated differently within 24 hours of the start, and does it also affect sign-ups?

**A.** It isn't about refusing drop-outs. It's about how a freed place is given out. From 24 hours before the start, nobody is moved up automatically. Everyone waiting is emailed and the first to accept gets the place. The hours are `late_window_hours` in the config.

**Q45.** Besides the waiting-list promotion email, which events should send email: signup confirmed, moved to waiting list, own drop-out confirmed, trip cancelled, trip time changed, trip places changed, organiser acted on someone's behalf? Please reply with the list you want (I'll send none of the others), and say whether each kind needs its own template file and which placeholder syntax to use.

**A.** Trip cancelled: yes, to everyone going or waiting. Organiser acting on someone's behalf: yes, the member is emailed. Places raised: whoever moves up gets the usual email. Sign-up confirmed, moved to the waiting list and own drop-out confirmed I haven't thought about, so that's your call. Time changed I haven't thought about either. Each kind of mail gets its own file under `templates/`. The placeholder syntax is up to you.

**Q46.** What is 'club time' for the 09:00 reminder and for dates shown in emails? Is it a fixed timezone (for example Europe/London, with daylight saving), and should it be a timezone setting in config.json with a default?

**A.** Yes. It's the club's own time zone, set once and used in everything sent and shown, so 9:00 means 9:00. Put it in `config.json` as `timezone`, an IANA name, defaulting to `Europe/London`.

**Q47.** When an organiser signs up or drops out a member via member_id and the trip is full, should the member go on the waiting list like anyone else, or may the organiser override capacity? Should a regular member passing someone else's member_id be refused with 403?

**A.** Whether an organiser can go over capacity I haven't thought about. Your call. A regular member passing someone else's `member_id` is refused. Only organisers act on someone's behalf.

**Q48.** How should trips behave in different states? For a cancelled trip, may I refuse sign-ups and drop-outs, drop the pending reminder, and keep it in the list? Can an organiser change places or start time after a trip has started, or are past trips fully frozen (including organiser sign-ups)? If the start time changes after the reminder was sent, should going members get a fresh reminder (once) plus a change email? Should GET /trips support a past-trips filter, and what parameter name (for example ?include_past=true)?

**A.** Cancelled trips stay in the list marked `cancelled: true`. Sign-ups, drop-outs and the reminder on a cancelled trip I haven't thought about, so that's your call. The same goes for organiser changes after a trip has started and a fresh reminder when the time changes. Past trips are left out unless asked for. The parameter name is up to you.

**Q49.** Can an organiser make another member an organiser or remove that status, and should the last remaining organiser be protected from removal or self-deletion? Should roles stay simple (member vs organiser flag), or do you foresee finer roles (per-trip leader, read-only organiser) so I centralise permission checks?

**A.** Any organiser can do anything on any trip. Each trip just has a list of contacts chosen from the organisers, which you set with `PATCH /trips/{id}` as `contacts`. Making or unmaking organisers, and protecting the last one, I haven't thought about. Your call.

**Q50.** What personal data may each role see and edit? Should members read and edit their own name and phone, and organisers list all members with email and phone (GET /members), with members unable to see or edit others? Can members see other attendees' guest names (or only 'Mary O.' style names), should organisers see guest names in going/waiting lists, and who is the guest's contact (reminders and promotions go only to the sponsoring member)?

**A.** Organisers see guest names: in their `going` and `waiting` lists each entry carries `guest_name`. Members editing their own details, organisers listing all members, members seeing guest names, and who the guest's contact is I haven't thought about. Your call.

**Q51.** What happens when a member is deactivated? Should their login tokens and sessions be revoked immediately, including already-issued ones? Does their email stay reserved, and if an organiser re-adds the same email, should that reactivate the old member record with its history or be refused as a duplicate?

**A.** Yes, a switched-off member can't log in. Whether their address stays reserved, and what happens if it's added again, I haven't thought about. Your call.

**Q52.** How should email delivery failures be handled? How often should failed mails be retried and after how many attempts should they stop, and does a successful retry remove the entry from /mail/failures (or are failures only listed for organisers)? If MAIL_SENDER is set and send() raises, does that count as a failed mail like a file write failure? Should the default sender be the outbox-file writer? If the server crashes after confirming a change but before writing its email, must the email still be sent after restart (at-least-once) or is losing it acceptable?

**A.** Yes, a `send()` that raises counts as a failed mail like any other. The action still goes through, and the failure shows in `GET /mail/failures`. The default sender is the outbox writer. Retries, clearing entries and the crash-before-mail case I haven't thought about. Your call.

**Q53.** Where should config.json and templates/ live (repo root next to server.py, or under DATA_DIR)? If config.json is missing or invalid, should the server use defaults (2 days, 09:00) or refuse to start? Should it be re-read live without restart? Should the login link base URL (https://club.example) be configurable there? If a template is missing or has a bad placeholder, should the email fall back to a built-in default rather than fail?

**A.** The config lives at `DATA_DIR/config.json`, and every key is optional with defaults. `templates/` sits beside `server.py`. Both are read at start. If config.json is invalid or the time zone is unknown, the server refuses to start: it prints one plain line and exits non-zero, never falling back silently. The link base URL and missing or bad templates I haven't thought about. Your call.

**Q54.** Are these security defaults acceptable? Store only hashes of login tokens and sessions, with data files readable by the server user only (0600/0700), and add a version field to stored data files. The outbox may hold live tokens in plain text (tests need them) but tokens are never logged elsewhere. Login emails go only to the stored member address, never one supplied in the request. The server stays bound to 127.0.0.1 with TLS and general rate limiting handled by a proxy, plus a modest per-client limit on failed login attempts. Request limits are a 64 KB body, 200 chars per text field, and places 1 to 500.

**A.** How you store and protect things is up to you. The per-client limit and the limits on places I haven't thought about. Your call.

**Q55.** For GET /log and GET /mail/failures (organiser only?): which identifiers may the log record (member ids only, or also emails/phones), should it cover member-initiated actions as well as organiser actions, and should audit-log entries and outbox files be kept indefinitely or pruned after a set period, given growth for a 200-member club?

**A.** Yes, organisers only. In `GET /log`, `by` and `member` are email addresses. Whether member-initiated actions are logged, and how long logs and outbox files are kept, I haven't thought about. Your call.
