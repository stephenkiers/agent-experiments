# The proposal, as the client read it

## Round 1: the walkthrough

1. When a member enters their email on the login screen, the club sends them an email with the subject "Your Walking Club login link" containing a link like https://club.example/login?token=abc123.
2. When an email address that belongs to no member asks for a login link, the club answers 200 exactly as it would for a member and sends nothing, so nobody can find out who belongs.
3. A login link can be used once and stops working 30 minutes after it was sent, and a used or expired link is refused with 401 {"error": "This login link is no longer valid"}.
4. After logging in, a member stays logged in for 30 days and then has to ask for a new link.
5. When one email address asks for a sixth login link within an hour, the club refuses with 429 {"error": "Too many login requests, try again later"} and sends nothing.
6. Email addresses are compared without regard to capital letters, so Ann@Example.com and ann@example.com are the same member, and adding a member whose address is already in use is refused with 409 {"error": "A member with this email already exists"}.
7. An organiser can make another member an organiser by sending "organiser": true, can later demote or remove any organiser including themselves, and the last remaining organiser cannot be demoted or removed (409 {"error": "The club needs at least one organiser"}).
8. Organisers are members too and sign up for trips like anyone else, and the club has only these two roles, member and organiser.
9. A member can see their own name, email and phone on GET /me, and only an organiser can change a member's details.
10. The trip list shows every trip that has not started yet, including cancelled ones marked "cancelled": true, hides trips that have already started, and has no filtering or paging.
11. Each trip shown to a member carries "my_status" with the value "going", "waiting" with a "position", or "none", and a waiting position drops by one whenever someone ahead leaves.
12. A member sees only how many places are taken (for example 8 of 12), while an organiser also sees the names and phone numbers of everyone going and waiting.
13. When a member signs up and a place is free, the answer is {"status": "going"} and the member gets an email with the subject "You're going on Ridge Walk".
14. When a member signs up for a full trip, the answer is {"status": "waiting", "position": 3} and the member gets an email with the subject "You're on the waiting list for Ridge Walk (position 3)".
15. When a member signs up for a trip they are already on, the answer is 200 with their current status and no second email, and when a member drops out of a trip they are not on, the answer is 200 and nothing changes.
16. The waiting list is strictly first come, first served with no priority, no limit per member and no cap on its length, and a member who dropped out and signs up again joins at the back.
17. When a going member drops out of a full trip, the first person waiting automatically gets the place with no confirmation step and receives an email with the subject "A place has opened: you're going on Ridge Walk".
18. When someone moves up the waiting list without yet getting a place, they get an email with the subject "You're now number 2 on the waiting list for Ridge Walk".
19. When an organiser raises the places of a trip, the waiting people are promoted in order straight away and each gets the same "you're going" email.
20. When an organiser lowers the places of a trip below the number already going, the change is refused with 409 {"error": "12 people are already going; remove some first"} and nobody is moved.
21. A trip must have between 1 and 500 places and a start time in the future, and anything else is refused with 400 and a message naming the problem.
22. When a member tries to sign up for or drop out of a trip that has already started or been cancelled, the club refuses with 409, and until the start time there is no cutoff and no late-dropout rule.
23. When an organiser cancels a trip, everyone going or waiting gets an email with the subject "Cancelled: Ridge Walk", and any later signup is refused with 409.
24. When an organiser changes the title or start time of a trip, everyone going or waiting gets an email with the subject "Changed: Ridge Walk" giving the new details, and the reminder moves to the new start time.
25. Every person going on a trip gets one reminder 24 hours before the start with the subject "Reminder: Ridge Walk starts tomorrow", the same for all trips, and people on the waiting list get none.
26. When a trip is created, rescheduled or signed up to inside the 24-hour window, or the clock jumps past the reminder time, the reminder is sent immediately and only once for each person, and never for a trip that has already started.
27. An organiser can sign a member up by sending {"member_id": 12} to the signup call and can drop a member out the same way, and that member gets the usual email for what happened.
28. When an organiser removes a member, the club drops them from every trip, frees their places, promotes waiting people with emails, cancels their sessions and login links at once, and erases their name, email and phone.
29. Organisers receive no emails about signups or dropouts, because the going and waiting lists on each trip are enough.

## Round 1: how it is built

30. All data (members, trips, signups, waiting order, login tokens, sessions, sent-reminder marks) is kept in one SQLite file at DATA_DIR/club.db, written before each reply, so a restart loses nothing and a single process handling one request at a time is enough for one club of 200 members.
31. Login tokens and session tokens are random 32-byte values stored only as hashes, and every call except login carries them as Authorization: Bearer.
32. Each email is written as one JSON file in DATA_DIR/outbox/ with to, subject, body and kind ("login", "reminder", "waiting", "promoted", "changed", "cancelled" or "removed"), and the wording lives in code behind one send function so other kinds or channels can be added later.
33. When an outbox file cannot be written, the signup or change still succeeds, the email is held in the database and retried every 10 seconds until it is written.
34. A background thread rereads DATA_DIR/now.txt every second and sends due reminders, recording each one in the database so that none is sent twice or missed after a restart.
35. The club keeps trips, signups and outbox files indefinitely, there is no history export and no cleanup, and a copy of club.db is the backup and the way to restore.
36. The settings are PORT, DATA_DIR and ORGANISER_EMAIL, plus optional LOGIN_TTL_MINUTES=30, SESSION_TTL_DAYS=30, REMINDER_HOURS=24 and LOGIN_LIMIT_PER_HOUR=5.
37. The server listens only on 127.0.0.1 and leaves TLS and the public https://club.example name to a proxy in front.
38. Unknown extra fields on members and trips, such as meeting point or cost, are stored and returned unchanged so they can be added later without changing the server.
39. One line per email sent, signup, dropout and error is appended to DATA_DIR/server.log and kept forever, and the tests, which move the clock through now.txt, cover login, full and waiting trips, promotion, reminders, restarts and the refusals above.

## Round 2: the walkthrough

40. In the last 24 hours before a trip (late_window_hours = 24), when a place is freed or an organiser raises the places, every member on the waiting list gets an email with the subject "A place has opened on Ridge Walk: accept it now", and the offer stays open until someone accepts or the trip starts, and members already going or who just dropped out are not emailed.
41. When a member who is waiting sends POST /trips/{id}/accept and a place is free, they get {"status": "going"}, and when they are too late they get 409 {"error": "That place has already been taken"} and stay waiting in the same position, and an organiser can accept for a member by sending {"member_id": 12}.
42. When nobody accepts an offered place before the trip starts, the seat stays empty and nobody is emailed about it.
43. When an organiser lowers the places below the number going, nobody is removed and nobody is promoted or offered a place until the number going falls below the new places number.
44. late_window_hours is the 24-hour limit after which freed places are offered instead of given automatically, and guest_limit is only reserved in the config for now, so there are no guests and the server ignores it until the committee decides.
45. When an organiser moves a trip's start time, the trip follows the rules for its new time, so if the new time is inside the last 24 hours and a place is free, everyone waiting gets the "A place has opened" offer email, and people who already got a reminder get only the "Changed: Ridge Walk" email and no second reminder.
46. Reminders go only to members who are going, never to those waiting or offered, and if the server was down or the clock jumped forward at the reminder time the reminder is sent late as long as the trip has not started, and if the clock moves backwards nothing is sent twice.
47. Past trips are listed with GET /trips?past=true, where a member sees only past trips they were going on, an organiser sees all of them, cancelled trips are shown in both lists marked "cancelled": true, and a member who went sees the others as "Mary O." (a single name is shown as just "Mary"), and the `me` field on each trip is enough, so there is no separate "my trips" call.
48. A removed member is still named on past trips for organisers with "removed": true, asking for a login link as a removed member sends nothing and looks the same as for an unknown address, no email is sent about the removal, and when an organiser adds the same email again the old member record is switched back on with its history and all old login links stay dead.

## Round 2: how it is built

49. DATA_DIR/config.json holds timezone ("Europe/London", an IANA name with daylight saving), reminder_days (2), reminder_hour (9), late_window_hours (24), guest_limit (0), club_contact ("secretary@club.example"), login_ttl_days (7), session_ttl_days (90) and login_limit_per_hour (3), and a missing file or missing key uses these defaults with a warning in server.log, an invalid value stops the server from starting, unknown keys are kept and ignored, the file is reread on every use so changes apply live including to trips already scheduled, and only someone with file access can change it.
50. Email wording lives in templates/<kind>.txt with the placeholders {title}, {starts_at}, {position} and {club_contact}, and a missing template file or an unknown placeholder falls back to the built-in default wording with a warning in server.log, and club_contact appears in the footer of every email and in the drop-out instructions of the reminder.
51. GET /export is for organisers only and returns one JSON file with "version": 1 containing members including removed ones, trips, signups, waiting order, sent-reminder marks and outbox records but no login tokens or sessions, and starting with IMPORT_FILE refuses to run if DATA_DIR already contains club.db.
52. A new login link does not cancel older links, POST /login allows 10 failed token attempts per hour per client address and then answers 429, and any organiser can make or demote other organisers, with the last-organiser rule still applying.
53. GET /mail/failures is for organisers only and lists the recipient, subject, kind and time of each email still waiting to be written without showing bodies, and an entry disappears once the email is written.
54. server.log records member ids instead of emails, names and phone numbers, rotates at 5 MB keeping 5 files, and the server copies club.db into DATA_DIR/backups/ every night at 03:00 club time and keeps the last 14 copies.

## Round 3: the walkthrough

55. When a member who has been removed asks for the club's data to be erased entirely, the secretary tells the member that the club keeps their name and past trips for its history, and erases the member's email address and phone number on request, so the club_contact address in the config is where such requests go.
56. When the club moves to another system, any organiser can take the full export with GET /export, and the club keeps no copy of it on the server beyond the club.db file and the nightly backups.
57. When a member goes on a trip, the club records only that they were going, and it does not record payments, deposits or who actually turned up.
58. When members are emailed, every email is in English and goes to the member's email address, because the club has no other language or text-message channel.

## Round 3: how it is built

59. Outgoing mail stays as outbox files written by the server, and a separate program run by the club can pick the files up and send them through a real mail service later, so the server itself never talks to a mail server.
60. The server answers calls from any web address by sending Access-Control-Allow-Origin: * and answering OPTIONS preflight calls with 204, and it still listens only on 127.0.0.1, so the proxy in front is what makes it reachable from outside the machine.
61. The server is built for the club's present size of about 200 members and a few dozen trips open at once, and it is not tuned for more than a few thousand members.
62. Login by emailed link stays the only way to sign in, and the tests cover only that.

## Round 4: the walkthrough

63. When someone calls any endpoint other than login without a valid session, the club answers 401 {"error": "Please log in again", "message": "Please log in again."}.
64. When a member calls an organiser-only endpoint such as POST /trips, the club answers 403 {"error": "Only organisers can do this", "message": "Only organisers can do this."}.
65. When a call names a trip or member that does not exist, such as GET /trips/999, the club answers 404 {"error": "No such trip"} or {"error": "No such member"}.
66. When someone asks for a login link with something that is not an email address, such as "ann", the club answers 400 {"error": "A valid email address is needed"}.
67. The login email reads: "Hello Ann, use this link to log in to the Walking Club: https://club.example/login?token=abc123 . It works for 7 days. Questions: secretary@club.example".
68. When someone sends POST /login with a token that is wrong, unknown or older than 7 days, the club answers 401 {"error": "This login link is not valid", "message": "This login link is not valid or has expired. Please ask for a new one."}.
69. When an organiser adds a member with POST /members, the member is created without any email, and they get in by asking for a login link like anyone else.
70. When an organiser adds a member without a name, the club refuses with 400 {"error": "A name is needed"}, and a missing phone is simply stored as empty.
71. When an organiser changes a member's details with PATCH /members/{id}, the new email is checked the same way as when adding, so an email already used by another member is refused with 409 {"error": "A member with this email already exists"}.
72. When a member is removed, anyone using one of their sessions gets 401 {"error": "Please log in again"} on the next call.
73. GET /me returns {"id": 7, "name": "Ann Smith", "email": "ann@example.com", "phone": "07700 900123", "organiser": false}.
74. When a member signs up for a trip and brings a guest, they send {"guest_name": "Tom Smith"}, the guest takes a second place, and the answer is the usual {"status": "going"}.
75. When a member who is going on a trip signs up again with a guest name, the guest is added if a place is free, and if no place is free the answer is 409 {"error": "No place free for a guest", "message": "Sorry, there is no place left for your guest."} and the member keeps their own place.
76. When a member signs up with a guest and only one place is free, the member and guest wait together as one entry, nobody takes the single place, and the answer is {"status": "waiting", "position": 1}.
77. When a member sends a guest name but guest_limit is 0, the club refuses with 400 {"error": "Guests are not allowed"}.
78. When a member sends a second guest name for the same trip in a way that would exceed guest_limit, the club refuses with 409 {"error": "Guest limit reached", "message": "Sorry, you can bring 1 guest on each trip."}.
79. When a member drops out of a trip, their guest drops out with them, and the member gets one email with the subject "You've dropped out of Ridge Walk".
80. When a member wants to drop only their guest, they send {"guest_only": true} to the dropout call and the guest's place is freed with no email to the member.
81. When a member who is waiting drops out, they leave the list, everyone behind moves up and gets the usual "You're now number 2" email, and the member gets "You've dropped out of Ridge Walk".
82. A member never gets an email addressed to their guest, because the club does not know the guest's email.
83. When a place is freed and the next person waiting has a guest who needs two places but only one is free, that entry is skipped and the next entry that fits is promoted, and the skipped entry keeps its position.
84. A trip's places_taken counts everyone with a place including guests, so 8 members and 2 guests make places_taken 10.
85. When a trip is over-full after an organiser cut the places, places_taken stays at the real number, for example 12 of 10, and the trip shows no free places.
86. When a trip is in its last 24 hours and a place is free while some people are waiting, a member who signs up that moment takes the place straight away if they are first, and the waiting people who accept later get the "already taken" refusal.
87. When a member in the last 24 hours has been emailed an offer, their `me` shows {"status": "offered"} with their position, and when no place is free any more it shows {"status": "waiting", "position": 2} again.
88. When a member sends accept on a trip that is not in its last 24 hours or when they are not waiting, the club refuses with 409 {"error": "Nothing to accept", "message": "Sorry, there is no place to accept on this trip."}.
89. When another member takes a place in the last 24 hours, the other waiting members are not emailed that the place is gone.
90. When a trip is still more than 6 hours away and has an empty place, no alert is sent, and when a trip is 6 hours away with a free place every organiser gets one email with the subject "Empty place on Ridge Walk: 2 places still free" and kind "alert".
91. The empty-place alert is sent once per trip start time, so moving the start time allows a new alert, and a cancelled trip never sends one.
92. When an organiser creates a trip less than 6 hours away, the empty-place alert goes out at once because all its places are still free.
93. When a member looks at a trip they are going on, the answer has "going": ["Mary O.", "Tom S. (guest of Ann S.)"] and the waiting list is not shown to them.
94. When a member looks at a trip they have no place on, the answer has only places and places_taken, with no names at all.
95. When an organiser looks at a trip, a guest appears in going as {"member_id": null, "name": "Tom Smith", "phone": "", "guest_of": 7}.
96. When an organiser signs up a member with {"member_id": 12}, the call counts as that member's own signup, and when the member_id does not exist the club answers 404 {"error": "No such member"}.
97. When a member sends a member_id in signup, accept or dropout that is not their own, the club refuses with 403 {"error": "Only organisers can do this"}.
98. When an organiser creates a trip with places 0 or 501, the club refuses with 400 {"error": "places must be between 1 and 500"}.
99. When an organiser creates a trip with a start time that is in the past or not like 2027-05-01T08:00:00Z, the club refuses with 400 {"error": "starts_at must be a future time like 2027-05-01T08:00:00Z"}.
100. When an organiser sets a trip's title to an empty text, the club refuses with 400 {"error": "A title is needed"}.
101. When an organiser changes or cancels a trip that is already cancelled or has started, the club refuses with 409 {"error": "This trip is cancelled"} or {"error": "This trip has already started"}.
102. When an organiser cancels a trip a second time, nothing changes and nobody is emailed, so the second call is refused with 409 {"error": "This trip is cancelled"}.
103. The "Changed: Ridge Walk" email reads: "Ridge Walk now starts on Saturday 1 May 2027 at 08:00 (Europe/London). Questions: secretary@club.example".
104. All times in emails are written in club time, like "Saturday 1 May 2027 at 08:00", while the API always uses UTC.
105. The reminder email reads: "Ridge Walk starts on Saturday 1 May 2027 at 08:00. If you can't come, please drop out so someone else can have your place. Questions: secretary@club.example".
106. When a member's guest is on the trip, the reminder to the member also names the guest, like "You and Tom Smith are going".
107. When a member who is offered a place in the last 24 hours is also the first to accept, the club gives them the place with the same "You're going on Ridge Walk" email as a normal signup.
108. When an organiser demotes another organiser with PATCH /members/{id} and {"organiser": false}, the demoted person's session stays valid but their organiser powers end at once.
109. When an organiser removes a member who is already removed, the club answers 200 and nothing changes.
110. When the GET /trips list is asked with ?past=true, the club returns trips that have started, newest first, and the normal list is soonest first.
111. When AUTH=header is set, every call is identified by X-Member-Email, an unknown or removed address gets 401 {"error": "Unknown member"}, and POST /login answers 404 {"error": "Login by link is switched off"} as well as POST /login/request.
112. When AUTH=header is set, the Authorization header is ignored.
113. When MAIL_SENDER names a module that cannot be imported or has no send function, the server refuses to start and prints the reason.
114. When MAIL_SENDER is set, outgoing mail goes only to that module and no outbox files are written, and when its send raises an error the mail is held, retried every 10 seconds and listed at GET /mail/failures.
115. When IMPORT_FILE points to a file that is missing or not a version 1 export, the server refuses to start and says which.
116. When config.json has a value like reminder_hour 25, the server refuses to start and the message names the key, such as "reminder_hour must be 0 to 23".

## Round 5: how it is built

117. Every refusal body is JSON of the form {"error": "<short text>", "message": "<plain full sentence>"}, and the status is 400 for a bad request, 401 for no valid login, 403 for the wrong role, 404 for something missing, 409 for a clash with the current state and 429 for a limit.
118. When a request body is not valid JSON, the server answers 400 {"error": "Bad request", "message": "Sorry, that request could not be read."}.
119. When a path or method does not exist, the server answers 404 {"error": "Not found", "message": "Sorry, we can't find that page."}.
120. When POST /login gets too many wrong tokens from one client address, the server answers 429 {"error": "Too many attempts", "message": "Too many attempts. Please try again later."}.
121. The environment variable AUTH takes "link" or "header", defaults to "link", and any other value stops the server from starting.
122. The environment variable MAIL_SENDER is unset by default, and unset means mail is written as outbox files.
123. The environment variable IMPORT_FILE is unset by default, and unset means the server starts with an empty club.db containing only the ORGANISER_EMAIL organiser.
124. DATA_DIR/config.json also holds the key "contacts_fallback" with no value of its own, so the empty-place alert falls back to club_contact as the client decided, and no further config keys are invented.
125. The config.json defaults are timezone "Europe/London", reminder_days 2, reminder_hour 9, late_window_hours 24, guest_limit 1, club_contact "secretary@club.example", login_ttl_days 7, session_ttl_days 90, login_limit_per_hour 3, empty_place_alert_hours 6 and claim_hours 24.
126. POST /login/request answers 200 {"ok": true} in every case where it is not refused for a malformed address, including unknown, removed and rate-limited addresses.
127. POST /login answers 200 {"session": "...", "member_id": 7, "organiser": false} and the same token can be used again until it is 7 days old.
128. GET /members is a new endpoint for organisers only, and it answers 200 {"members": [{"id", "name", "email", "phone", "organiser", "removed"}]} listing removed members too.
129. PATCH /members/{id} is for organisers only, takes any of name, email, phone and organiser, and answers 200 with the member in the same shape as one entry of GET /members.
130. DELETE /members/{id}, POST /trips/{id}/cancel and POST /login/request answer 200 {"ok": true} when they succeed.
131. POST /trips/{id}/dropout answers 200 {"status": "none"}, and POST /trips/{id}/accept answers 200 {"status": "going"} on success.
132. PATCH /trips/{id} answers 200 with the changed trip in the same shape as GET /trips/{id}.
133. POST /trips and PATCH /trips/{id} accept "contacts", a list of member ids of organisers, and a new trip with no contacts gets the creating organiser as its only contact.
134. Every trip also has "cancelled" (true or false), "contacts" for organisers only, and "me" for the member asking.
135. The "me" field is {"status": "going" | "waiting" | "offered" | "none"} with "position" when waiting or offered, "guest_name" when the member has a guest on that trip, and "claim_until" (a UTC time) when a pair has been offered a single place.
136. In GET /trips/{id} a member who has a place sees "going" as a list of {"name": "Mary O.", "guest_name": "Tom S."} with "guest_name" present only when that person has a guest, and a member without a place sees no "going" or "waiting" key at all.
137. In GET /trips/{id} an organiser sees entries in "going" and "waiting" shaped {"member_id", "name", "phone", "guest_name" (null when none), "removed" (true or false)}, and entries in "waiting" also carry "offered" (true or false).
138. The "me.status" value "offered" is shown only while a place is free and the member has been emailed the offer, and it reverts to "waiting" when the place is taken.
139. A refused accept for someone who is not waiting, or who is too late, answers 409 {"error": "Place gone", "message": "Sorry, that place has already been taken."}.
140. GET /mail/failures answers 200 {"failures": [{"to", "subject", "kind", "queued_at"}]} with queued_at as a UTC time and no bodies.
141. GET /organiser-log is a new endpoint for organisers only, and it answers 200 {"entries": [{"at", "organiser_id", "action", "target"}]} oldest first.
142. The organiser log records one entry per organiser action, with action being one of member_added, member_changed, member_removed, trip_created, trip_changed, trip_cancelled, signup_for_member, dropout_for_member or accept_for_member, and target being the member id or trip id affected.
143. The mail kinds beyond the contract are "going", "waiting", "promoted", "offer", "gone", "changed", "cancelled", "dropout", "removed" and "alert", and each has one template file.
144. Each templates/<kind>.txt file starts with its subject on the first line, then one blank line, then the body, and these files are read once at start.
145. Besides {title}, {starts_at}, {position} and {club_contact}, templates may use {name} for the member's first name and {free_places} for the number of free places.
146. GET /export answers 200 with one JSON object whose keys are "version", "members", "trips", "signups", "waiting", "reminders_sent", "outbox", "mail_failures" and "organiser_log", and it holds no login tokens or sessions.
147. Starting with IMPORT_FILE keeps every id from the export, so signups, waiting order and sent-reminder marks point at the same members and trips as before.
148. All data lives in the SQLite file DATA_DIR/club.db, and the server holds one lock around each request and each timed job so they never overlap.
149. A timer thread checks the clock twice a second so reminders, offers expiring and empty-place alerts happen within 2 seconds of their time.
150. When AUTH=header is set, the server creates no sessions and POST /login and POST /login/request both answer 404.
151. The server writes logs to DATA_DIR/server.log, copies the database into DATA_DIR/backups/ as club-YYYY-MM-DD.db, and prints startup errors to standard error before exiting with a non-zero code.
152. The tests are one file, tests/test_server.py, using unittest and the standard library only, and each test starts server.py on a free port with a fresh temporary DATA_DIR and moves the clock by rewriting now.txt.
153. The tests cover login and its limits, roles, trips and their validation, signup with guests, waiting and promotion, the last 24 hours with offers and accepts, reminders and the empty-place alert, mail failures and MAIL_SENDER, AUTH=header, config errors, export and import, and a restart in the middle of a trip.

## Round 6: questions

154. When a member who is going wants to add a guest to a trip they are already on, and the trip is in its last 24 hours with offers outstanding, should the guest take the free place ahead of people who were emailed the offer, or should it be treated like any other signup?
155. When an organiser raises or lowers `guest_limit` in config, or when a member's guest is on a trip, should an organiser be able to see the guest's phone or other contact details, or is the guest's name all the club ever holds?
156. When a trip is cancelled, should members who are removed or whose login is switched off still be emailed, and should past trips that were cancelled still appear in a member's past list only if they were going?
157. When an organiser changes a trip's places or start time and `contacts` includes someone who has since been demoted or removed, should that person still receive the empty-place alert, or be dropped from the contacts silently?
158. When the 24-hour offer window starts for a trip that already has a free place and people waiting (for example a trip nobody filled, or the clock simply reaching 24 hours before the start), should the waiting people be emailed the offer at that moment, or only when a place is freed after that?
159. Should members be able to see the trip's `contacts` (name or email) so they know who to ask, or is that for organisers only as you said?
