# The proposal, as the client read it

## Round 1: the walkthrough

1. A member asks for a login link by sending their email, for example anna@example.org, and receives an email with the subject "Your login link" containing https://club.example/login?token=abc123.
2. When someone asks for a link with an email that is not a member, the reply is the same 200 as for a member and no email is sent, so outsiders cannot find out who belongs.
3. Each login link works once and expires 30 minutes after it was sent.
4. When the same email asks for more than 5 links in one hour, the reply is still 200 but no further email is sent until the hour has passed.
5. After logging in with a link, a member stays logged in for 30 days and then asks for a new link.
6. Email addresses are matched ignoring capitals, so "Anna@Example.org" and "anna@example.org" are the same member, and adding a second one is refused with 409 "That email is already a member".
7. An organiser adds a member with name, email and phone, and can set organiser: true, so organisers can create other organisers.
8. An organiser can be removed like any member, except the last remaining organiser, which is refused with 409 "The club must keep at least one organiser"; demoting an organiser is not offered for now.
9. When an organiser removes a member, that member is taken off all upcoming trips, their places go to the waiting people, their login links and sessions stop working immediately, and they get an email "You have been removed from the club".
10. When a member is removed, their name, email, phone and signup entries are erased completely, and no attendance history is kept.
11. An organiser creates a trip such as title "Helvellyn ridge", starts_at 2027-05-01T08:00:00Z, places 12; the title must be 1 to 120 characters, places a whole number from 1 to 500, and the start in the future, otherwise the reply is 400 with a plain message.
12. GET /trips lists only upcoming trips that are not cancelled, and each trip shows the member's own status: "going", "waiting" with their position, or "none".
13. A cancelled trip is not in the list, but GET /trips/{id} still shows it with "cancelled": true, and signing up for it is refused with 409 "This trip is cancelled".
14. Members see only the counts places and places_taken, while names and phone numbers of those going and waiting are shown only to organisers.
15. Organisers can sign up for trips like any member, but everyone signs up only themselves, and organisers cannot add or remove another person on a trip for now.
16. When a member signs up and there is a free place, the reply is {"status": "going"} and they get an email "You are going on Helvellyn ridge"; when the trip is full, the reply is {"status": "waiting", "position": 3} and they get an email saying they are 3rd on the waiting list.
17. When a member signs up for a trip they are already on, the reply is their current status and nothing is duplicated.
18. When a going member drops out, the first waiting person is moved to going automatically, in strict order, with no time limit to confirm, and gets the email "You now have a place on Helvellyn ridge".
19. When a member drops out of a trip they are not on, the reply is 200 and nothing changes.
20. When a waiting member drops out and signs up again, they go to the back of the waiting list, and when a member who dropped out signs up again while a place is free, they go straight to going.
21. Signing up and dropping out are refused with 409 "This trip has already started" once the start time has passed, so nobody can drop out after the start.
22. When an organiser raises places from 12 to 15, the first 3 waiting people are moved to going in order and each gets the "You now have a place" email.
23. When an organiser lowers places below the number already going, the change is refused with 409 "12 people are already going; places cannot be lower than that", and nobody is moved.
24. When an organiser changes a trip's title or start time, everyone going or waiting gets an email with the new title and time, and the reminder moves to 24 hours before the new start.
25. When an organiser cancels a trip, everyone going or waiting gets the email "Cancelled: Helvellyn ridge" and the trip's reminder is never sent.
26. Everyone who is going gets a reminder 24 hours before the start with the subject "Reminder: Helvellyn ridge starts 2027-05-01 08:00 UTC", and people who are waiting get none.
27. When a trip is created or moved, or a member signs up, less than 24 hours before the start, they get only the normal confirmation and no extra reminder.
28. Every email contains only the trip title and start time and never another member's details, and organisers are not emailed about signups or dropouts.
29. Members cannot edit their own details or delete their own data themselves for now and ask an organiser instead, and there is no limit on trips per member, so overlapping trips are allowed.
30. The people building the screens poll the API, so there are no webhooks, and the paths stay exactly as in the contract with no /v1 prefix.

## Round 1: how it is built

31. All data lives in one JSON file, DATA_DIR/data.json, rewritten atomically with owner-only permissions (0600), and copying that file out is the export and copying it back in is the import.
32. Login tokens and session tokens are stored only as SHA-256 hashes, so a leaked data file cannot be used to log in.
33. The settings LOGIN_MINUTES=30, SESSION_DAYS=30, REMINDER_HOURS=24 and LOGIN_REQUESTS_PER_HOUR=5 are read from environment variables with those defaults.
34. The first organiser is created at startup from ORGANISER_EMAIL, and the server runs as a single process on one machine, so several instances sharing DATA_DIR are not supported.
35. A background check runs every second against the time in DATA_DIR/now.txt, and each trip's reminder is marked as sent in the data file, so after a restart no reminder is sent twice or missed.
36. All mail goes through one sending layer that writes the outbox files and all saving goes through one storage layer, so a real mail service or database can replace them later.
37. Email wording lives in DATA_DIR/templates.json, which is read at each send and falls back to built-in text, so wording can be changed without code.
38. Trip rules such as the rule for lowering places sit in one place, and extra trip or member fields such as price or emergency contact are stored as optional fields, so they can be added later.
39. When an outbox file cannot be written, the failure is logged and the email is retried every 30 seconds until it is written, and events such as signups, promotions, emails and errors are appended to DATA_DIR/events.log while outbox files are kept forever.
40. The tests start the server on a temporary DATA_DIR, move the clock through now.txt, and cover login, signup, waiting-list promotion, place changes, cancellation, reminders and a restart in the middle.

## Round 2: the walkthrough

41. When a place frees up less than 24 hours before the start of Helvellyn ridge, every waiting member gets an email and a text saying "A place has come up on Helvellyn ridge. Accept by 14:00 or it opens to everyone", and the first member to call POST /trips/{id}/accept gets the place.
42. When nobody accepts within 6 hours of the offer, the offer lapses and the place stays open until the trip starts, so any waiting member who accepts or any member who newly signs up takes it at once.
43. When a member accepts after someone else has taken the place, the reply is 409 with the message "Sorry, someone else has already taken that place."
44. A member who has been offered a place sees the status "offered" with an `offer_expires_at` time, must call accept to take it (calling signup again only returns that same status), and declines by dropping out, which removes them from the waiting list.
45. A committee member is a third role that an organiser creates with "role": "committee" in POST /members, who sees every trip and the full names of everyone going and waiting but no phone numbers, and who is refused with 403 "The committee can only view" on any change, including signing someone up on their behalf.
46. Each member's name is shown to the others going by default, and a member who has chosen to hide it appears in the `going` list as "Another member" so the count still adds up.
47. Organisers see each member's email, phone, last login, missed-trip count and mail status, while an ordinary member sees only their own details.
48. Only an organiser can set a member's optional membership expiry date, such as 2027-03-31, and a member whose date has passed can still log in, view trips, keep the places they hold and keep getting emails, but a new sign-up is refused with 409 "Your membership expired on 31 March 2027."
49. When an organiser signs a member up or drops them out, the member gets an email such as "An organiser has signed you up for Helvellyn ridge", and the action is recorded with the organiser's id and the time.
50. A trip must have a meeting point, such as "Grasmere car park", that an organiser can change by PATCH with everyone going or waiting emailed, and every email uses the single `club_contact` address as `reply_to` so organiser addresses are never shown to members.

## Round 2: how it is built

51. When config.json is missing or a key is absent the defaults are timezone "Europe/London", reminder_days 2, reminder_hour 9, late_window_hours 24, claim_hours 6, club_name "Walking Club" and club_contact "info@club.example"; guest_limit and empty_place_alert_hours are read but ignored for now; and the server refuses to start with a clear message when the file is invalid JSON or holds a bad value such as hour 25 or an unknown timezone.
52. A login token appears only in the emailed link and never in the POST /login/request reply, the 3-per-hour limit counts only login requests over a rolling 60 minutes, a new request does not cancel older links, logout ends only that one session, and a removed member's request gets the same 200 with no email as an unknown address.
53. Each email is recorded as "delivered" once its outbox file is written with "opened" left unknown (no tracking pixel), `MAIL_SENDER.send(message)` receives a dict and raises on failure, a failed mail is not retried and is listed by GET /mail/failures with recipient, subject and time but no body or login link, and no throttle is applied when a cancelled trip mails many people.
54. A late offer by text is written as a JSON file with `kind` "sms" and `to` set to the phone number under DATA_DIR/sms/, containing only the trip title, the date and how to accept, and when a member's phone is missing the email still goes out.
55. The first version includes everything the client asked for except calendar files, repeating or copied trips and CSV import, which come in a second round, and the `templates/` folder holds one text file per mail kind with {placeholder} substitution in which organiser-written text such as a cancellation reason has line breaks stripped and is escaped.

## Round 3: the walkthrough

56. When a member asks to leave the club and have their data deleted, an organiser anonymises them with `POST /members/{id}/anonymise`, so their name becomes "Former member", their email and phone are removed, and past trips still count them as going.
57. The service holds one club only, Walking Club with its roughly 200 members, so there is one set of members, trips, settings and organisers and no way to run a second club inside it.
58. When the club later moves to a bigger machine or a real database, the service is stopped for a planned break of up to one weekend, the data is taken out with `GET /export` and loaded into the new setup with `IMPORT_FILE`, and it does not have to keep running during the move.

## Round 3: how it is built

59. A `README.md` beside `server.py` gives a volunteer who is not a developer copy-and-paste steps for starting, restarting, backing up (copying `DATA_DIR` while the server is stopped), upgrading and editing `config.json`.
60. The API answers browsers on another web address by sending `Access-Control-Allow-Origin` for the address in the `ALLOWED_ORIGIN` environment variable, for example https://screens.club.example, and no other system reads or writes the API.
61. The server stays one process on one machine, which is enough for 2,000 members, and each sign-up is handled one at a time under a lock so the last place can never go to two people at once.
62. All login code sits in its own module, so a password, social account or code login can be added later without changing member accounts or any path.
63. Replies only ever gain new fields, existing fields are never renamed or removed, and there is no version marker in replies, so the screen builders' code keeps working.

## Round 4: the walkthrough

64. When a login link is unknown, mistyped or older than 7 days, POST /login is refused with 401 and the message "That login link is not valid or has expired."
65. When a removed member opens a login link they were sent earlier, POST /login gives the same 401 and the same message, so it does not reveal that they were removed.
66. When a call arrives with no session, an unknown session or a session older than 90 days, the reply is 401 with the message "Please log in again."
67. When a member calls POST /logout, the reply is 200 {"ok": true}, and the next call with that session gets the 401 "Please log in again."
68. When a login request is held back by the 3-per-hour limit, the reply is the same 200 {"ok": true} as for any other request.
69. The login email is plain text and reads "Hello Anna, open this link to log in: https://club.example/login?token=abc123 The link works for 7 days. If you did not ask for it, you can ignore this email."
70. The welcome email has the subject "Welcome to Walking Club" and reads "Hello Anna, an organiser has added you to Walking Club. Open this link to log in: https://club.example/login?token=abc123 The link works for 7 days."
71. Every refused call returns JSON like {"error": "not_found", "message": "There is no such trip."}, where message is always one plain sentence ending with a full stop.
72. When a request body is not valid JSON, the reply is 400 with the message "The request body is not valid JSON."
73. When an ordinary member calls an organiser-only path, the reply is 403 with the message "Only organisers can do that."
74. When an organiser adds a member without a name, an email or a phone number, the reply is 400 with the message "Name, email and phone are all needed."
75. When an organiser adds a member whose email has no @ in it, the reply is 400 with the message "That is not an email address."
76. When an organiser adds an email that belongs to a removed member, the reply is 409 with the message "That email belongs to a removed member."
77. When an organiser removes a member who is already removed, the reply is 200 and nothing changes.
78. Organisers list members with GET /members, which returns every member including removed ones, each with id, name, email, phone, organiser and "active": true or false.
79. A trip has a meeting_point of 1 to 200 characters, and creating a trip without one is refused with 400 and the message "A meeting point is needed."
80. When the title, places or start is wrong, the replies are 400 "The title must be 1 to 120 characters.", 400 "Places must be a whole number from 1 to 500." and 400 "The trip must start in the future."
81. A new trip gets contacts of one address, the email of the organiser who created it, for example ["stephen@club.example"].
82. When an organiser sets contacts by PATCH to an address that is not an organiser, the reply is 400 with the message "Every contact must be the email address of an organiser."
83. When an organiser sets contacts to an empty list, that is accepted and the trip's mail then uses club_contact as reply_to.
84. Every trip reply keeps starts_at in UTC exactly as sent and adds starts_at_local such as "2027-05-01 09:00", timezone such as "Europe/London", meeting_point, contacts, cancelled, reason and me.
85. GET /trips without filters lists every trip that has not started yet, cancelled ones included, with the soonest first.
86. GET /trips?from=2027-05-01&to=2027-05-31 lists trips starting on those dates in the club's time zone, both days included, and may include trips that have already started.
87. When a date filter is not written like 2027-05-31, the reply is 400 with the message "Dates must look like 2027-05-31."
88. When a trip id does not exist, the reply is 404 with the message "There is no such trip."
89. For a member who has a place, `going` lists the others as objects such as {"name": "Mary O."}, made of the first name and the first letter of the last name.
90. A member whose name is a single word is shown with that word alone.
91. A member who has no place gets no `going` list and no `waiting` list, only the places and places_taken counts.
92. In the organiser's view, a guest appears in `going` or `waiting` with "guest": true and the member_id of the member who brought them.
93. When a member signs up for a trip that is over-full after places were lowered, the member goes on the waiting list as normal instead of being refused.
94. When a member signs up inside the last 24 hours while a place is free, the member takes it at once and the reply is {"status": "going"}.
95. A member brings a guest by sending {"guests": 1} with the signup, and the guest takes a place of their own.
96. When the trip has one place left and a member signs up with a guest, the member goes and the guest waits, as the next entry on the waiting list.
97. When a member asks for more guests than guest_limit allows, the reply is 400 with the message "You can bring at most 1 guest."
98. When a member who is already going signs up again with {"guests": 1}, the guest is added by the normal rules and the reply is the member's own state.
99. A member takes their guest off by sending {"guest": true} with the drop-out, the member keeps their own place, and the guest's place is passed on like any other free place.
100. When a member drops out, their guest is dropped too.
101. When a member drops out of a cancelled trip, the reply is 409 with the message "This trip is cancelled."
102. When an ordinary member sends a member_id of someone else, the reply is 403 with the message "Only organisers can act for another member."
103. When an organiser sends a member_id that does not exist, the reply is 404 with the message "There is no such member."
104. When an organiser sends the member_id of a removed member, the reply is 409 with the message "That member has been removed."
105. When a waiting member's position improves but they still have no place, they get an email with the subject "You have moved up the waiting list for Helvellyn ridge".
106. The moved-up email reads "You are now 2nd on the waiting list for Helvellyn ridge on Saturday 1 May at 08:00. To drop out, open the trip in the club app and choose Drop out."
107. When a place is offered inside the last 24 hours, the email has the subject "A place has come up on Helvellyn ridge" and says "The first member to accept gets it. The offer stays open until the trip starts at 08:00 on 1 May."
108. When places are raised inside the last 24 hours and people are waiting, they are all sent the offer email instead of being moved up.
109. When a place is freed inside the last 24 hours and nobody is waiting, the place stays free and nobody is emailed.
110. When a member calls accept without being on the waiting list, the reply is 409 with the message "You are not on the waiting list for this trip."
111. When a place is taken, each other member who was offered it gets the email "The place on Helvellyn ridge has gone", which says they are still on the waiting list and gives their position.
112. When a member accepts a place, the reply is 200 {"status": "going"}, and the members still waiting keep their order.
113. When empty_place_alert_hours before the start a place is still free and at least one member is waiting, the trip's contacts get one email "Empty place on Helvellyn ridge" saying how many places are free and how many members are waiting.
114. That empty-place email is sent once per trip, and moving the start time does not send it again.
115. When an organiser changes the title, the start time or the meeting point, the email has the subject "Changed: Helvellyn ridge" and lists the new title, "Time: Saturday 1 May at 09:00" and "Meet at: Grasmere car park".
116. When a PATCH changes nothing that members can see, such as places alone or a title sent unchanged, no change email is sent.
117. When an organiser changes a cancelled trip, the reply is 409 "This trip is cancelled."; when the trip has started, it is 409 "This trip has already started."
118. When an organiser moves the start of a trip whose reminder has already been sent, no second reminder is sent, because the change email already gives the new time.
119. An organiser cancels with {"reason": "Storm warning"} of up to 500 characters, and the email "Cancelled: Helvellyn ridge" then has the line "Reason: Storm warning".
120. When no reason is given, the cancellation email has no Reason line, and when the reason is longer than 500 characters the reply is 400 "The reason can be at most 500 characters."
121. When an organiser cancels a trip that is already cancelled, the reply is 200 and no mail is sent again.
122. The reminder has the subject "Reminder: Helvellyn ridge on Saturday 1 May at 08:00" and says "Meet at Grasmere car park at 08:00. To drop out, open the trip in the club app and choose Drop out."
123. A member who is going with a guest gets one reminder, not two.

## Round 5: how it is built

124. All data is kept in one SQLite database at DATA_DIR/club.db, using Python's built-in sqlite3 module.
125. Every change is committed with synchronous=FULL (journal_mode=WAL) before the reply is sent, so a confirmed sign-up survives the server being killed.
126. A single lock wraps each change, so the last place can never go to two people.
127. The files DATA_DIR/outbox/ and DATA_DIR/sms/ hold the mail and text files, and DATA_DIR/config.json holds the club's settings.
128. A member is identified by a random 32-byte session token that is sent as `Authorization: Bearer <session>`, and only its SHA-256 hash is stored.
129. Login links are random tokens that are also stored only as SHA-256 hashes.
130. The login link lifetime of 7 days, the session lifetime of 90 days and the limit of 3 link requests per address per hour are fixed in the code and are not settings.
131. When AUTH=header is set, a call is accepted if it carries an `X-Member-Email` header that matches an active member, and `POST /login/request` is then refused with 403 "Login links are switched off."
132. The environment variables are PORT, DATA_DIR, ORGANISER_EMAIL, IMPORT_FILE, MAIL_SENDER, AUTH and ALLOWED_ORIGIN, and all of them are optional except the first three.
133. AUTH takes `link` or `header` and defaults to `link`.
134. A browser preflight (OPTIONS) request is answered 204 with `Access-Control-Allow-Headers: Authorization, Content-Type` and `Access-Control-Allow-Methods: GET, POST, PATCH, DELETE`.
135. The config.json defaults are timezone "Europe/London", reminder_days 2, reminder_hour 9, late_window_hours 24, claim_hours 24, guest_limit 1, empty_place_alert_hours 6, club_name "Walking Club" and club_contact "info@club.example".
136. A refused call returns {"error": "<code>", "message": "<one plain sentence>"} where code is `bad_request` for 400, `unauthorized` for 401, `forbidden` for 403, `not_found` for 404 and `conflict` for 409.
137. `POST /login/request` replies 200 {"ok": true}, and `POST /logout` is open to any logged-in person.
138. `GET /members` is for organisers and replies {"members": [ ... ]}, each with id, name, email, phone, organiser and active.
139. `POST /members/{id}/anonymise` is for organisers and replies 200 {"ok": true}.
140. In every trip reply `me` is {"status": "going" | "waiting" | "offered" | "none", "position": <number or null>, "guest_name": <text or null>, "offer_expires_at": <time or null>}.
141. While a late offer is open, `me.offer_expires_at` is the trip's `starts_at`, as there is no earlier deadline.
142. A member's signup body may hold `guest_name` and, for an organiser acting for someone else, `member_id`, and the dropout body may hold `member_id` and `guest` (true to take only the guest off).
143. `POST /trips/{id}/dropout` replies 200 with the member's state after the call, in the same shape as the signup reply with `"status": "none"` when they are not on the trip.
144. `POST /trips/{id}/accept` replies 200 {"status": "going"}, and when the place has gone it replies 409 "Sorry, that place has already gone."
145. `POST /trips` and `PATCH /trips/{id}` take `meeting_point` and `contacts` (a list of organiser member ids), and `POST /trips/{id}/cancel` takes an optional `reason`.
146. In the organiser's view, each entry in `going` and `waiting` is {"member_id", "name", "phone", "guest_name"} with guest_name null when there is no guest.
147. For a member with a place, `going` is a list of {"name": "Mary O."} and `waiting` is not sent.
148. `GET /trips` accepts `from` and `to` as YYYY-MM-DD in the club's zone and returns {"trips": [ ... ]}.
149. `GET /log` is for organisers and replies {"entries": [ ... ]} where each entry is {"at", "by", "action", "member", "trip_id"} and action is `signup` or `dropout`.
150. `GET /mail/failures` is for organisers and replies {"failures": [{"to", "subject", "kind", "at"}]} with no body.
151. `GET /export` is for organisers and returns one JSON document {"format": "club-export-1", "members": [], "trips": [], "signups": [], "log": [], "mail_failures": [], "reminders_sent": []} that leaves out login tokens and sessions.
152. When the server starts with IMPORT_FILE set and no club.db in DATA_DIR, it loads that document into a new database, and everyone then asks for a new login link.
153. When IMPORT_FILE is set and club.db already exists, the server refuses to start with a clear message.
154. Each outbox file is named `<UTC time>-<counter>.json` and holds `to`, `subject`, `body`, `kind` and `reply_to` (a list of addresses).
155. The mail kinds are `login`, `welcome`, `signup`, `waiting`, `moved_up`, `promoted`, `offer`, `gone`, `changed`, `cancelled`, `empty_place`, `on_behalf` and `reminder`.
156. Each file in `templates/` is named `<kind>.txt`, starts with a line `Subject: ...`, then a blank line, then the body, and is read once at start.
157. The placeholders in templates are {name}, {title}, {when}, {meeting_point}, {reason}, {position}, {link} and {club_name}, and an unknown placeholder stops the server at start with a clear message.
158. A background thread checks every 0.5 seconds against the time in now.txt, and each trip's reminder and empty-place alert is marked as done in the database in the same commit that queues the mail.
159. When a reminder falls on a moment before a trip was created or a place was given, the reminder is sent to that member once, straight after the place is given.
160. The tests are Python unittest files under `tests/`, run with `python3 -m unittest`, and each starts the server on a temporary DATA_DIR and moves the clock through now.txt.
161. The tests cover login and logout, sign-up, guests, waiting-list moves, late offers and accept, place changes, cancellation, reminders, the empty-place alert, export and import, and a kill and restart in the middle.
