# The proposal, as the client read it

## Round 1: the walkthrough

1. When a member whose email is on the list asks for a login link, the club emails them a link like https://club.example/login?token=Xk3f9aQ2 under the subject "Your Walking Club login link", and that link works once and expires after 30 minutes.
2. When someone asks for a login link with an email that is not a member, the reply is the same 200 a member gets and no email is sent, so outsiders cannot find out who belongs.
3. Email addresses are matched without regard to capital letters, so Ann@Example.com and ann@example.com are the same member, and an organiser who adds a member with an email already on the list is refused with 409 "That email is already a member."
4. After a member logs in with a link, they stay logged in for 30 days and then must ask for a new link.
5. When the same email address asks for more than 5 login links within one hour, the club refuses the sixth request with 429 "Too many login requests, try again later", whether or not that email belongs to a member.
6. When a member signs up for a trip that has a free place, the member gets a place with status "going" and receives an email "You're going on Lake District Ridge Walk, Sat 1 May 2027 08:00 UTC."
7. When a member signs up for a trip that is full, the member joins the end of the waiting list, the reply is {"status": "waiting", "position": 3}, and an email says "You're on the waiting list for Lake District Ridge Walk, position 3."
8. When a member signs up for a trip they are already on, the club answers 200 with their current status and sends no second email.
9. When a member drops out of a trip they are not on, the club answers 200, changes nothing and sends no email.
10. When a member who is going drops out, the first person on the waiting list is moved to going automatically with no need to confirm, and that person is emailed "A place has opened up: you're now going on Lake District Ridge Walk."
11. When a member who dropped out signs up again, the member goes to the back of the waiting list if the trip is full and gets a place immediately if a place is free.
12. When an organiser raises the places on a trip, the waiting people are moved to going in their waiting order until the new places are full, and each is sent the same "you're now going" email.
13. When an organiser lowers the places on a trip below the number already going, the change is refused with 409 "Places cannot be fewer than the 12 people already going", and nobody is moved.
14. When an organiser cancels a trip, everyone going or waiting is emailed "Cancelled: Lake District Ridge Walk on Sat 1 May 2027 08:00 UTC has been cancelled", and the reminder for that trip is dropped.
15. When anyone logged in asks for the list of trips, they see only upcoming trips that are not cancelled, and a trip that is cancelled or already past can still be opened by its id and shows "cancelled": true when cancelled.
16. When a member tries to sign up for a cancelled trip, the club refuses with 409 "This trip has been cancelled."
17. When a member tries to sign up for or drop out of a trip whose start time has already passed, the club refuses with 409 "This trip has already started."
18. When an organiser removes a member, the member is dropped from every upcoming trip with the waiting people promoted in order, every login link and session of that member stops working immediately, the member is emailed "Your Walking Club membership has ended", and all personal details and signups of that member are erased with no attendance history kept.
19. An organiser can create other organisers by adding a member with organiser true, and can delete other organisers, but removing the last remaining organiser is refused with 409 "The club needs at least one organiser."
20. Organisers can sign up for trips themselves like any member, a member can only sign up or drop out themselves, and no one can add or remove another person on a trip on their behalf for now.
21. When a member views a trip, they see their own place in it as "my_status": "going", "waiting" or null, and "my_position" with their waiting number or null, so the screens can show it.
22. Members see only the counts of places and places taken on a trip, and only organisers see the going and waiting lists with names and phone numbers.
23. When an organiser creates or changes a trip, the title must be 1 to 100 characters, places must be a whole number from 1 to 500, and the start time must be a valid UTC time that is in the future when the trip is created, otherwise the club answers 400 with a message such as "places must be a whole number from 1 to 500."
24. Each person who is going gets one reminder 24 hours before the trip starts, with the subject "Reminder: Lake District Ridge Walk is tomorrow at 08:00 UTC", and people who are waiting get no reminder.
25. When someone signs up less than 24 hours before the start, that person gets only the confirmation email, and no late reminder is sent for that signup.
26. When an organiser changes a trip's title or start time, everyone going or waiting is emailed "Trip changed: Lake District Ridge Walk is now Sat 8 May 2027 08:00 UTC", the reminder moves to 24 hours before the new start, and if that moment has already passed the people going are sent their reminder straight away.
27. The email for a waiting person who gets a place says "A place has opened up" and differs from the "Trip changed" email, and organisers are not emailed about signups or dropouts.
28. Every email to a member names only the trip title and time and never shows another member's name, phone or email.
29. A member may be on trips that overlap in time, and there is no limit on how many trips one member can join.
30. Members cannot view or edit their own details or ask for deletion through the service for now, and an organiser removes a member on request.
31. When an email file cannot be written, the failure is logged and the server retries that email every 30 seconds until it is written.

## Round 1: how it is built

32. All trips, members, signups, waiting lists, sessions and reminder records are saved as JSON files under DATA_DIR, written to a temporary file then renamed with owner-only permissions (0600), so a crash or restart loses nothing and each reminder is marked sent so none goes twice or is missed.
33. Login tokens and session tokens are stored only as SHA-256 hashes, so the files do not hold usable tokens.
34. One server process on one machine is assumed, with a single lock around every change, and several servers sharing one DATA_DIR are not supported.
35. Each email is one JSON file in DATA_DIR/outbox/ with to, subject, body and kind, where kind is "login", "reminder", "promotion", "change", "cancelled" or "removed".
36. A background loop reads DATA_DIR/now.txt afresh every 0.5 seconds and sends due reminders, so each goes out within 2 seconds of its time without any request.
37. Storage and email sending each sit behind one small module, so a real database or mail service can replace them later without touching the trip rules.
38. The rule for lowering places, the 24-hour reminder lead, the 30-minute login link life, the 30-day session life and the 5-per-hour login limit are settings in one config block, and trips and members keep any extra fields so location, price or roles can be added later.
39. Email wording lives in one templates file in the code and organisers cannot edit it, outbox files are kept forever, and there are no webhooks and no /v1 prefix, only the paths in CONTRACT.md.
40. Events such as signups, promotions, emails written and errors are appended to DATA_DIR/club.log and also printed to stderr.

## Round 2: the walkthrough

41. When a place opens less than 24 hours before the trip starts, every member who was waiting at that moment gets the email "A place has opened up on Lake District Ridge Walk: accept it before someone else does", their status becomes "offered", and the offer stays open until someone accepts or the trip starts.
42. When two waiting members both try to accept the same place, the one who loses gets 409 with the message "Sorry, that place was taken by someone else" and stays on the waiting list in the same position.
43. When a member signs up with a guest and only one place is free, the member joins the waiting list for two places and the reply is {"status": "waiting", "position": 1}.
44. When the first person waiting needs two places and only one is free, the place goes to the next person who needs one, and the first person keeps their position.
45. When an organiser signs up a member with member_id on a full trip, that member joins the waiting list like anyone else and does not get a place over capacity.
46. When an organiser drops a member out with member_id, the same emails go out as for the member's own dropout, and the organiser is refused with 409 "This member is switched off." for a switched-off member or 409 "This trip has already started." for a started trip.
47. When an organiser switches a member off, that member is removed from every upcoming trip with their reminders cancelled and waiting people promoted in order, their name stays on past trips, and a later login request from their email gets the same silent 200 with no mail.
48. When an organiser adds a member whose email belongs to a switched-off member, that member is switched back on with the new details and the reply is 201 instead of 409.
49. When someone gets a place after their reminder time has passed, they get one reminder straight away, and when an organiser later moves the start time nobody gets a second reminder for that trip.

## Round 2: how it is built

50. The settings are in DATA_DIR/config.json, with defaults of timezone "UTC", reminder_days 2, reminder_hour 9, offer_cutoff_hours 24, link life 7 days, session life 90 days and 3 login requests an hour, and the file is re-read each time a setting is needed.
51. When config.json is missing or lacks a setting, the server uses the default for that setting and logs a warning, and it refuses to start only if the file is not valid JSON.
52. Each trip has a `contacts` list of email addresses that organisers set on POST /trips and PATCH /trips/{id}, and when the list is empty the reply_to of its emails is the email of the organiser who created the trip.
53. When the server is started with AUTH=header, the X-Member-Email header replaces the Bearer session on every call, and it logs the warning "AUTH=header is on: anyone can act as any member" at startup.
54. MAIL_SENDER names a Python module with a function send(to, subject, body, reply_to, kind), the default is the outbox-file writer, and each template is templates/<kind>.txt with the subject on the first line and {title} and {when} placeholders.
55. GET /log and GET /mail/failures are for organisers only and return the latest 200 entries as a JSON list, and times in emails look like "Sat 1 May 2027 08:00 BST" using the standard library zoneinfo.

## Round 3: the walkthrough

56. There are only two roles, member and organiser, and every organiser can manage every trip, so there are no trip leaders limited to their own trips and no treasurer role.
57. Members are told only by email, with no choice of SMS or push, and bounced mail is not reported back, so GET /mail/failures lists only emails the server itself could not write.
58. Trips carry no price, deposit or payment tracking, and the only extra detail a member gives at signup is the guest_name already described.
59. When a former member asks to be forgotten, an organiser calls POST /members/{id}/erase, which replaces that switched-off member's name, email and phone with "Former member" on past trips and keeps the trip's headcounts.

## Round 3: how it is built

60. GET /export, for organisers, returns one JSON document {"version": 1, "config": {...}, "members": [...], "trips": [...]} holding every member including switched-off ones and every trip including past and cancelled ones, each trip with its going list, its waiting list in order, its contacts and its guests, and leaving out sessions, login tokens, the log and the outbox.
61. When IMPORT_FILE points at an export file and DATA_DIR holds no data, the server loads that file on first start, and when DATA_DIR already holds data the server refuses to start with one plain line and a non-zero exit.
62. A README.md in the repository tells a new volunteer, in plain steps, how to edit DATA_DIR/config.json and restart, how to back up by copying DATA_DIR while the server is stopped and restore by copying it back, and how to read GET /mail/failures.
63. The server allows cross-origin calls from every address in the `allowed_origins` list in config.json (default: empty), builds login links from `login_url` in config.json (default: https://club.example/login), and runs one club per installation, so a second club runs its own server with its own PORT and DATA_DIR.

## Round 4: the walkthrough

64. When a member asks for a login link, the email has kind "login" and the body "Hi Mary, open this link to log in to the Walking Club: https://club.example/login?token=Xk3f9aQ2 The link works for 7 days. If you did not ask for it, you can ignore this email.", where "Mary" is the first word of the member's name.
65. When a member asks for a second login link while an earlier one is still valid, the earlier link keeps working until its 7 days are over.
66. When someone asks for a login link and the email is missing or has no @ in it, the club answers 400 with the message "Please give a valid email address."
67. When someone gives POST /login a token that is unknown or older than 7 days, the club answers 401 with the message "That login link is not valid or has expired. Ask for a new one."
68. When a call arrives with no session, a wrong session or a session older than 90 days, the club answers 401 with the message "Please log in again."
69. When a member who has been switched off uses a session they had before, the club answers the same 401 "Please log in again."
70. When a member calls something only organisers may do, the club answers 403 with the message "Only organisers can do that."
71. When a call names a trip or a member that does not exist, the club answers 404 with the message "There is no such trip." or "There is no such member."
72. When the body of a call is not valid JSON, the club answers 400 with the message "The request body must be valid JSON."
73. When a call goes to a path that does not exist, the club answers 404 "There is no such page.", and when the path exists but not for that method, 405 "That is not allowed here."
74. When an organiser adds a member without a name, the club answers 400 "A name is required.", and the phone number is optional and kept exactly as typed.
75. When an organiser adds a member, no welcome email is sent, and the organiser tells the new member to ask for a login link.
76. When an organiser adds back a switched-off member, the member returns with no upcoming trips, keeps their place on past trips, and is an organiser only if the new request says organiser true.
77. When an organiser switches off a member who is already switched off, the club answers 200 and changes nothing.
78. When an organiser switches off their own account while another organiser remains, the club allows it and their session stops working at once.
79. When an organiser calls POST /members/{id}/erase on a member who is still switched on, the club answers 409 "Switch this member off first."
80. When an organiser creates a trip, the reply is 201 {"id": 7} and the trip starts with the organiser who created it as its only contact.
81. When a trip start time is not a UTC time ending in Z, the club answers 400 "starts_at must be a UTC time like 2027-05-01T08:00:00Z."
82. When an organiser moves a trip's start time into the past, the club answers 400 "starts_at must be in the future."
83. When an organiser changes a trip that is cancelled, the club answers 409 "This trip has been cancelled.", and for a trip that has started, 409 "This trip has already started."
84. When an organiser sets contacts to someone who is not an active organiser, the club answers 400 "Contacts must be organisers."
85. When a contact organiser is switched off, that organiser is removed from the contacts of every trip.
86. When an organiser changes only the places or the contacts of a trip, nobody is emailed "Trip changed", and the same happens when title and start time are sent unchanged.
87. When an organiser cancels a trip that is already cancelled, the club answers 200, sends nothing and changes nothing, and for a trip that has started it answers 409 "This trip has already started."
88. The list of trips is ordered with the soonest trip first, and every trip is returned with its starts_at in UTC exactly as it was sent, such as 2027-05-01T08:00:00Z.
89. A trip counts a member with a guest as two in places_taken.
90. When a member views a trip, a going person is shown by first name and the first letter of the last name, like "Mary O.", and a person with only one name is shown as that name.
91. When a member views a trip, a going person who brings a guest is shown as "Mary O. +1" with no guest name, and organisers see the guest_name next to that person.
92. When a member signs up with a guest_name that is empty or only spaces, the club treats it as no guest.
93. When a member signs up with a guest_name longer than 60 characters, the club answers 400 "The guest's name must be 1 to 60 characters."
94. When a member signs up with a guest for a trip that has only 1 place in total, the club answers 409 "This trip has only 1 place, so there is no room for a guest."
95. When a member who is already on a trip signs up again with a different guest_name, the club answers 200 with their current status and changes nothing, so a guest can only be changed by dropping out and signing up again at the back.
96. When a member sends a member_id of someone else, the club answers 403 "Only organisers can sign up someone else."
97. When an organiser signs up or drops out a member_id that does not exist, the club answers 404 "There is no such member.", and for a switched-off member, 409 "This member is switched off."
98. When an organiser signs up a member, that member's email has the subject "You're going: Lake District Ridge Walk" and starts "The club has signed you up", and it says "waiting list" instead of "going" when the trip is full.
99. When a trip has been lowered below the number going and a member signs up, the member joins the waiting list in the usual way, and nobody is moved to going until the going count falls below the places.
100. When a member signs up and a place is free, the confirmation email has the subject "You're going: Lake District Ridge Walk", and when the trip is full the subject is "On the waiting list: Lake District Ridge Walk".
101. When someone ahead of a waiting member drops out, that member moves up one position and is not emailed about it.
102. When a member drops out, the reply is 200 {"status": "none"} and the member is emailed with the subject "You're off: Lake District Ridge Walk" and the line "You are no longer on Lake District Ridge Walk, Sat 1 May 2027 08:00 BST."
103. When a waiting member drops out, the same "You're off" email is sent and the other waiting members keep their order.
104. When a place opens inside the late window, the email to each waiting member has the subject "Place on offer: Lake District Ridge Walk" and kind "offer".
105. When a member signs up for a full trip while a place is on offer, the member joins the waiting list as "offered" and gets the same offer email.
106. When a second place opens while an offer is already open, nobody is emailed again and the offer stays open for every place still free.
107. When a member accepts an offer with POST /trips/{id}/accept and {}, the member takes the places they asked for, the reply is 200 {"status": "going"}, and the usual "You're going" email is sent.
108. When a member with a guest accepts and only one place is free, the club answers 409 "Only one place is free. Accept without your guest, or wait.", and the member can accept again with {"without_guest": true} to take one place and leave the guest off.
109. When a member accepts a trip where no place is on offer to them, the club answers 409 "There is no place on offer to you on this trip."
110. When a member accepts after the trip has started, the club answers 409 "This trip has already started."
111. When someone loses the race for a place, the "place taken" email has the subject "Place taken: Lake District Ridge Walk" and says "Someone else accepted the place. You are still on the waiting list at position 3."
112. When a member drops out while holding an offer, the member leaves the list as with any dropout and nobody else is emailed.
113. A reminder email has the subject "Reminder: Lake District Ridge Walk on Sat 1 May 2027 08:00 BST" and the line "If you can't come, please drop out as soon as you can so someone on the waiting list can take your place: log in at https://club.example/login and choose Drop out."
114. When a going member has a guest, the reminder adds the line "Tom is down as your guest."
115. Each person gets at most one reminder per trip, so a member who drops out and signs up again after their reminder was sent gets no second one.
116. Every email is plain text, begins "Hi Mary," and ends "The Walking Club", and its times are written like "Sat 1 May 2027 08:00 BST".
117. When a trip has several contacts, the reply_to of its emails is their email addresses joined with a comma and a space, and when there are none and club_contact is empty the reply_to is left out.
118. The reply_to of a login email is club_contact from config.json.
119. Each template in templates/ may use {title}, {when}, {name}, {guest}, {position} and {link}, and the server refuses to start with one plain line and a non-zero exit if a template file is missing or uses any other placeholder.
120. Each entry in GET /log has the form {"time": "2027-04-30T09:00:00Z", "event": "signup", "details": "member 12, trip 7, going"}, comes newest first, and never contains tokens.
121. Each entry in GET /mail/failures has to, subject, kind, the error text and the time, is not retried, and stays in the list for good.
122. When the club imports an export, nobody keeps a session, so every member asks for a new login link, and when the file is not a valid export the server refuses to start with one plain line and a non-zero exit.
123. When a browser from an allowed origin sends a preflight OPTIONS call, the club answers 204 and allows the Authorization, Content-Type and X-Member-Email headers.

## Round 5: how it is built

124. The server reads its environment settings PORT, DATA_DIR, ORGANISER_EMAIL, AUTH, MAIL_SENDER and IMPORT_FILE once at start, and AUTH takes "session" or "header" with the default "session".
125. MAIL_SENDER takes the name of an importable Python module, the default is "mail_outbox" (the outbox-file writer in the repository), and its send(message) function raises an exception when it cannot deliver.
126. The club's settings live in DATA_DIR/config.json, are read once at start, and a missing setting takes its default with a warning in the log.
127. The setting for how long a login link works is login_link_days, a whole number of days with the default 7.
128. The setting for how long a session lasts is session_days, a whole number of days with the default 90.
129. The setting for the login request limit is login_requests_per_hour, a whole number with the default 3.
130. The setting for who is told when a trip has an empty place close to the start is empty_place_alert_hours, a whole number of hours with the default 6.
131. A setting with the wrong type, for example a text where a number belongs, makes the server refuse to start with one plain line and a non-zero exit, the same as an unknown timezone.
132. Members, trips, signups, sessions, login tokens, reminder records, the log and the failed-mail list are kept as JSON files in DATA_DIR named members.json, trips.json, sessions.json, login_tokens.json, log.json and failures.json.
133. Every confirmed change is written to a temporary file, flushed to disk with fsync, renamed over the old file with mode 0600, and only then answered, so a killed server loses nothing it has confirmed.
134. Ids for members and trips are whole numbers that count up from 1 and are never reused.
135. Each outbox file is named with a six-digit counter and its kind, like 000042-reminder.json, and holds to, subject, body, kind and reply_to as a list of addresses.
136. Email wording lives in templates/<kind>.txt in the repository, and the kinds are login, confirmation, waitlist, organiser_confirmation, organiser_waitlist, dropout, promotion, offer, place_taken, change, cancelled, reminder and empty_place_alert.
137. The empty_place_alert email goes to every active organiser, and its kind is "empty_place_alert".
138. Every refused call has a body of exactly {"message": "That email is already a member."}, with the sentence for that refusal in place of the example.
139. POST /login/request answers 200 {"message": "If that address belongs to a member, a login link is on its way."} for members and non-members alike, including when no mail is sent because the hourly limit was reached.
140. GET /members is added for organisers only and answers 200 {"members": [{"id": 12, "name": "Mary O'Neil", "email": "mary@example.com", "phone": "07700 900123", "organiser": false, "active": true}]} with every member including switched-off ones, so organisers can find ids for contacts and for member_id.
141. DELETE /members/{id} answers 200 {"id": 12, "active": false}, because it switches the member off.
142. POST /members/{id}/erase answers 200 {"id": 12, "erased": true}.
143. GET /trips lists upcoming trips only unless the call ends with ?include_past=true, which adds trips that have started.
144. Every trip returned has the contract fields plus "cancelled" (true or false), "me" as {"status": "going", "position": null}, and "contacts" as a list of organiser member ids.
145. In "me", status is "going", "waiting", "offered" or "none", and position is the waiting number for "waiting" and "offered" and null otherwise.
146. For a member, a trip's "going" is a list of display names like "Mary O. +1" and "waiting_count" is a whole number, while "waiting" is left out.
147. For an organiser, each entry in "going" is {"member_id", "name", "phone", "guest_name"} with guest_name null when there is no guest.
148. For an organiser, each entry in "waiting" is {"member_id", "name", "phone", "guest_name", "offered"} where offered is true or false.
149. POST /trips/{id}/signup answers {"status": "going"}, {"status": "waiting", "position": 3} or {"status": "offered", "position": 3}, and an organiser adds "member_id" to the body to act for someone else.
150. POST /trips/{id}/dropout answers 200 {"status": "none"}, and an organiser adds "member_id" to the body to act for someone else.
151. PATCH /trips/{id} and POST /trips/{id}/cancel answer 200 with the whole trip as an organiser sees it.
152. Each GET /log entry is {"at": "2027-04-30T09:00:00Z", "by": "ann@example.com", "action": "signup", "member": "mary@example.com", "trip_id": 7}, where "by" is "system" for automatic actions and "member" and "trip_id" are null when they do not apply.
153. The log actions are login_request, login, trip_create, trip_change, trip_cancel, member_add, member_switch_off, member_erase, signup, dropout, promotion, offer, accept, reminder_sent, empty_place_alert and mail_failed.
154. Each GET /mail/failures entry is {"to", "subject", "kind", "error", "at"}, with "at" a UTC time like the log's.
155. GET /export answers {"version": 1, "config": {...}, "members": [...], "trips": [...], "log": [...], "failures": [...]}, where the log and failures hold every entry rather than the latest 200.
156. IMPORT_FILE loads that same document, restoring log.json and failures.json along with members and trips.
157. With AUTH=header, a call with an unknown or switched-off address in X-Member-Email gets the same 401 "Please log in again."
158. The allowed_origins list is matched against the Origin header exactly, and a matching origin is echoed back in Access-Control-Allow-Origin on every reply.
159. Trip rules (waiting order, offers, guests, reminders) sit in one module that only talks to storage and to the mail sender, so a database or mail service can replace either without touching them.
160. Tests use unittest with the standard library only, run with python3 -m unittest discover tests, and each test starts a real server on a free port with a fresh temporary DATA_DIR and moves the clock by rewriting now.txt.
161. The tests cover login and its limits, signup, waiting list and guests, the late-window offer race with simultaneous accepts, reminders arriving within 2 seconds, switching off and erasing members, a server killed with SIGKILL and restarted, export and import round trip, bad config refusals, AUTH=header and CORS.
