# The proposal, as the client read it

## Round 1: the walkthrough

1. A member asks for a login link by giving their address, for example "ann@example.org", and receives an email whose link works once and for 30 minutes.
2. When someone asks for a link with an address that is not a member, the server gives the same 200 reply as for a member and sends no email, so nobody can find out who belongs.
3. When the same address asks for more than 5 links in one hour, the server still gives the same 200 reply but sends no further email until the hour has passed.
4. After a member uses their link, they stay logged in for 30 days and then must ask for a new link.
5. When an organiser adds a member, that member gets an email with the subject "Welcome to the walking club" and a login link.
6. When an organiser adds a member whose address is already in use, in any capitalisation ("Ann@Example.org" and "ann@example.org" are the same), the server refuses with 409 and "That email address is already a member".
7. An organiser can make other people organisers and can be removed like anyone else, but when the only remaining organiser is removed, the server refuses with 409 and "The club must keep at least one organiser".
8. When an organiser creates a trip that starts in the past, the server refuses with 400 and "A trip must start in the future".
9. Everyone who is logged in sees every trip, including past and cancelled ones, each with its title, start time, places, places taken, "cancelled": true or false, and "my_status" of "going", "waiting" or "none" (plus "my_position" when waiting).
10. A member sees only that summary of a trip, and only organisers see the names and phone numbers of the people going and waiting.
11. When a member signs up for a trip with a free place, they are going and get an email "You're going on Ridge Walk".
12. When a member signs up for a full trip, they join the waiting list, for example {"status": "waiting", "position": 3}, and get an email saying "You are number 3 on the waiting list for Ridge Walk".
13. When a member who is already going or waiting signs up again, the server returns their current status with 200, changes nothing and sends no email.
14. When a member tries to sign up for a trip that has already started or been cancelled, the server refuses with 409 and "This trip is closed for sign-ups".
15. Organisers can sign up for trips like any member and take up a place, but an organiser cannot sign someone else up or drop someone else out.
16. When a member drops out before the trip starts, their place is freed and they get an email "You have dropped out of Ridge Walk", even if it is an hour before the start, and organisers are not notified.
17. When a member drops out of a trip they are not signed up for, the server answers 200, changes nothing and sends no email.
18. When a member tries to drop out of a trip that has started or been cancelled, the server refuses with 409 and "This trip is closed".
19. When a member who dropped out signs up again for a full trip, they go to the back of the waiting list.
20. When a place frees up on a full trip because someone dropped out, was removed or an organiser raised the places, the first person waiting is promoted automatically and gets an email "A place has opened up on Ridge Walk".
21. When an organiser lowers a trip's places below the number already going, everyone going keeps their place and nobody is promoted until fewer people are going than there are places.
22. When an organiser changes a trip's start time, everyone going and waiting gets an email "Ridge Walk now starts at 2027-05-01 08:00 UTC" and the reminder moves to the new time.
23. When an organiser cancels a trip, everyone going and everyone waiting gets an email "Ridge Walk has been cancelled", and the trip stays in the list marked "cancelled": true.
24. Every person who is going gets one reminder 24 hours before the trip starts, with the subject "Reminder: Ridge Walk tomorrow", and people waiting get none.
25. When someone signs up or is promoted less than 24 hours before the start, they get their reminder straight away, right after the sign-up or promotion email.
26. When the server was down or the clock jumped past a reminder time, the missed reminder is sent late if the trip has not started yet, and is skipped if it has.
27. When an organiser removes a member, their places on upcoming trips are released and the waiting people are promoted, their sessions and login links stop working at once, their name and phone are erased, and they get no email.
28. When a member has been removed, their email address can be used again to add a new member.
29. The emails sent are sign-up confirmation, waiting-list confirmation, drop-out confirmation, promotion from the waiting list, trip cancellation, trip time or title change, the welcome with login link, the login link and the reminder, and organisers get no notification emails.

## Round 1: how it is built

30. The server runs as one process with one lock around every change, so when two people grab the last place at the same moment they are handled one after the other.
31. All data is kept as plain JSON files under DATA_DIR, written so a crash cannot leave half a file, which means a restart keeps trips, sign-ups, waiting lists, sessions and which reminders were already sent, and nothing is ever cleaned up.
32. Storage sits behind one small module, so moving to SQLite later changes only that module, and members and trips are stored as records that keep extra fields such as a description or a price.
33. Login tokens and sessions are stored only as hashes, and DATA_DIR is created readable only by the server's user (mode 700).
34. The server writes failures to DATA_DIR/server.log without any email address, phone number or token, including any outbox file that could not be written.
35. Every email goes through one send function that writes the outbox file, so SMTP or SMS can replace it later, and the subjects and bodies live in English text files in a templates folder that non-developers can edit.
36. The promotion rule, "first waiting person gets the place automatically", lives in one function so the club can swap it later.
37. A settings.json file holds the numbers stated above, namely login_link_minutes 30, session_days 30, login_requests_per_hour 5 and reminder_hours_before 24, and an organiser is only a flag on a member.
38. A background thread reads the clock from DATA_DIR/now.txt (or the real time when it is absent) every half second and sends due reminders, so they go out within 2 seconds without any request.
39. Tests cover login limits and single use, sign-up, waiting and promotion order, lowering places, cancellation, time changes, late sign-up reminders, member removal, duplicate emails, the last organiser, and a restart in the middle of a reminder.

## Round 2: the walkthrough

40. When a place frees up in the last 24 hours before a trip, whether by a drop-out, a removal or more places, everyone waiting gets one email "A place has opened up on Ridge Walk - first to accept gets it", and the offer stays open for 12 hours or until the trip starts, whichever comes first.
41. When nobody accepts an offer in time, the place stays empty and anyone can then sign up for it directly, and while an offer is open a member who is not waiting and signs up joins the back of the waiting list.
42. When a member on that trip's waiting list accepts an offer, they get the place and the email "You're going on Ridge Walk", the others keep waiting with no further email, and a second person accepting a place already taken gets 409 "That place has already been taken" and stays on the list.
43. When an organiser signs a member up, drops them out or accepts for them with member_id, the same rules apply as for the member, the member's email starts with "An organiser has done this for you:", the organiser gets no email, and a removed or unknown member_id is refused with 404 "No such member".
44. A member with a place sees the going list as the first word of each name plus the initial of the last word, so "Mary Ann O'Brien" appears as "Mary O.", with themselves included, and still sees it after the trip is cancelled or past.
45. A member without a place sees only "going_count" with the number going, and no names.
46. A removed member cannot log in, a login link request for their address gets the same 200 with no email as an unknown address, organisers still see their real name on past trips marked "removed": true, and the only way back is being added again as a new member.
47. Organisers can change a member's name, phone, email and organiser flag with PATCH /members/{id}, list active members with GET /members (and removed ones too with ?include_removed=true), and remove themselves while another organiser remains, and members change their own name and phone with PATCH /members/me.
48. When an organiser changes a member's email, that member's old login links and sessions stop working at once.
49. When an organiser moves a trip's start time, everyone going keeps their place, a move into the past is refused with 400 "A trip must start in the future", and the reminder is sent at the new reminder time or at once if that time has already passed.

## Round 2: how it is built

50. DATA_DIR/config.json holds club_name "Walking Club", timezone "Europe/London", reminder_days 2, reminder_hour 9, late_window_hours 24, claim_hours 12, empty_place_alert_hours 72, guest_limit 0, club_contact "secretary@walkingclub.example", login_link_days 7, session_days 90 and login_requests_per_hour 3, it is read afresh each time so changed reminder times re-time reminders for upcoming trips, and a missing file, missing key or invalid value falls back to that default with a line in server.log.
51. guest_limit is read but unused for now, and 72 hours before a trip that still has empty places, every organiser gets one email "Ridge Walk still has 4 empty places", once per trip.
52. GET /mail/failures is for organisers and lists id, to, subject, kind, error and failed_at without the body, the server retries each failed mail every 5 minutes up to 5 times except login mails which are never retried, an organiser can retry one with POST /mail/failures/{id}/retry, and an entry leaves the list once it is sent.
53. The server is reached over local HTTP from the screens' back end, trusts no forwarded headers, adds no lockout on wrong tokens beyond 256-bit random tokens, builds login links from BASE_URL defaulting to "https://club.example", and appends organiser actions without phone numbers or tokens to DATA_DIR/audit.log, which is readable only through the file.
54. Nothing is ever deleted, a backup is a copy of DATA_DIR, reminders stay at 09:00 club time across daylight-saving changes using zoneinfo, the one-lock single process is enough for 200 members, email templates are plain English text files with placeholders, login mails name the club and say "valid for 7 days", and trips keep extra fields such as description or price unchanged.

## Round 3: the walkthrough

55. When a former member asks for their data to be erased, an organiser calls POST /members/{id}/erase, after which past trips show "Former member" with no phone or email, the sign-up history stays, and the audit log keeps only their member id.
56. When a freed place on Ridge Walk is still empty 6 hours before the start, every active organiser gets the email "Ridge Walk still has an empty place", because the trip's contacts are all organisers and there is no named person per trip.
57. Every member gets all the emails described above by email only, with no opt-out and no choice of channel, and the club keeps all old data, logs and exports until a member's erasure is requested.

## Round 3: how it is built

58. The screens' developer runs the server, and when the disk is full or DATA_DIR cannot be written, GET /health answers 503 {"error": "DATA_DIR is not writable"} and writes the same line to server.log, so their monitoring is what raises the alarm.
59. Every endpoint also answers under a /v1 prefix, for example POST /v1/trips/12/signup, and when the API_KEY setting is present, any call without the header "X-Api-Key: <that key>" is refused with 401, while CORS and HTTPS are left to a proxy in front.
60. One server serves one club with one set of settings, and the only roles are member and organiser.
61. The GET /export file carries "format_version": 1 and holds members including removed ones, trips, sign-ups, waiting lists, open offers, the audit log, failed mail and config.json, but no sessions or login tokens, so everyone asks for a new link after a move.
62. When IMPORT_FILE is given and DATA_DIR already holds data, the server refuses to start with the line "This server already has data; start with an empty DATA_DIR", and a file with an older format_version loads with unknown fields kept as they are.

## Round 4: the walkthrough

63. When someone asks for a link with a missing or malformed address such as "ann@", the server refuses with 400 and {"error": "Please give an email address"}.
64. Every refusal in this service has the same shape, a 4xx status with a JSON body of the form {"error": "<the message>"}, so the screens can show the message as it is.
65. The login email has the subject "Your Walking Club login link" and the body "Hello Ann, here is your link to log in to Walking Club: https://club.example/login?token=... It is valid for 7 days and you can use it more than once."
66. When a member asks for a new link while an older link is still within its 7 days, the older link keeps working until its own 7 days are up.
67. When someone sends a login token that is wrong, expired or belongs to a removed member, the server refuses with 401 and "This login link is not valid or has expired".
68. When a member logs in on a phone and on a laptop, each login gets its own session and each lasts 90 days from the moment it was made, without being extended by use.
69. When a call arrives with no session, a wrong session or an expired session, the server refuses with 401 and "Please log in".
70. A member can end their own session with POST /logout, which answers 200, and that session stops working at once while their other sessions carry on.
71. When the server starts for the first time, the organiser given in ORGANISER_EMAIL is created with the name taken from the part of the address before the @, for example "stephen", gets no welcome email, and logs in by asking for a link like everyone else.
72. When a member who is not an organiser calls an organiser-only action, the server refuses with 403 and "Only organisers can do this".
73. When an organiser adds a member with a missing name or an address that is not an email address, the server refuses with 400 and "A member needs a name and a valid email address".
74. The welcome email to a new member has the body "Hello Mary, you have been added to Walking Club. Use this link to log in: https://club.example/login?token=... It is valid for 7 days."
75. Addresses are stored in lower case with spaces trimmed, so "  Ann@Example.org " is kept as "ann@example.org".
76. When an organiser removes a member who is already removed, the server answers 200 and changes nothing, and when the member id does not exist it refuses with 404 "No such member".
77. A member can change their own name and phone with PATCH /members/me, and when they try to change their email or organiser flag there, the server refuses with 403 "Only an organiser can change that".
78. When an organiser changes a member's email to one already in use, the server refuses with 409 and "That email address is already a member", and when an organiser takes the organiser flag off the only organiser it refuses with 409 and "The club must keep at least one organiser".
79. When an organiser calls POST /members/{id}/erase on a member who has not been removed, the server refuses with 409 and "Remove the member before erasing their data".
80. When an organiser creates a trip with a blank title, the server refuses with 400 and "A trip needs a title".
81. When an organiser creates or changes a trip with places that are not a whole number of 1 or more, the server refuses with 400 and "Places must be a whole number of 1 or more".
82. When an organiser sends a start time that is not like "2027-05-01T08:00:00Z", the server refuses with 400 and "Start time must look like 2027-05-01T08:00:00Z".
83. When an organiser edits a trip that has been cancelled, the server refuses with 409 and "This trip has been cancelled", and when the trip has already started it refuses with 409 and "This trip has already started".
84. When an organiser cancels a trip that is already cancelled, the server answers 200, changes nothing and sends no email.
85. When an organiser changes only a trip's title from "Ridge Walk" to "Ridge Hike", everyone going and waiting gets the email "Ridge Walk is now called Ridge Hike", and when title and start time change together they get one email, not two.
86. When an organiser changes only the places or contacts of a trip, nobody gets an email about that change itself.
87. When an organiser names contacts that are not active organisers, the server refuses with 400 and "Contacts must be active organisers".
88. When a contact is removed as a member or loses the organiser flag, they are taken off the contacts of every upcoming trip.
89. Times inside emails are written in club time as "Saturday 1 May 2027 at 09:00", while times in the JSON the API sends and receives stay in UTC like "2027-05-01T08:00:00Z".
90. When someone asks for GET /trips, the list is soonest first, cancelled trips that are still upcoming are included, and adding ?include_past=true brings in trips that have already started.
91. A trip a member looks at shows "me": {"status": "waiting", "position": 2} and, when a freed place is on offer to them, also "offer_open": true so the screens know to show an accept button.
92. When a call names a trip that does not exist, the server refuses with 404 and "No such trip".
93. When a member who is not an organiser sends a member_id for someone else on sign-up, drop-out or accept, the server refuses with 403 and "Only an organiser can act for another member".
94. When a member signs up with {"guest_name": "Tom Reed"}, the member and the guest each take a place, and places_taken counts both.
95. When a member signs up with a guest while guest_limit is 0, the server refuses with 409 and "Guests are not allowed on this club's trips".
96. When a member and guest sign up for a trip with only one free place, the two of them join the waiting list together as one entry with one position, and they are promoted only when two places are free.
97. When the first entry on the waiting list needs two places and only one is free, the next entry that fits gets the place, so an empty place is not left waiting for a pair.
98. When a member who is already going signs up again with a guest_name and a place is free, the guest is added and the member gets the email "Tom Reed is coming on Ridge Walk with you".
99. When a member who is already going signs up again with a guest_name and no place is free, the server refuses with 409 and "There is no free place for your guest".
100. When a member drops out, their guest is dropped with them, and when they send {"guest_only": true} only the guest is dropped and the member keeps their place.
101. A member with a place sees their guest in the going list as "Guest of Mary O.", and an organiser sees the guest in the going list with "guest_name": "Tom Reed" and the host's member_id, with no phone of their own.
102. When a member drops out, the server replies 200 with {"status": "none"}.
103. When someone leaves the waiting list, everyone behind them moves up one position silently, and the member who left gets the drop-out email.
104. When a place frees up before the last 24 hours and there are people waiting, the first one is promoted and the email is "A place has opened up on Ridge Walk - you now have it".
105. In the last 24 hours, the offer email to everyone waiting is "A place has opened up on Ridge Walk - first to accept gets it", and it says the offer stays open until the trip starts.
106. When a member who is not on the waiting list signs up while a place is on offer, they join the back of the waiting list, get the offer email at once, and can accept it like anyone else.
107. When two places are on offer, the first two people to accept get them, and the "gone" emails go out only once both places are taken.
108. The email to the others when an offered place is taken has the subject "The place on Ridge Walk has gone" and the body "Someone else accepted first. You are still on the waiting list, and we will email you if another place opens up."
109. When a member accepts and there is no offer open on that trip, the server refuses with 409 and "There is no place on offer", and when the member is not on that waiting list it refuses with 409 and "You are not on the waiting list for this trip".
110. When a trip has been cancelled or has started, accepting is refused with 409 and "This trip is closed".
111. When an organiser lowers or cancels a trip while a place is on offer, the offer ends and nobody is emailed about the offer itself.
112. When a freed place is still empty 6 hours before the start, the empty-place email to the trip's contacts has the subject "Ridge Walk still has an empty place" and the body "Ridge Walk starts at 09:00 on Saturday 1 May 2027 and has 1 empty place. 3 people are waiting.", and it is sent once per trip.
113. When a place frees up after the 6-hour point has already passed, the empty-place email goes to the contacts at once, once.
114. When a trip has no contacts left, the empty-place email goes to "secretary@walkingclub.example", the club_contact address.
115. The reminder email has the body "Ridge Walk starts on Saturday 1 May 2027 at 09:00. You have a place. If you can no longer come, please drop out as soon as you can so someone else can take your place, or write to secretary@walkingclub.example."
116. A member gets at most one reminder per trip, so someone who drops out and signs up again after their reminder was sent does not get a second one.
117. When an organiser moves a trip's start time, members who have already had the reminder do not get another, and everyone else going gets it at the new reminder time.
118. A cancelled trip sends no reminders, and a member who drops out before the reminder time gets none.
119. When an organiser removes a member, their guests are released with them, any offers they held are withdrawn, and the removed member is shown on past trips with their real name.
120. GET /members shows each member's id, name, email, phone, organiser and removed, and when a member who is not an organiser calls it, the server refuses with 403 "Only organisers can do this".
121. When a mail cannot be sent, the sign-up or other action still answers its normal 200, and the entry in GET /mail/failures has an "error" such as "Could not write to the outbox".
122. GET /log shows the newest entry first, can be narrowed with ?member_id=12 or ?trip_id=5, and each entry has "who" (a member's name and id, or "server"), "what" such as "dropout", "at", "member_id" and "trip_id".

## Round 5: how it is built

123. Every refusal is a 4xx status with the JSON body {"message": "<one full plain sentence>"}, and no other field is added.
124. When GET /health answers 503, its body is also {"message": "DATA_DIR is not writable"}.
125. Every time in a reply, such as starts_at, at, failed_at or the times in an export, is written in the club's timezone as ISO 8601 with its offset, for example "2027-05-01T09:00:00+01:00".
126. Times sent to the server may end in Z or carry an offset, and are converted to club time when stored.
127. Times inside emails are written in club time as "Saturday 1 May 2027 at 09:00", and the HH:MM part is always 24-hour.
128. The environment variables are PORT, DATA_DIR, ORGANISER_EMAIL, BASE_URL (default "https://club.example"), API_KEY (default unset, meaning no key is needed), IMPORT_FILE (default unset) and MAIL_SENDER.
129. MAIL_SENDER is the name of a Python module that has send(message), where message is a dict with to, subject, body and kind, and the default is "mailers.outbox", which writes one JSON file per mail into DATA_DIR/outbox/.
130. When send(message) raises any exception, the mail is stored as a failure and the action that caused it still succeeds.
131. The club's values live in DATA_DIR/config.json and are read once at start.
132. The config.json keys and defaults are club_name "Walking Club", timezone "Europe/London", reminder_days 2, reminder_hour 9, late_window_hours 24, claim_hours 24, empty_place_alert_hours 6, guest_limit 1, club_contact "secretary@walkingclub.example", login_link_days 7, session_days 90 and login_requests_per_hour 3.
133. When DATA_DIR/config.json is absent, the server writes it with the defaults above on first start, and keys missing from an existing file take those defaults.
134. When config.json is not valid JSON, has an unknown key, or has a value of the wrong type (a timezone zoneinfo does not know, a reminder_hour outside 0 to 23, a negative number), the server prints one plain line such as "config.json: reminder_hour must be a whole number from 0 to 23" to stderr and exits with code 1 without starting.
135. claim_hours is checked and kept in config.json, but offers do not expire by it, because an offer stays open until the trip starts.
136. When IMPORT_FILE is unreadable, is not valid JSON, or has a format_version newer than 1, the server prints one plain line to stderr and exits with code 1.
137. POST /login/request answers 200 {"ok": true} whether or not an email was sent.
138. POST /logout is called by any logged-in person and answers 200 {"ok": true}.
139. PATCH /members/me is called by any logged-in member with name and/or phone, and answers 200 with the member as {"id", "name", "email", "phone", "organiser", "removed"}.
140. PATCH /members/{id} is called by organisers only with any of name, phone, email and organiser, and answers 200 with the same member shape.
141. GET /members is called by organisers only and answers 200 {"members": [ ... ]} with that member shape, ordered by id, and ?include_removed=true adds removed members.
142. POST /members/{id}/erase is called by organisers only and answers 200 {"ok": true}.
143. POST /trips/{id}/accept is called by a member with {} and by an organiser with {"member_id": ...}, and answers 200 {"status": "going"}.
144. POST /trips/{id}/signup and /dropout take an optional member_id (organisers only), signup also takes an optional guest_name, and dropout also takes an optional guest_only; dropout answers 200 {"status": "none"}.
145. POST /trips takes an optional contacts list of member ids, defaulting to the organiser who creates the trip, and PATCH /trips/{id} accepts contacts as a list of member ids.
146. Each trip in a reply has id, title, starts_at, places, places_taken, cancelled (true or false), contacts (a list of member ids), me and going_count, plus any extra fields such as description or price that were stored with it.
147. The me field is {"status": "going" | "waiting" | "offered" | "none"} with "position" added when waiting or offered, and with "guest_name" added when the member has a guest on the trip.
148. In a member's view of a trip, going is a list of {"name": "Mary O."} entries shown only to a member with a place, and a guest appears as {"name": "Guest of Mary O."}.
149. In an organiser's view of a trip, going and waiting entries are {"member_id", "name", "phone", "removed", "guest_name"}, where guest_name is null when there is no guest and a guest travels on the host's entry, so a guest never has a phone of their own.
150. GET /trips answers 200 {"trips": [ ... ]} soonest first, and ?include_past=true adds trips that have already started.
151. GET /log is called by organisers only, answers 200 {"entries": [ ... ]} newest first, and can be narrowed with ?member=<email> or ?trip_id=<id>.
152. GET /mail/failures is called by organisers only and answers 200 {"failures": [ ... ]}, and POST /mail/failures/{id}/retry answers 200 {"ok": true} once sent and 502 with a message when it fails again.
153. GET /export is called by organisers only and answers 200 with one JSON file whose top-level keys are format_version, exported_at, config, members, trips, signups, waiting, offers, log and mail_failures.
154. Starting the server with IMPORT_FILE and an empty DATA_DIR loads that file, and the next start with no IMPORT_FILE keeps what was loaded.
155. Data is kept under DATA_DIR as members.json, trips.json, sessions.json, login_tokens.json, mail_failures.json and log.jsonl, each replaced by writing a temporary file and renaming it, all behind one storage module.
156. When API_KEY is set, a call without the right X-Api-Key header is refused with 401 and {"message": "A valid API key is required"}.
157. The tests are Python unittest files in tests/ run with python3 -m unittest, each starting a real server on a free port with a fresh temporary DATA_DIR and moving the clock through now.txt.
158. Besides the cases already listed, the tests cover the refusal shape, a broken config.json refusing to start, offers in the last 24 hours and their gone emails, guests, club-time output across a daylight-saving change, mail failures and retry, GET /log, and an export loaded into a fresh server through IMPORT_FILE.

## Round 6: questions

159. Should organisers be able to send trip start times with no Z or offset, such as "2027-05-01T09:00:00", and should we read that as club time? Or must every time carry Z or an offset?
160. Should the empty-place alert to a trip's contacts also go out for a trip that was never full but still has empty places shortly before the start, or only when a place that was freed by a drop-out, removal or more places is still empty?
161. With AUTH=header, if the X-Member-Email header is missing or names someone who is not an active member, should the server refuse with 401, or should it create a member automatically for new addresses?
