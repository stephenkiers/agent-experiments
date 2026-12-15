# The proposal, as the client read it

## Round 1: the walkthrough

1. When a member asks for a login link, they get an email with a link like https://club.example/login?token=k3J9xQ2mW7 that can be used once and stops working after 30 minutes.
2. When someone asks for a login link with an email address that is not a member, the reply is the same 200 as for a member and no email is sent, so outsiders cannot find out who belongs.
3. When the same email address asks for more than 5 login links in one hour, the sixth request is refused with 429 and the message "Too many login requests, try again in an hour."
4. After logging in, a member stays logged in for 30 days and then has to ask for a new login link.
5. Email addresses are matched without regard to upper or lower case, so Ann@Club.org and ann@club.org are the same member.
6. When an organiser adds a member whose email is already in the club, the request is refused with 409 and the message "That email is already a member."
7. When an organiser creates a trip, the title must be 1 to 100 characters, places must be a whole number of at least 1, and starts_at must be in the future, otherwise the request is refused with 400 and a message naming the field.
8. An organiser can make another organiser by adding a member with organiser true, and can delete any member including other organisers.
9. When an organiser tries to delete the last remaining organiser, the request is refused with 409 and the message "The club needs at least one organiser."
10. Organisers can sign up for trips like any member, and every member can sign up or drop out only for themselves, with no organiser override for now.
11. GET /trips lists only trips that have not started and are not cancelled, soonest first.
12. When someone asks for a cancelled or past trip by its id, they still see it, with "cancelled": true for a cancelled one.
13. When a member signs up for or drops out of a trip that has been cancelled or has already started, the request is refused with 409 and the message "This trip is no longer open."
14. In GET /trips and GET /trips/{id}, each trip shows the member's own standing as "my_status" ("going", "waiting" or "none") and, when waiting, "my_position" such as 2.
15. Members see only the counts of a trip, and only organisers see the names and phone numbers of those going and waiting.
16. When a member signs up for a trip with a free place, the answer is {"status": "going"}, and when the trip is full the answer is {"status": "waiting", "position": 3}.
17. When a member who is already going or waiting signs up again, the answer is their current status and nothing changes.
18. When a member who is not on a trip drops out, the answer is 200 and nothing changes.
19. When a member who is waiting drops out and signs up again, they go to the back of the waiting list, unless a place is free, in which case they get it straight away.
20. When a going member drops out, the first person waiting is promoted to going automatically in strict order, with no confirmation step and no time limit, and is emailed "You now have a place on Ridge Walk."
21. When an organiser raises the places on a trip, as many waiting people as there are new places are promoted in order and each is emailed the same "You now have a place" message.
22. When an organiser lowers the places below the number already going, the change is refused with 409 and the message "6 people are already going; ask some to drop out first."
23. When an organiser cancels a trip, everyone going or waiting is emailed "Ridge Walk on 2027-05-01 08:00 UTC has been cancelled," and its reminder will not be sent.
24. When an organiser changes the title or start time of a trip, everyone going or waiting is emailed the new title and time, and the reminder moves to the new time.
25. The reminder goes out 24 hours before the start, only to people who are going, with the subject "Reminder: Ridge Walk starts tomorrow."
26. When a trip is created or moved, or someone signs up, less than 24 hours before the start, no extra reminder is sent and only the normal confirmation email goes out.
27. When an organiser removes a member, that member is dropped from every upcoming trip, the people waiting behind them are promoted and emailed, the member is emailed "Your club membership has ended," and their login links and sessions stop working at once.
28. When a member is removed, their name, email, phone, signups and waiting-list entries are erased completely and no attendance history is kept.
29. Organisers are not emailed about signups or dropouts, and every email contains only the trip title and time, never another member's details.

## Round 1: how it is built

30. All data is kept as JSON files under DATA_DIR, each written to a temporary file and renamed into place, so after a crash or restart every trip, signup, waiting list and session is still there and each reminder is marked sent so it goes out exactly once.
31. Login tokens and sessions are stored only as SHA-256 hashes, and every data file is created readable by the owner only (mode 0600).
32. One server process on one machine is assumed, so several servers sharing one DATA_DIR are not handled.
33. A timer thread checks the clock every second, reading DATA_DIR/now.txt afresh each time, so reminders go out within 2 seconds of their time without any request.
34. Mail goes through one small send function that writes outbox files, and storage sits behind one small store class, so a real mail service or database can replace them later.
35. When an outbox file cannot be written, the failure is logged and the email is retried every 30 seconds until it succeeds.
36. The reminder lead of 24 hours, link lifetime of 30 minutes, session lifetime of 30 days, limit of 5 login requests per hour and title limit of 100 characters are settings in one config block, and members and trips accept extra optional fields.
37. Email wording lives in templates in the code, organisers cannot edit it, there are no webhooks, paths stay exactly as in CONTRACT.md without /v1, and outbox files are kept forever.
38. Signups, promotions, emails sent and errors are logged to DATA_DIR/server.log and to stderr.
39. Tests cover login link use, expiry and rate limit, the waiting list in every promotion case, cancel and reschedule emails, reminder timing with a moved clock, member removal, and survival across a restart.

## Round 2: the walkthrough

40. When a place frees up less than 24 hours before a trip starts, nobody is moved up, every waiting member is emailed "A place has come free on Ridge Walk. Accept it now to take it", and each of them sees me.status "offered" until the trip starts or the places are taken.
41. When several places are free in that last 24 hours, the first people to POST /trips/{id}/accept get them, one place each, until none are left.
42. When a waiting member tries to accept after the free places have gone, they get 409 with "Sorry, that place has already been taken." and they stay on the waiting list in the same position.
43. When an organiser raises the places on a trip in the last 24 hours, the new places are offered to everyone waiting in the same first-to-accept way, instead of being given out in order.
44. When an organiser signs up or drops out a member, they use the same POST /trips/{id}/signup and /dropout with member_id in the body, it works on a full trip (the member goes to the waiting list) and in the last 24 hours, and the member's email says "An organiser has signed you up for Ridge Walk." or "An organiser has removed you from Ridge Walk."
45. When an organiser adds a member whose email belongs to a removed member, the old member is switched back on with the same id and their trip history, and the answer is 201 instead of 409.
46. When a trip is moved and the new reminder time is still ahead, people who have already had the reminder do not get it again, and only people who gain a place after the reminder time get one at once.
47. When the server was down at a reminder time and starts again before the trip begins, it sends the missed reminder once on start-up, and it sends nothing for trips that have already started.
48. GET /trips lists every trip, past and cancelled included, with the soonest first, and GET /trips?upcoming=true lists only trips that have not started and are not cancelled.
49. In the going list, a member called Mary O'Brien shows as "Mary O.", a member with a single name such as Cher shows as "Cher", and a first name longer than 30 characters is cut to 30.

## Round 2: how it is built

50. When config.json is missing or leaves a key out, the defaults are timezone "Europe/London", club_name "Walking Club", club_contact "the club organisers", reminder_days 2, reminder_hour 9, late_window_hours 24, and guest_limit, claim_hours and empty_place_alert_hours all 0, with the last three accepted but not used yet because guests are not built and offers stay open until the trip starts.
51. When config.json is not valid JSON or has a bad value such as an unknown timezone, the server refuses to start and prints which key is wrong, and the file is read once at start-up.
52. GET /mail/failures (organisers only) returns a list of {"id", "to", "subject", "kind", "error", "failed_at"}, each failed mail is retried automatically every 60 seconds, and it leaves the list once it has been sent.
53. MAIL_SENDER's send(message) receives the same dict as an outbox file ({"to", "subject", "body", "kind"}) and signals failure by raising an exception.
54. Templates in templates/ are re-read on every send and may use {name}, {title}, {time}, {club_name} and {club_contact}.

## Round 3: the walkthrough

55. When the club has a new volunteer or committee running the service, an organiser can download a full copy of all members, trips and signups from GET /export as one JSON file, and nobody needs a developer for that.
56. When an organiser wants to see what went wrong, they open GET /mail/failures for mail problems, and the server log in DATA_DIR/server.log records every signup, promotion and error in plain lines.
57. When the club has one group of about 200 members, one install serves the whole club, and every organiser can see and change every trip and member, with no separate branches for now.
58. When a member's phone or a screen on another web address calls the service, the call is accepted from any address, and the login link in the email is the https://club.example/login?token=k3J9xQ2mW7 form that the screens will open.
59. When a member wants to see their own details, GET /me shows their name, email and phone, and their trips past and upcoming, with the same view available to organisers for any member.
60. When a member asks the club to erase them completely, an organiser does it by phone request, using DELETE /members/{id}?erase=true, which blanks the name, email and phone to "Erased member" and keeps only the place counts on past trips.
61. When an organiser creates or changes a trip, they can add optional extra details such as "meeting_point": "Ridge car park", "difficulty": "moderate" and "distance_km": 12, and these are shown on the trip to everyone logged in.
62. When the club later wants payments, the service records nothing about money now, and every member receives all mail, reminders included, in English with no switch to turn any off.

## Round 4: the walkthrough

63. When someone asks for a login link, the email has the subject "Your Walking Club login link" and the body "Hello Ann, open this link to log in: https://club.example/login?token=k3J9xQ2mW7 The link works for 7 days. If you did not ask for it, ignore this email."
64. When a member asks for a new login link while an earlier one is still valid, both links keep working until each is 7 days old.
65. When a login request has no email, or the email is not shaped like an address, the request is refused with 400 and the message "email must be an email address."
66. When POST /login gets a token that is unknown, older than 7 days or belongs to a removed member, it is refused with 401 and the message "This login link is not valid any more. Please ask for a new one."
67. When any call other than login carries no session, an unknown session, an expired session or a session of a removed member, it is refused with 401 and the message "Please log in."
68. When a member calls something only organisers may do, the call is refused with 403 and the message "Only organisers can do that."
69. When a member calls POST /logout, only the session they used stops working and the answer is 200.
70. When a request body is not valid JSON, the request is refused with 400 and the message "The request body is not valid JSON."
71. When a call names a trip or member that does not exist, it is refused with 404 and the message "No such trip." or "No such member."
72. When an organiser adds a member, the name must be 1 to 100 characters, the email must look like an address and the phone must not be empty, otherwise the request is refused with 400 and a message naming the field, such as "phone is required."
73. When an organiser adds a member or switches a removed member back on, that member gets an email with the subject "Welcome to Walking Club" and the body "Hello Ann, you are now a member of Walking Club. Ask for a login link to get started. Questions: the club organisers."
74. When an organiser asks GET /members, they see everyone with id, name, email, phone, organiser and active, and removed members show active false.
75. When an organiser removes a member who is already removed, the answer is 200 and nothing changes.
76. When an organiser removes themselves and another organiser remains, it is allowed and their sessions stop working at once.
77. When an organiser looks at a past trip that a removed member went on, that member is listed with their name and "removed": true.
78. Every organiser action, such as adding or removing a member, creating, changing or cancelling a trip, and signing someone up for them, is written to an organiser log with the time, the organiser's id and what was done, which organisers read at GET /log, newest first.
79. When an organiser creates or changes a trip, starts_at must look like 2027-05-01T08:00:00Z, otherwise the request is refused with 400 and the message "starts_at must look like 2027-05-01T08:00:00Z."
80. When places is not a whole number from 1 to 500, the request is refused with 400 and the message "places must be a whole number from 1 to 500."
81. Every trip also shows "cancelled": true or false, and "starts_at_local" in club time such as "2027-05-01 08:00", beside the UTC starts_at the screens sent.
82. When someone wants past trips in the list too, they ask GET /trips?include_past=true, and the plain list shows only trips that have not started, cancelled ones included, soonest first.
83. When a trip has more people going than places, it shows places_taken 8 beside places 6 and takes no more sign-ups.
84. A guest counts as a taken place, so places_taken is the number of members going plus their guests.
85. When an organiser changes a trip and sends none of title, starts_at, places or extra details, the request is refused with 400 and the message "Nothing to change."
86. When an organiser changes a cancelled trip or one that has started, the request is refused with 409 and the message "This trip is no longer open."
87. When an organiser moves a trip to a start time that has already passed, the request is refused with 400 and the message "starts_at must be in the future."
88. When an organiser cancels a trip that is already cancelled, the answer is 200 and nobody is emailed again.
89. When an organiser cancels a trip that has already started, the request is refused with 409 and the message "This trip has already started."
90. A cancelled trip keeps its going and waiting lists for the record, and nobody can sign up for it.
91. When a member signs up or drops out another member, the request is refused with 403 and the message "You can only sign yourself up or drop yourself out."
92. When an organiser signs up a member whose membership has ended, the request is refused with 409 and the message "That membership has ended."
93. When a member gets a place, the email has the subject "You are going on Ridge Walk" and the body "You have a place on Ridge Walk on Saturday 1 May 2027 at 08:00."
94. When a member goes on the waiting list, the email has the subject "You are on the waiting list for Ridge Walk" and the body "You are number 3 on the waiting list for Ridge Walk. We will email you if a place comes free."
95. When a member drops out themselves, the email has the subject "You have dropped out of Ridge Walk" and the body "You are no longer going on Ridge Walk on Saturday 1 May 2027 at 08:00."
96. When someone ahead of a waiting member leaves and only the waiting member's position changes, no email is sent.
97. When a member signs up with a guest_name of 1 to 100 characters, the guest takes a second place and the answer is the same {"status": "going"}.
98. When a member asks for a guest and fewer than two places are free, the request is refused with 409 and the message "There are not two places free, so you cannot bring a guest. Sign up without a guest or try later."
99. When a member sends guest_name on a trip while the club's guest_limit is 0, the request is refused with 400 and the message "Guests are not allowed on this club's trips."
100. When a member who is already going signs up again with a guest_name and has no guest yet, the guest is added if a place is free, otherwise the request is refused with 409 and the message "No place is free for a guest."
101. When a member who has a place looks at the going list, a guest shows as "Guest of Mary O.", and organisers see the guest's name with the host's phone and "guest": true.
102. When a going member drops out, their guest drops out too, unless the body is {"guest_only": true}, in which case only the guest goes and the freed place is handled like any other.
103. A guest has no email address, so the host receives every email about the guest.
104. When a member signs up in the last 24 hours and a place is free, they take it at once even if others are waiting, because the first to act gets it.
105. When a waiting member calls accept while a place is free, the answer is 200 {"status": "going"}, and an organiser can do the same for a member with member_id.
106. When a member who is not waiting calls accept, the request is refused with 409 and the message "You are not waiting for a place on this trip."
107. An offered place stays open for 24 hours (claim_hours) from the moment it is offered or until the trip starts, whichever is sooner, and after that the place is simply free for anyone who signs up.
108. When a second place frees up while an offer is already open, waiting members are not emailed again.
109. When a going member drops out of a trip that is over-full, nobody is promoted until the number going falls below the number of places.
110. When an organiser moves a trip so that it starts more than 24 hours away while places are being offered, the offers are withdrawn and the free places go to the waiting members in order, each emailed "You now have a place on Ridge Walk."
111. When an organiser changes a trip, everyone going or waiting gets the subject "Ridge Walk has changed" and the body "Ridge Walk is now on Saturday 1 May 2027 at 08:00."
112. The reminder has the subject "Reminder: Ridge Walk is on Saturday 1 May 2027 at 08:00" and the body "Hello Ann, you have a place on Ridge Walk on Saturday 1 May 2027 at 08:00. If you can no longer come, please drop out as soon as you can so that someone else can have your place: log in and choose Drop out, or contact the club organisers."
113. When the clocks change between the reminder day and the trip, the reminder still goes out at 09:00 club time on that day.
114. 6 hours before a trip starts (empty_place_alert_hours), if the trip is not cancelled and has free places, every organiser gets one email with the subject "Ridge Walk has 3 empty places" and the body "Ridge Walk starts on Saturday 1 May 2027 at 08:00 and 3 places are still empty."
115. When the server was down at the empty-place alert time and starts again before the trip begins, it sends the missed alert once.
116. When a member is removed, any guest they brought to upcoming trips is removed too and the waiting members behind them are handled as for any freed place.
117. GET /export contains members, trips, signups, guests, waiting order, the organiser log, failed mail and which reminders and alerts were already sent, but not sessions or login links, so everyone asks for a new link after a move.
118. When the server starts with IMPORT_FILE and DATA_DIR already holds data, it refuses to start and prints "DATA_DIR already has data; refusing to import."
119. When the server starts with IMPORT_FILE and the file is not a complete export, it refuses to start and prints what is missing, and a valid import keeps every id and ignores ORGANISER_EMAIL.
120. When the module named in MAIL_SENDER cannot be loaded or has no send function, the server refuses to start and prints "MAIL_SENDER could not be loaded."
121. When a file is missing from templates/ at start-up, the server refuses to start and prints the file's name.
122. When a template uses a word in braces that is not one of the allowed ones, that mail goes to GET /mail/failures with the error "unknown placeholder {foo}" and the action itself still succeeds.

## Round 5: how it is built

123. Settings from the environment are PORT, DATA_DIR, ORGANISER_EMAIL, IMPORT_FILE (optional, no default) and MAIL_SENDER, which defaults to the module name "mail_outbox" that sits beside server.py and writes outbox files.
124. Settings the club may change live in DATA_DIR/config.json, and besides the keys the client named I add login_link_days (default 7), session_days (default 90) and login_requests_per_hour (default 3).
125. When DATA_DIR/now.txt does not exist, the current time is the real UTC time.
126. Member ids and trip ids are whole numbers starting at 1, and a new id is always one more than the highest id ever used, so ids are never reused.
127. Data is kept in DATA_DIR as members.json, trips.json, sessions.json, login_tokens.json, mail_failures.json and organiser_log.json, beside server.log and the outbox/ folder.
128. Outbox files are named like 20270501T080000Z-000017.json, with the time then a counter that goes up by one for each mail.
129. A refused request has the body {"error": "not_found", "message": "We could not find that trip."}, where error is one of bad_request (400), unauthorized (401), forbidden (403), not_found (404), conflict (409) or too_many_requests (429), and message is the full sentence for the screen.
130. When a path or method does not exist, the answer is 404 or 405 with the same body shape and the message "We could not find that page." or "That action is not available here."
131. Every reply carries Access-Control-Allow-Origin: *, and an OPTIONS request to any path answers 204 with the allowed methods and the Authorization and Content-Type headers.
132. The mail kinds I use besides "login" and "reminder" are "welcome", "going", "waiting", "dropped", "promoted", "offer", "changed", "cancelled", "organiser_signup", "organiser_dropout" and "empty_places".
133. Each kind of mail has one file in templates/ named after its kind, such as templates/promoted.txt, whose first line is the subject, then one blank line, then the body.
134. In a trip as a member sees it, the extra fields are "cancelled", "starts_at_local", "me", and any extra details the organiser added such as "meeting_point".
135. In "me", the fields are {"status": "going" | "waiting" | "offered" | "none"}, plus "position" when waiting, plus "guest_name" when the member has a guest, plus "offer_ends_at" when the offer has an end time.
136. A member who has a place sees "going" as a list of strings such as "Mary O." and "Guest of Mary O.", and a member without a place gets no "going" key, only places_taken.
137. In a trip as an organiser sees it, each entry in "going" and "waiting" is {"member_id", "name", "phone", "guest_name", "removed"}, where guest_name is null when there is no guest.
138. An organiser also sees "contacts" on a trip, a list of the email addresses of the organisers looking after it, and members do not see it.
139. POST /trips and PATCH /trips/{id} accept an optional "contacts" list of organiser email addresses, which for a new trip defaults to the creating organiser's own address.
140. When "contacts" holds an address that is not an active organiser, the request is refused with 400 and the message "Every contact must be an organiser of the club."
141. POST /trips/{id}/signup accepts {"member_id"?, "guest_name"?}, POST /trips/{id}/dropout accepts {"member_id"?, "guest_only"?}, and a waiting reply carries "position" counting a member and their guest as one entry.
142. POST /trips/{id}/accept is for members and organisers, takes {"member_id"?}, and answers 200 {"status": "going"} when the place is won.
143. When a member who is not waiting calls accept and has no place, the answer is 409 with the message "Sorry, that place has already been taken."
144. POST /logout is for anyone logged in, takes {}, and answers 200 with {}.
145. GET /me is for anyone logged in and answers 200 {"id", "name", "email", "phone", "organiser", "trips"}, where each entry in "trips" is a trip as that member sees it, past and upcoming, soonest first.
146. GET /members/{id} is for organisers and answers with the same shape as GET /me for that member.
147. GET /members is for organisers and answers 200 {"members": [{"id", "name", "email", "phone", "organiser", "active"}]} ordered by id.
148. DELETE /members/{id} answers 200 with {}, and the optional query ?erase=true is organiser-only like the rest of that call.
149. GET /log is for organisers and answers 200 {"entries": [...]}, newest first, and the "action" values are member_added, member_removed, member_erased, trip_created, trip_changed, trip_cancelled, signup_for_member, dropout_for_member and accept_for_member.
150. In a log entry, "member" is the email address of the member acted on, or null when no member is involved, and "trip_id" is null when no trip is involved.
151. GET /mail/failures answers 200 {"failures": [...]} with the fields the client named, and "id" is a whole number that is never reused.
152. GET /export is for organisers and answers 200 with one JSON file {"format": "walking-club-export", "version": 1, "exported_at", "members", "trips", "log", "mail_failures", "sent_markers"}, where each trip holds its own going and waiting entries in order with guests.
153. At start-up with IMPORT_FILE, the server checks that those seven keys are present and of the right kind, writes the data files, and then starts as normal, and it names any missing key in the message it prints.
154. Login tokens are made with secrets.token_urlsafe(16), session tokens with secrets.token_urlsafe(32), and only their SHA-256 hashes are written to disk.
155. Every start-up error is printed to stderr as one line and the process exits with status 1.
156. Timed work (reminders, empty-place alerts, offers ending, mail retries) is done by one timer thread, and all changes to data are made while holding one lock so two requests cannot take the same place.
157. Tests are in tests/ and run with python3 -m unittest discover tests, each starting a real server on a free port with its own temporary DATA_DIR and moving the clock by rewriting now.txt.
158. The tests check the client's changed rules, including the 7-day repeatable link, the silent limit of 3 login requests an hour, the 24-hour offer and accept rules, guests on full trips, removal that keeps history, and the club-time wording of mail.
159. The tests also check export followed by import into an empty DATA_DIR, a MAIL_SENDER that raises an error, a restart in the middle of a trip's reminder window, and that no mail is sent to a removed member.

## Round 6: questions

160. When a member is on the waiting list with a guest and only one place is free in the normal period (more than 24 hours before the trip), should they be skipped so the next person who fits gets it, or should the free place be held for them until a second place frees up?
161. In the last 24 hours, when a place becomes free and a waiting member has a guest (needing two places), should they be offered it anyway, or only be offered once two places are free? And is the claim_hours offer for a single free place to them meant to start in the last 24 hours as well?
162. When an organiser removes a member who is the only organiser looking after a trip (listed in its contacts), who should the empty-place alert go to afterwards: the other organisers, nobody, or should the removal be refused?
163. With AUTH=header, should the X-Member-Email header be trusted on every call with no session needed, and what should happen if that address is not an active member (refuse with 401, presumably)?
164. When an organiser erases a member with ?erase=true, should the member also be removed from upcoming trips and stop receiving mail (as with normal removal), and should the organiser log keep the original email address or show 'Erased member'?
165. Who counts as 'first name and initial' for names with more than two words, such as 'Mary Ann O'Brien' or 'Jan van der Berg' — should they show as 'Mary A.' and 'Jan v.' (first word then initial of the last word's first letter), or something else?
166. Should the login link email and all other mail use the https://club.example/login host fixed in code, or should the link's base address also be a setting in config.json?
167. What should the plain GET /trips return for a trip that is happening right now (started but not finished): hide it because it has started, or keep it visible until some end time?
