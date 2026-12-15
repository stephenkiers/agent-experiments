# The proposal, as the client read it

## Round 1: the walkthrough

1. When a member asks for a login link, they receive an email with the subject "Your club login link" and a link like https://club.example/login?token=abc123 that works once and expires after 30 minutes.
2. When an address that is not a member asks for a login link, the club replies 200 exactly as it would for a member and sends no email, so nobody can find out who belongs.
3. When the same address asks for a sixth login link within one hour, the club still replies 200 but sends no further email, so nobody can be mail-bombed.
4. Once logged in, a member stays logged in for 30 days and then must ask for a new link.
5. Email addresses are compared ignoring capital letters, and when an organiser adds a member whose address already exists, the club refuses with 409 "A member with this email already exists".
6. An organiser can make other organisers by adding a member with organiser true, and can demote or remove any organiser including themselves, except the last one, which is refused with 409 "The club must keep at least one organiser".
7. An organiser can also sign up for trips like any other member, and there are no roles beyond member and organiser.
8. When an organiser creates or edits a trip, places must be a whole number from 1 to 500 and the start time must be in the future, otherwise the club answers 400 with a message such as "places must be between 1 and 500".
9. GET /trips shows every upcoming trip, with cancelled ones marked "status": "cancelled", while trips that have already started disappear from the list but can still be opened by their id.
10. The trip list has no filters or paging, and each trip shows the asking member's own standing as "my_status": "going", "waiting" with a "position", or "none".
11. When a member signs up for a trip with a free place, they are going and receive an email titled "You're going on Ridge Walk".
12. When a member signs up for a full trip, they join the back of the waiting list and receive an email titled "You're on the waiting list for Ridge Walk (position 2)".
13. When a member signs up for a trip they are already on, or drops out of a trip they are not on, the club answers 200 with their current status and sends no email.
14. When a going member drops out of a full trip, the first waiting member automatically gets the place with no confirmation step and receives an email titled "A place has opened on Ridge Walk: you're going".
15. When a waiting member's position improves because someone ahead left, they receive an email titled "You're now number 1 on the waiting list for Ridge Walk".
16. When a member who dropped out signs up again, they are treated as a new sign-up and go to the back of the waiting list if the trip is full.
17. When a trip has been cancelled or has already started, signing up and dropping out are refused with 409 "This trip is closed", and there is no earlier cutoff, so members can drop out right up to the start.
18. When an organiser increases a trip's places, waiting members are promoted automatically in order until the places are full, and each receives the "you're going" email.
19. When an organiser reduces a trip's places below the number already going, the club refuses with 409 "Places cannot be fewer than the 8 people already going", and nobody is moved.
20. A reminder titled "Reminder: Ridge Walk starts tomorrow" is sent 24 hours before the start, for every trip alike, to going members only and not to those waiting.
21. When a trip is created or rescheduled so that its start is already less than 24 hours away, or the clock jumps past the reminder time, each going member receives one reminder straight away and never a second one for that start time.
22. When a member signs up inside the 24 hours before a trip, they receive no separate reminder, because the confirmation email already states the start time.
23. When an organiser cancels a trip, everyone going or waiting receives an email titled "Ridge Walk has been cancelled" and further sign-ups are refused.
24. When an organiser changes a trip's title or start time, everyone going or waiting receives an email titled "Ridge Walk has changed" showing the new title and time, and the reminder moves to 24 hours before the new start.
25. When an organiser removes a member, that member leaves every trip they were on, the places they held go to the next waiting people, their login links and sessions stop working at once, and their name, email and phone are erased, leaving only an anonymous record.
26. Members see only how many places are taken on a trip, while organisers see the names and phone numbers of those going and waiting.
27. A member can view their own profile but only organisers can change it.
28. An organiser can sign a member up for a trip or take them off one by sending the same signup or dropout call with that member's id, and the member receives the usual email.
29. Organisers receive no emails about sign-ups or dropouts, because the going and waiting lists on the trip are enough.
30. The waiting list is strictly first come, first served, with no priority members, no limit per member and no cap on its length.

## Round 1: how it is built

31. All data is kept in one SQLite file at DATA_DIR/club.db, so trips, sign-ups, waiting lists, sessions, login tokens and reminder records all survive a crash or restart.
32. The server is a single process on 127.0.0.1:PORT, which is ample for 200 members and one club, and TLS plus the https://club.example name are handled by a proxy in front.
33. Login tokens and session tokens are random 32-byte values stored only as hashes, and their lifetimes are the settings LOGIN_MINUTES=30 and SESSION_DAYS=30, with RESET_HOURS... reminder lead REMINDER_HOURS=24 alongside them.
34. A background thread checks the clock every second, reading DATA_DIR/now.txt when it exists, and marks each reminder as sent in the database in the same step so none is sent twice or missed after a restart.
35. Each email is written as one JSON file in DATA_DIR/outbox/ with to, subject, body and kind set to login, reminder, confirmation, waiting, promotion, change or cancellation, and its wording lives in code.
36. When writing an email fails, the sign-up still succeeds and the email stays queued in the database and is retried every 30 seconds until it is written.
37. Every email goes through one send function, so new kinds of notification or another channel such as SMS can be added later without touching the sign-up rules.
38. Unknown extra fields in requests are ignored and stored fields can be added later, so meeting point or cost can be added to trips without breaking existing callers.
39. Every sign-up, dropout, email and error is appended to DATA_DIR/activity.log, which together with trips and outbox files is kept forever, and organisers get the full history from this log while the API shows only the current lists.
40. Backup is a copy of DATA_DIR taken while the server is stopped, restoring is putting it back, and the tests cover login, waiting-list promotion, place changes, removal of members, the reminder timing and the restart behaviour.

## Round 2: the walkthrough

41. When a member signs up with guest_name "Tom" and only one place is free, the member joins the waiting list needing 2 places, and the reply is {"status": "waiting", "position": 1}.
42. When a place opens and the first person waiting needs 2 places but only 1 is free, that person keeps their position and the place goes to the next waiting person who fits.
43. When a going member repeats the sign-up with a different guest_name, or with guest_name "", the guest is renamed or removed and the member keeps their place.
44. When a going member drops out, both their place and their guest's place are released together, and members can drop out right up to the start time with no cutoff.
45. When a place opens inside the last 24 hours, the offer to everyone waiting who fits stays open until the trip starts, whoever accepts first with POST /trips/{id}/accept gets it even if they are not first in line, and a place left unfilled at the start is accepted.
46. When a trip is over-full after an organiser lowers places, nobody waiting is promoted until the number going plus the next person's places fits within the new places.
47. When an organiser adds a member whose email belongs to a switched-off member, that same record is switched back on, and the member's past trips stay attached to them.
48. When a member who is going views a trip, they see guests named only as first name and initial, such as "Tom B.", and only organisers see full guest names, phone numbers and contacts' details.
49. When a trip is moved after its reminder was sent, each going member gets a new reminder for the new start time at 9:00 club time two days before it, and the change email goes out only when the title or start time changes, not when places or contacts change.

## Round 2: how it is built

50. With AUTH=header the server trusts X-Member-Email only on requests arriving from 127.0.0.1 where the proxy sits, refuses an unknown or switched-off email with 403 "You are not a member of this club.", and ignores Bearer sessions entirely.
51. The first organiser from ORGANISER_EMAIL can log in without having been added, a switched-off member asking for a link gets the same 200 and no email as a stranger, a newer link does not cancel an older one, the 3-per-hour limit counts per address only, and demoting or switching off a member ends their sessions at once.
52. When an email cannot be written, GET /health still answers 200 and reports {"mail_queued": 3} with the number of stuck emails, and a cancelled 200-person trip writes all 200 emails at once.
53. GET /export is organiser-only and contains club data only (members, trips, sign-ups, waiting lists, history), with no login or session tokens, so everyone logs in again after a move.
54. IMPORT_FILE is read only when DATA_DIR/club.db does not exist yet, the server refuses to start if both exist, and an import marks reminders already sent as sent so none are repeated.
55. Organisers read history through GET /activity, which records member ids and never emails or phone numbers, activity is kept forever, and a copy of club.db is made nightly at 03:00 club time into DATA_DIR/backups with the last 14 kept.

## Round 3: the walkthrough

56. Members are told about changes by email only, with no choice of channel, and there is no SMS, WhatsApp or push in this version.
57. When the screen builder needs a member's own trips, a member calls GET /me and gets back their name, email, phone and a list of their trips, each with the same my_status shown in the trip list.
58. When a meeting point or a cost is added to trips later, every logged-in member who is going sees them, and members without a place see neither, while payment and car-sharing are not part of this service.
59. When a member asks the club for the data held about them, an organiser sends them their own entries from GET /export, and the club does not erase anyone, only switches them off, so trip history stays whole.

## Round 3: how it is built

60. When the association's single login arrives, this service keeps its own member list with phones, the organiser flag and trip history, and a verified X-Member-Email that is not on that list is refused with 403 "You are not a member of this club."
61. One server runs one club with its own DATA_DIR and club.db, it is sized for up to 1,000 members, and a second club gets its own server, port and DATA_DIR so no data is shared.
62. When the volunteer leaves, the next organiser, who only needs to edit text files and run one command, can reword the files in templates, change config.json, add organisers through POST /members and restore a move with IMPORT_FILE, all without touching code.
63. When the club closes or merges, the committee decides, an organiser takes a full GET /export for the other club's system, and the stopped server's DATA_DIR is kept as a read-only archive.

## Round 4: the walkthrough

64. When a member asks for a login link, the email body reads "Hello Mary, use this link to log in to Fell Walkers: https://club.example/login?token=abc123 It works for 7 days and you can use it more than once. If you did not ask for it, you can ignore this email."
65. When someone uses a login link that is wrong or older than 7 days, the club answers 401 "This login link is not valid or has expired. Please ask for a new one."
66. When a request to the club carries no session, or a session that has ended, the club answers 401 "Please log in first."
67. When a member who is not an organiser tries something only organisers may do, the club answers 403 "Only organisers can do that."
68. When a login request has no email address or one that cannot be an address, the club answers 400 "Please give an email address."
69. When AUTH=header is set and someone calls the login-link request, the club answers 404 "This club does not use login links."
70. When a request body cannot be read as JSON, the club answers 400 "The request could not be read. Please send valid JSON."
71. When an organiser adds a member without a name or without an email, the club answers 400 "A member needs a name and an email address."
72. When an organiser adds a member without a phone number, the club accepts it and shows the phone as an empty string.
73. When an organiser needs to find a member's number, they call GET /members and see every active member with id, name, email, phone and whether they are an organiser, and members who are switched off are left out.
74. When an organiser changes a member's email address to one already in use, the club answers 409 "A member with this email already exists", the same as when adding.
75. When an organiser changes a member's email address, login links already sent to the old address stop working at once.
76. When an organiser asks for a member or a trip that does not exist, the club answers 404 "There is no member with that number." or "There is no trip with that number."
77. When an organiser creates a trip without a title, or with a title longer than 100 characters, the club answers 400 "A trip needs a title of up to 100 characters."
78. When the start time of a trip cannot be read, the club answers 400 "The start time must look like 2027-05-01T08:00:00Z."
79. When an organiser names a contact for a trip who is not an active organiser, the club answers 400 "Trip contacts must be organisers."
80. When an organiser empties a trip's contacts, the club answers 400 "A trip needs at least one contact."
81. When a contact of a trip is demoted or switched off, that person is taken off the contacts of every trip, and a trip left with none gets the club's first organiser.
82. When a trip's places are shown, places_taken counts guests too, so Mary and her guest Tom make 2.
83. When an organiser opens a trip, each person going also shows their guest_name (or null), and each person waiting shows how many places they need, 1 or 2.
84. When a member who is going opens a trip, they see Mary O. in the going list, and a person with one name only is shown as that name, for example "Mary".
85. When an organiser edits a trip that has been cancelled, the club answers 409 "This trip has been cancelled and cannot be changed."
86. When an organiser edits a trip that has already started, the club answers 409 "This trip has already started and cannot be changed."
87. When an organiser cancels a trip that is already cancelled, the club answers 200 and sends no emails.
88. When a member who is not an organiser sends a member_id in a sign-up or drop-out, the club answers 403 "Only organisers can do this for another member."
89. When an organiser signs up a member who does not exist or is switched off, the club answers 404 "There is no member with that number."
90. When a member sends a guest_name longer than 60 characters, the club answers 400 "A guest's name can be at most 60 characters."
91. When a member sends a guest_name and the club's guest_limit is 0, the club answers 400 "This club does not allow guests."
92. When a member signs up for a trip that has started, the club answers 409 "This trip has already started, so you can no longer sign up."
93. When a member signs up for a cancelled trip, the club answers 409 "This trip has been cancelled, so you can no longer sign up."
94. When a member drops out of a trip that has started, the club answers 409 "This trip has already started, so you can no longer drop out." and they still show as going.
95. When a member signs up for a trip that is over-full after places were lowered, they join the waiting list like on any full trip and are told their position.
96. When the waiting-list email is sent, its body says "You are number 2 in the queue for Ridge Walk. The number goes down when people ahead of you drop out, and we will email you each time it changes."
97. When a member drops out, they receive an email titled "You have dropped out of Ridge Walk" saying the place has been released.
98. When one event moves a waiting member up several places at once, they receive one email with the final position, not one per step.
99. When a place opens and the first person waiting needs 2 places but only 1 is free, that person gets an email titled "One place has opened on Ridge Walk: you can take it without your guest", and the place is held for them for claim_hours.
100. When a held place is offered to a pair and the 24 hours pass unclaimed, the offer ends, the pair keep their position on the waiting list, and the place is offered to the next waiting person it fits.
101. When a pair is offered one place and accepts it, they go on the trip without the guest and the guest's name is removed.
102. When a place opens inside the late window, everyone waiting who fits gets an email titled "A place has opened on Ridge Walk: first to accept gets it" with the instruction to accept.
103. When a member accepts a place that was offered and is still free, they receive the email "You're going on Ridge Walk".
104. When a member accepts after someone else has taken the place, the club answers 409 "Sorry, that place has already been taken."
105. When a member accepts a place that was never offered to them, the club answers 409 "There is no place on offer to you for this trip."
106. When someone takes an offered place, everyone else who was offered it gets an email titled "The place on Ridge Walk has been taken" saying they stay on the waiting list where they were.
107. When nobody takes a place offered inside the late window before the trip starts, the place stays empty and nobody is emailed.
108. When a member is going and gets a reminder, the email body reads "Hello Mary, Ridge Walk starts on Saturday 2 May 2027 at 08:00. You have a place, plus your guest Tom. If you cannot come, please drop out as soon as you can so someone waiting can have your place. Reply to this email if you have questions."
109. When the title or start time of a trip changes, the email body gives the new title and time and the old ones, for example "Ridge Walk is now Ridge Walk (long route), Saturday 2 May 2027 at 08:00. It was Ridge Walk, Saturday 2 May 2027 at 09:00."
110. When a trip is cancelled, the email body reads "Ridge Walk on Saturday 2 May 2027 at 08:00 has been cancelled. Reply to this email if you have questions."
111. When an organiser lowers a trip's places below the number going, the club answers 200 and says "2 more people are going than there are places." so the organiser sees the trip is over-full.
112. When an organiser switches off a member who is waiting, those behind them move up and get the usual "now number" email.
113. When an organiser switches off a member, the member gets no email about it.
114. When a place is passed on automatically after a drop-out, the log records the action as done by "the club (automatic)".
115. When a member calls GET /me, they get their own name, email, phone and their going or waiting upcoming trips soonest first, each with my_status, and nothing about anyone else.
116. When an email cannot be written, the club retries every 5 minutes until it is written, and GET /mail/failures lists it with to, subject, kind, when it first failed and the error.
117. When the club's config.json has a value it cannot use, the server stops with one line such as "config.json: reminder_hour must be a whole number from 0 to 23."
118. When ORGANISER_EMAIL is not set, the server stops with the line "ORGANISER_EMAIL is not set."
119. When a request goes to an address the club does not have, the club answers 404 "There is nothing at that address."

## Round 5: how it is built

120. All club data is kept in one SQLite file at DATA_DIR/club.db, with every change committed in a transaction before the reply is sent, so a confirmed sign-up survives the server being killed.
121. Sign-ups, drop-outs, accepts and edits to a trip each run inside one SQLite write transaction, so when two members ask for the last place at once exactly one of them gets it.
122. Login tokens and session tokens are 32 random bytes written in hex and stored only as SHA-256 hashes.
123. The settings AUTH and MAIL_SENDER are environment variables, and IMPORT_FILE is an environment variable holding a file path.
124. AUTH takes the values token or header and defaults to token.
125. MAIL_SENDER defaults to the built-in outbox writer and otherwise names a Python module that must provide send_message(to, subject, body, kind, reply_to) and raise an exception when it cannot send.
126. The built-in outbox writer saves each email as a JSON file in DATA_DIR/outbox/ with to, subject, body, kind and reply_to, where reply_to is the list of the trip's contacts' addresses, or an empty list for login mail.
127. All other settings live in DATA_DIR/config.json, so each club has its own file, and a missing file or missing key uses the defaults listed here.
128. config.json has club_name, a text that defaults to "Walking Club".
129. config.json has timezone, an IANA name such as "Europe/London" that defaults to "UTC", and every time written in an email is shown in it.
130. config.json has reminder_days, a whole number from 0 to 30 that defaults to 2, and reminder_hour, a whole number from 0 to 23 that defaults to 9.
131. config.json has late_window_hours, claim_hours and empty_place_alert_hours, whole numbers from 0 to 720 that default to 24, 24 and 6.
132. config.json has guest_limit, a whole number from 0 to 1 that defaults to 1, where 0 means no guests are allowed.
133. config.json has login_link_days, a whole number that defaults to 7, and session_days, a whole number that defaults to 90.
134. config.json has login_links_per_hour, a whole number that defaults to 3, and mail_retry_minutes, a whole number that defaults to 5.
135. Every refused request is answered with a 4xx status and the JSON body {"error": "<one plain sentence>"}.
136. A trip as returned to any logged-in member also has cancelled (true or false), and me, which is {"status": "going"}, {"status": "waiting", "position": 2} or {"status": "none"}.
137. A trip returned to an organiser also has contacts, a list of member ids, and each person in going has guest_name (text or null) while each person in waiting has places_needed (1 or 2).
138. A trip opened by a member who is going also has going, a list of {"name": "Mary O."} entries with each guest shown as {"name": "Tom B.", "guest": true}, and a member without a place sees only places_taken.
139. GET /trips returns {"trips": [...]} soonest first and leaves out trips that have started unless the request ends in ?include_past=1.
140. POST /trips/{id}/signup may also carry member_id (organisers only) and guest_name, and when a pair is offered one place its reply is {"status": "waiting", "position": 1, "offer": {"places": 1, "expires_at": "2027-04-30T08:00:00Z"}}.
141. POST /trips/{id}/dropout may carry member_id (organisers only) and replies 200 {"status": "none"}.
142. POST /trips/{id}/accept replies 200 {"status": "going"} and may carry member_id (organisers only).
143. PATCH /trips/{id} replies 200 with the updated trip, plus "warning": "2 more people are going than there are places." when the trip is over-full.
144. I add GET /members, callable by organisers only, which replies {"members": [{"id", "name", "email", "phone", "organiser"}]}.
145. I add GET /members/{id}, callable by organisers only, which replies one member in the same shape.
146. I add PATCH /members/{id}, callable by organisers only, which takes any of name, email, phone and organiser and replies 200 with the member.
147. Email addresses are stored trimmed and in lower case, and every comparison uses that stored form.
148. GET /me replies {"id", "name", "email", "phone", "organiser", "trips": [{"trip": <trip>, "my_status": "going"}]}.
149. GET /log is callable by organisers only and replies {"entries": [{"at", "actor", "action", "member", "trip", "detail"}]} oldest first, where actor and member are email addresses and the automatic actor is "the club (automatic)".
150. GET /mail/failures is callable by organisers only and replies {"failures": [{"to", "subject", "kind", "first_failed_at", "error"}]}.
151. GET /export is callable by organisers only and replies one JSON object {"version": 1, "members": [], "trips": [], "signups": [], "offers": [], "reminders": [], "log": [], "failed_mail": []} with no tokens or sessions.
152. Mail wording lives in templates/<kind>.txt beside server.py, where the first line is "Subject: ...", a blank line follows, the rest is the body, and placeholders look like {name}, {trip}, {start}, {position}, {guest} and {club_name}.
153. The template kinds are login, reminder, confirmation, waiting, promotion, moved_up, dropout, change, cancellation, offer_pair, offer_open, offer_taken and empty_place_alert.
154. The server refuses to start, printing one line, when a template file is missing, when config.json is unreadable or has a bad value, or when ORGANISER_EMAIL is not set.
155. Signed-up members are returned by a trip's own contacts, and a new trip's contacts field defaults to [the creator's member id].
156. A background thread checks the clock every second and handles reminders, offers that have expired, empty-place alerts and mail retries, writing each result in the same transaction that marks it done.
157. Tests use Python unittest with only the standard library, starting the server on a temporary DATA_DIR and moving time through now.txt.
158. The tests cover login and its refusals, waiting-list promotion, guests and pair offers, the late window and accept, reminder timing and moves, member removal and reactivation, export and import, config errors, the mail queue and a kill-and-restart check.
