# The proposal, as the client read it

## Round 1: the walkthrough

1. When a member asks for a login link, the server emails them a message titled "Your club login link" containing https://club.example/login?token=..., and that link works for 30 minutes and only once.
2. When an email address that is not a member asks for a login link, the server gives the same 200 answer as for a member and sends nothing.
3. When the same address asks for more than 5 login links in one hour, the server answers 429 with "Too many login requests, try again in an hour" and sends nothing.
4. Once logged in, a member stays logged in for 30 days before they must ask for a new link.
5. An organiser adds a member with name, email and phone, and can make anyone an organiser or remove that status with PATCH /members/{id}.
6. When an organiser removes or demotes the only remaining organiser, the server refuses with 409 "The club needs at least one organiser", and organisers may otherwise remove or demote themselves.
7. Email addresses are unique regardless of capital letters, so adding "Ann@Example.com" when "ann@example.com" exists is refused with 409 "A member with this email already exists".
8. Members cannot edit their own details, and organisers make any corrections to names, phones and emails.
9. When an organiser creates a trip such as "Ridgeway Day Walk" starting 2027-05-01T08:00:00Z with 12 places, the server requires a title, a start in the future and 1 to 500 places, and otherwise answers 400 with a plain message.
10. The trip list shows every trip, past and cancelled included, sorted by start time, with cancelled ones marked "cancelled": true, with no filters or paging.
11. Each trip in the list also carries the asking member's own status, such as {"status": "waiting", "position": 2}, and that position drops by one whenever someone ahead of them leaves.
12. Members see only how many places are taken, such as 9 of 12, while names and phones of going and waiting people are shown to organisers only.
13. When a member signs up for a trip with a free place, they are going and receive an email "You're going on Ridgeway Day Walk".
14. When a member signs up for a full trip, they join the waiting list and receive an email "You're number 3 on the waiting list for Ridgeway Day Walk".
15. When a member signs up for a trip they are already on, the server answers 200 with their current status and sends no second email.
16. When a member drops out of a trip they are not on, the server answers 200 and changes nothing.
17. When a going member drops out of a full trip, the first waiting person automatically gets the place with no confirmation step and is emailed "A place has opened up, you're now going on Ridgeway Day Walk".
18. When the others on the waiting list move up one position after a dropout, they are not emailed.
19. When a member who dropped out signs up again, they go to the back of the waiting list or take a free place if one exists.
20. The waiting list is strictly first come, first served, with no cap on its length and no priority or limits per member.
21. When a member tries to sign up for or drop out of a trip that has already started or been cancelled, the server refuses with 409 "This trip has already started" or "This trip is cancelled", and before the start there is no cutoff.
22. Organisers can sign themselves up like any member, but they cannot sign other members up or remove them from a trip in this version.
23. When an organiser raises the places from 12 to 15, the next three waiting people get places in order and are each emailed.
24. When an organiser lowers the places below the number already going, such as 8 with 10 going, the server refuses with 409 "Cannot reduce to 8 places while 10 people are going".
25. When an organiser changes a trip's title or start time, everyone going or waiting is emailed "Ridgeway Day Walk has changed" with the new details, and the reminder moves to the new time.
26. When an organiser cancels a trip, everyone going or waiting is emailed "Ridgeway Day Walk is cancelled" and further signups are refused.
27. Every trip sends its reminder 24 hours before the start to going members only, with the subject "Reminder: Ridgeway Day Walk starts tomorrow".
28. When a trip is already inside the 24 hour window because of a late signup, a new trip, a reschedule or a clock jump, the reminder is sent immediately and never more than once per person per start time.
29. When an organiser removes a member, the member's places and waiting spots are released, freed places go to the next waiting people with emails, their sessions and login links stop working at once, and their name, email and phone are erased while an anonymous record stays.
30. Only the member concerned is emailed, organisers receive no copies, and the organiser's going and waiting lists show only the current state with no history export.

## Round 1: how it is built

31. All trips, signups, waiting lists, members, sessions, login tokens and sent-reminder records are kept as JSON files under DATA_DIR, each written to a temporary file and renamed so a crash never leaves half a file.
32. Login tokens and session ids are random 32-byte values stored only as hashes, with lifetimes set by LOGIN_LINK_MINUTES (default 30) and SESSION_DAYS (default 30).
33. The first organiser is created from ORGANISER_EMAIL at first start, and PORT, DATA_DIR and ORGANISER_EMAIL are the required settings.
34. Each email is written as one JSON file in DATA_DIR/outbox/ with to, subject, body and kind, using kinds such as "login", "reminder", "going", "waiting", "promoted", "changed" and "cancelled".
35. When writing an email fails, the signup still succeeds and the email is placed in a pending queue on disk that is retried every 30 seconds.
36. A background thread checks the clock every 0.5 seconds, reading now.txt afresh, and records each reminder sent per member and start time so a restart never repeats or misses one.
37. The server is one threaded process with a single lock around all changes, serving about 200 members for one club on 127.0.0.1 with TLS and the club.example name handled by a proxy in front.
38. Trips and members accept and return extra fields such as "meeting_point" unchanged, and only the member and organiser roles exist.
39. Email wording lives in code as one function per kind and only email is supported, so a new kind of message is one new function.
40. A log line for every email, signup, dropout and error is appended to DATA_DIR/log.jsonl, and the log, trips and outbox are kept indefinitely, while tests cover promotion, place changes, reminder timing through now.txt, restart, rate limiting and member removal.

## Round 2: the walkthrough

41. When a place opens on a trip that starts more than 24 hours from now and the first waiting person needs two places because they bring a guest but only one place is free, the server skips that person, gives the place to the next waiting person who fits, and the skipped person keeps their position at the front of the queue.
42. When a place opens within 24 hours of the start, the server emails everyone on that trip's waiting list "A place has opened on Ridgeway Day Walk, accept it before someone else does", and the first of them to call POST /trips/{id}/accept gets it.
43. Each offer within the last 24 hours has no time limit of its own and stays open until someone accepts or the trip starts, and if nobody accepts, the place simply stays free.
44. When a member who is not on the waiting list, or who is too late, calls accept, the server answers 409 with the message "That place has already been taken".
45. When a waiting member who needs two places because of their guest calls accept and only one place is free, the server answers 409 with the message "This place is too small for you and your guest" and keeps them on the waiting list.
46. A member adds one guest by sending guest_name when signing up, for example {"guest_name": "Tom Brown"}, and the guest takes a second place both when going and when waiting.
47. When a member who is going with a guest wants to add, change or remove the guest, they drop out and sign up again, and the server offers no other way to change a guest.
48. When a member drops out, their guest drops out with them, and both places are freed.
49. In places_taken a guest counts as one place, so a member with a guest counts as 2, and the organiser's going list shows the guest as "guest_name" on the member's entry.
50. When an organiser signs a member up with member_id in the body, the member follows the same waiting-list rules as anyone else, so a full trip puts them on the waiting list and nobody is forced in.
51. When an organiser signs up or removes a member on a trip that has started or been cancelled, the server refuses with the same 409 messages as for members, and the member is emailed either way.
52. When an organiser lowers the places below the number going, no one is emailed, and waiting people get a place only once the number going falls below the new number of places.
53. When an organiser switches a member off, the member's places on future trips are released, the waiting list moves up and freed places are offered as usual, and their past signups stay exactly as they were.
54. When a switched-off member asks for a login link, the server gives the same quiet 200 and sends nothing, and an organiser can switch the member back on with PATCH /members/{id} {"active": true}.
55. A member sees the going list as short names such as "Mary O." with no phones and no emails, guests are shown as "Mary O. +1" without the guest's name, and the waiting list shows nothing beyond the member's own position.

## Round 3: the walkthrough

56. This service is for one club only, so one install holds one set of members, organisers and settings, and a second club would run its own separate install.
57. When the screens are built, the service accepts calls from any web address in a browser and from a mobile app or another system, because every call carries the same Authorization: Bearer session header.
58. Reminders, offers and changes go by email only in this version, and members cannot opt out of reminders or choose which messages they get.
59. Trips have only a title, start time, places, contacts and an optional guest in this version, so there is no fee, deposit, signup deadline, minimum number, walk grade or limit on who may join.
60. When an organiser adds the existing 200 members, they send each one to POST /members, and there is no spreadsheet upload or bulk change in this version.
61. Members who are switched off are kept until an organiser asks for them to be erased, and when a member asks for their data to be deleted, an organiser sends DELETE /members/{id}, which erases that member's name, email and phone and keeps an anonymous record on past trips.
62. Reminder timing is set club-wide in DATA_DIR/config.json with reminder_days 2 and reminder_hour 9, the club time zone is Europe/London, and every trip uses the same reminder settings.
63. Organisers take everything with them through GET /export, which returns all members, trips, signups and history as one JSON document, and old trips and logs are kept forever and never purged.

## Round 4: the walkthrough

64. When someone asks for a login link, the server ignores capital letters and spaces around the email address, so " Ann@Example.com " finds ann@example.com.
65. When a login request has no email or one without an @, the server answers 400 with the message "Please give your email address".
66. The login email is plain text and reads "Hello Mary, use this link to log in to the club: https://club.example/login?token=... It works for 7 days. If you didn't ask for it, you can ignore this email."
67. When someone sends a login token that is unknown, or belongs to a switched-off member, POST /login answers 401 with the message "This login link is not valid, please ask for a new one".
68. When a member asks for a new login link, the older links keep working until their own 7 days are up.
69. When a call has no session, an unknown session or an expired session, the server answers 401 with the message "Please log in again".
70. When a member whose account has been switched off uses a session they already had, the server answers 401 with the message "This account is switched off".
71. When a member calls something only organisers may do, the server answers 403 with the message "Only organisers can do this".
72. When an organiser adds a member, the name and an email containing an @ are required, the phone may be empty, and otherwise the server answers 400 with the message "A member needs a name and an email address".
73. When a call names a trip or a member that does not exist, the server answers 404 with the message "No such trip" or "No such member".
74. When a request body is not valid JSON, the server answers 400 with the message "The request was not valid JSON".
75. When an organiser creates a trip without naming contacts, the contacts are just that organiser, and naming an id that is not an organiser is refused with 400 "Contacts must be organisers".
76. When an organiser changes a trip's start to a time in the past or its places outside 1 to 500, the server refuses with 400 "The trip must start in the future" or "Places must be between 1 and 500".
77. When an organiser changes or cancels a trip that has already started, the server refuses with 409 "This trip has already started", and for a cancelled trip with 409 "This trip is cancelled".
78. The trip list leaves out trips whose start has passed unless the call adds ?past=true, and then shows them as well, newest first.
79. A cancelled trip that has not started yet stays in the default list, marked "cancelled": true, so members can see it was called off.
80. When the asking member is not on a trip, that trip's own status in the list reads {"status": "none"}.
81. A going member sees the going list with each person as first name plus the first letter of the surname and a full stop, so "Mary O'Brien" shows as "Mary O.", and a person with only one name shows as that name.
82. When a member signs up with a blank guest_name, the server treats it as no guest.
83. When a guest_name is longer than 100 characters, the server refuses with 400 "The guest's name is too long".
84. When a member with a guest signs up and only one place is free, the member goes on the waiting list at the back with the guest, and the free place stays open for the next single signup.
85. That member's "You're number 2 on the waiting list for Ridgeway Day Walk" email adds "You asked to bring a guest and only one place is free. You can take it without your guest if you accept it when it is offered."
86. When a member who is already waiting signs up again with a different guest_name, the server replaces the guest and keeps their position.
87. When a going member signs up again with a guest_name and no place is free for the guest, the server refuses with 409 "There is no free place for your guest" and leaves their booking as it was.
88. When a member drops out of a trip they are on, they are emailed "You've dropped out of Ridgeway Day Walk", and nobody is emailed when they were not on it.
89. When a place frees on a trip that is more than 2 days... [replaced]
90. When a member takes a single free place without their guest after being offered it, they are emailed "You're going on Ridgeway Day Walk" with the line "Your guest was not included because only one place was free".
91. When someone calls accept on a trip that starts more than 24 hours away, the server refuses with 409 "Places on this trip are given out automatically".
92. When two waiting members call accept at the same moment for the last place, one gets 200 {"status": "going"} and the other gets 409 "That place has already been taken".
93. When two places open at once within the last 24 hours, everyone waiting is offered them and the first two to accept get the places.
94. When a place opens again after an earlier offer, everyone still waiting gets a fresh offer email.
95. The "place gone" email says "The place on Ridgeway Day Walk has been taken" and goes once to each person who was offered it and did not get it.
96. When a trip has a free place and 6 hours before its start arrives, every organiser is emailed "Place still empty on Ridgeway Day Walk", once per start time.
97. When a place is still free because nobody fits it and the trip is already inside 6 hours of the start, that same alert is sent straight away.
98. When an organiser signs someone up or removes them with member_id in the body, a member who is switched off is refused with 409 "That member is switched off".
99. When a member sends member_id for someone else, the server refuses with 403 "Only organisers can act for other members".
100. When an organiser removes a member from a trip, the member is emailed "You've been removed from Ridgeway Day Walk by the organisers" and the next waiting people are offered the place as usual.
101. When an organiser signs a member up, the member's email is "An organiser has signed you up" for Ridgeway Day Walk, followed by their status, going or their waiting position.
102. When a trip has more people going than places, a new signup goes on the waiting list at the next position and places_taken may show more than places.
103. Each entry in GET /log has the trip, who changed it, the time, the old number of places and the new one, and only organisers may read it, newest first.
104. The "Ridgeway Day Walk has changed" email lists the old and new title and start time, written in club time such as "Saturday 1 May 2027, 09:00".
105. When an organiser changes only the places or only extra fields, the going members are not emailed.
106. When an organiser moves a trip's start, going members get a reminder again for the new start time even if they were reminded for the old one.
107. The reminder email says "Hello Mary, Ridgeway Day Walk starts on Saturday 1 May 2027 at 09:00. If you can't come, please drop out so someone on the waiting list can have your place: https://club.example/trips/12".
108. When a going member has a guest, the reminder also says "Your guest Tom Brown is down for the second place".
109. Every email to a member is plain text and ends with "The Walking Club", and its reply_to lists the email addresses of the trip's contacts who are still switched on.
110. When an organiser cancels a trip that is already cancelled, the server refuses with 409 "This trip is cancelled".
111. When an organiser switches off the only remaining organiser, the server refuses with the same 409 "The club needs at least one organiser".
112. When an organiser calls DELETE /members/{id}, the server switches that member off, answers 200, and does not email them.
113. Past trips show a switched-off member by their real name in the organiser's lists and as "Mary O." to members.
114. GET /export is for organisers only, and a member who calls it gets 403 "Only organisers can do this".
115. GET /export includes switched-off members, every trip with its going and waiting lists, the guests, and the log.
116. GET /mail/failures lists each email still waiting to be sent with to, subject, kind, when it first failed and the last error, and an entry disappears once the email is written.
117. Every refusal is JSON of the form {"message": "..."} in plain English with no codes or stack traces.
118. When DATA_DIR/config.json does not exist, the server writes it on first start with reminder_days 2, reminder_hour 9 and empty_place_alert_hours 6.

## Round 5: how it is built

119. The server reads PORT, DATA_DIR and ORGANISER_EMAIL from the environment and refuses to start with a plain message if any of the three is missing.
120. The environment setting AUTH takes "token" or "header", defaults to "token", and with "header" the server identifies the caller by the X-Member-Email header and accepts no Bearer session.
121. The environment setting MAIL_SENDER takes "file" or a Python reference such as "mypackage.mymodule:send", defaults to "file", and a custom function is called with one dict holding to, subject, body, kind and reply_to.
122. The environment setting IMPORT_FILE is a path to a JSON file in the same shape as GET /export, it is read only at the first start when DATA_DIR holds no members yet, and it is ignored on every later start.
123. The club settings live in DATA_DIR/config.json, which the server writes on first start, and a changed value is picked up on the next start.
124. The first start writes config.json with "reminder_days": 2, "reminder_hour": 9, "empty_place_alert_hours": 6, "late_window_hours": 24, "claim_hours": 24, "login_link_days": 7, "session_days": 90, "login_requests_per_hour": 3, "timezone": "Europe/London" and "club_contact" set to the value of ORGANISER_EMAIL.
125. The old settings LOGIN_LINK_MINUTES and SESSION_DAYS are not used, and the login link and session lifetimes come only from login_link_days and session_days in config.json.
126. The server adds GET /members, which only organisers may call and which answers 200 {"members": [...]} with every member including switched-off ones.
127. The server adds GET /members/{id}, which only organisers may call and which answers 200 with one member.
128. A member, wherever it is returned to an organiser, has the fields id, name, email, phone, organiser and active.
129. POST /members answers 201 {"id": ...} and PATCH /members/{id} accepts any of name, email, phone, organiser and active and answers 200 with the updated member.
130. POST /login/request always answers 200 {"message": "If that address belongs to a member, a login link is on its way."}.
131. Each trip in GET /trips has, besides the contract fields, cancelled (true or false), contacts (a list of organiser ids), starts_at_local (club time such as "2027-05-01 09:00") and my_status (such as {"status": "going"}, {"status": "waiting", "position": 2} or {"status": "none"}).
132. GET /trips/{id} asked by a member has the same fields as the list plus going, a list of {"name": "Mary O."} or {"name": "Mary O. +1"} entries, and no waiting list.
133. GET /trips/{id} asked by an organiser has going and waiting entries of the form {"member_id", "name", "phone", "guest_name"}, with guest_name null when there is no guest and the real full name shown even for switched-off members.
134. POST /trips/{id}/accept answers 200 {"status": "going"} and adds "guest_dropped": true when the member took the place without their guest.
135. POST /trips/{id}/signup and POST /trips/{id}/dropout take an optional member_id, and the dropout answer is 200 {"status": "none"}.
136. A member who has been offered a place but not yet accepted still shows as {"status": "waiting", "position": n} in every reply.
137. Every refused call answers JSON of exactly the form {"message": "..."}, where the message is a full English sentence of at least four words ending in a full stop and nothing else is in the body.
138. The 404 messages are "No such trip exists." and "No such member exists." so that they meet the four-word rule.
139. GET /log answers 200 {"entries": [...]}, newest first, each entry having at (UTC time), by (member id), action, member (member id acted for, or null), trip_id and, for place changes, old_places and new_places.
140. The log action words are "signup", "dropout", "accept", "remove", "places_changed", "trip_created", "trip_changed", "trip_cancelled", "member_switched_off" and "member_switched_on".
141. GET /export answers 200 {"members": [...], "trips": [...], "log": [...], "failed_mail": [...]}, where each trip carries its going and waiting lists with guest_name and each member includes the active flag.
142. GET /mail/failures answers 200 {"failures": [...]}, each entry having to, subject, kind, first_failed_at and last_error.
143. All data is kept as JSON files under DATA_DIR: members.json, trips.json, sessions.json, login_tokens.json, reminders_sent.json, offers.json and config.json, plus log.jsonl, the outbox/ folder and the mail_pending/ folder.
144. Each JSON file is written to a temporary file in the same folder, flushed to disk and renamed over the old one, and a signup, dropout or accept is saved before the server answers.
145. Login tokens and session ids are 32 random bytes, shown to the caller in hex, and only their SHA-256 hashes are stored.
146. Login requests are counted per lower-cased, trimmed address, including addresses that are not members, and the fourth in an hour gets the same 200 answer as the others but no email.
147. Each outbox file is named with the time and a random id, such as 20270429T090000Z-3f9a1c.json, and holds to, subject, body, kind and reply_to, with reply_to a list of addresses.
148. A mail that fails to write goes to DATA_DIR/mail_pending/ as one JSON file that adds first_failed_at and last_error, and a retry thread rewrites it into outbox/ every 30 seconds and deletes the pending file on success.
149. The mail kinds are "login", "reminder", "going", "waiting", "offer", "promoted", "place_gone", "dropped", "removed", "signed_up_by_organiser", "changed", "cancelled" and "empty_place".
150. Email wording lives in the templates/ folder at the repository root as one file per kind, such as templates/going.txt, whose first line is "Subject: ...", followed by a blank line and the body, with placeholders written like {name}, {trip_title} and {starts_at_local}.
151. Every email body ends with the line "The Walking Club" and is added by the sender code, not by each template.
152. Offers to a waiting pair are recorded in offers.json with the trip id, member id, time offered and claim_hours deadline, and a pair is offered one at a time as claim_hours allows.
153. Any new offer or a decision that leaves a place free is worked out inside the single lock, so two accepts for the last place are decided in the order they take the lock.
154. The timer thread, which also sends reminders and empty-place alerts, records each in reminders_sent.json under the key of member id and start time so a restart never repeats one.
155. The tests use Python unittest, live in tests/ and run with python3 -m unittest, starting a real server with a temporary DATA_DIR and moving the clock by rewriting now.txt.
156. The tests cover login and its limits, promotion and offers, guests, simultaneous accepts, place changes, reminder and alert timing, kill and restart, mail failure and retry, switching members off, export, import, and the shape of every refusal.
