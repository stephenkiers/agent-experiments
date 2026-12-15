# Questions put to the client, and the client's answers

**Q1.** Who may see which claims: can any logged-in member see every claim (names, amounts, descriptions) in GET /claims and GET /claims/{id}, or only their own, with treasurers seeing all? What should a member get for someone else's claim (404 or 403)?

**A.** A member sees only their own claims; treasurers see all of them. What people spend, and what they get turned down for, is their own business. For someone else's claim, give exactly the same 404 and the same words as for a number that doesn't exist. Claim numbers run in order, so any other answer would tell them someone else had claimed.

**Q2.** Can a treasurer approve, reject or mark paid their own claim, or must a different treasurer handle it?

**A.** A treasurer can't approve their own claim. Another treasurer has to, because I buy more than anyone and it mustn't look as if I pay myself. On rejecting or marking paid their own claim, I haven't thought about that. Your call.

**Q3.** Which status transitions are allowed? For example, must a claim be approved before it is paid, and can a rejected claim be reopened or approved later, or an approved claim be rejected? Or is only submitted→approved/rejected and approved→paid allowed, with everything else refused?

**A.** A claim is paid after it's approved. An approved claim can still be rejected, with a reason, right up until it's paid, because approvals by mistake happen. A rejected claim isn't approved later. The member corrects it and sends it again with `POST /claims/{id}/resubmit`, and it keeps its number.

**Q4.** If a treasurer approves, rejects or pays a claim that is already in that state (repeated click or retry), should it succeed quietly with no second email, or be refused with an error (which one)?

**A.** However it's pressed, it must change once and send one mail. Two of us often work through the list on the same evening. Whether the repeat comes back as a quiet success or an error, I haven't thought about. Your call.

**Q5.** Should a treasurer be able to undo or correct a mistaken decision (e.g. revert 'paid', un-reject, move approved back to submitted)? If so, how should that be recorded?

**A.** A paid claim is final. Once the money has left, the service can't get it back, so it shouldn't pretend to. An approved claim can still be rejected with a reason until it's paid. A rejected claim gets corrected and resent by the member, not un-rejected by a treasurer.

**Q6.** When a member is removed (DELETE /members/{id}), what happens to their existing claims, including those awaiting approval or payment: kept and still payable, cancelled/rejected, hidden, or removal blocked until settled?

**A.** Their claims stay. They can still be approved and paid, and the mails still go to that person's old address. They've left the group, but the group still owes them the money.

**Q7.** When a member is removed, should their active sessions and unused login links stop working immediately?

**A.** Yes. A removed member can't log in or send new claims.

**Q8.** How long should a login link stay valid, and should it be usable only once?

**A.** Thirty minutes, and once only. This is about money, and half an hour is enough to find the email.

**Q9.** How long should a session last before the member must log in again (fixed time after login, or after inactivity)?

**A.** A treasurer's session lasts 8 hours, because they may be on the shared laptop in the hall. A member's lasts 30 days, so nobody has to log in on their own phone every time. `POST /logout` ends one at once. Whether that runs from login or from inactivity, your call.

**Q10.** If a login link is requested for an email that is not a member (or was deleted), should the system return 200 and send nothing, behaving as for a member so membership isn't revealed, or return an error?

**A.** Tell them, with a 404 and a line saying to ask the treasurer, and send no mail. The membership list is pinned to the hall noticeboard, so it's no secret. A silent "check your email" leaves people waiting for a mail that never comes.

**Q11.** What amount limits apply to a claim: is there a maximum or minimum, and should zero, negative or non-numeric amounts be refused?

**A.** The largest single claim is £500.00, the setting `largest_claim`. Anything bigger goes to a committee vote and is paid by invoice. A claim for zero or less is refused, and so is anything that isn't a number.

**Q12.** Is the currency always pounds with pence, and should amounts with more than two decimals (e.g. '12.505') or odd formats be refused rather than rounded?

**A.** Always pounds and pence. Take amounts the way people write them: a leading £, no decimals or one, spaces around. Show them back as `12.50`. A third decimal or a comma is refused, never rounded, because rounding someone's money without telling them is how a treasurer loses trust.

**Q13.** How old may spent_on be before a claim is refused (e.g. 90 days, current financial year), and should a future spent_on date or a malformed date be refused?

**A.** It must be sent within 60 days of the spend, the setting `claim_window_days`. Day 60 is still in time, counted in UK dates. A date in the future is refused, and so is a date that isn't a date. Claims from last summer otherwise turn up after the accounts are closed.

**Q14.** Is a receipt required on a claim, and are there other rules (maximum amount, maximum age of spent_on) that may change later and should be kept configurable? What are the current values?

**A.** A claim of £10.00 or more must say where its receipt is, as a short text called `receipt`, like "paper, in the green tin". Under that, no receipt is needed. The limits are settings a treasurer can change with `GET`/`PUT /settings`, since the committee votes on them each year. Today `receipt_from` is "10.00", `second_approval_over` is "100.00", `claim_window_days` is 60, `largest_claim` is "500.00" and `mileage_rate` is "0.45".

**Q15.** May description be empty, and is there a maximum length?

**A.** It can't be empty, and it's at most 140 characters. That's the width of the column in the spreadsheet.

**Q16.** Must a rejection include a non-empty reason (with any maximum length), and should the reason be included in the rejection email to the member?

**A.** Yes, a rejection needs a reason, and a blank one is refused. The `rejected` mail carries it word for word, because the reason is what lets them fix it. On a maximum length, I haven't thought about that. Your call.

**Q17.** Can there be more than one treasurer: can a treasurer create other treasurers via POST /members (treasurer: true) or promote/demote members, and how should the role be handed over?

**A.** Yes, there'll be two or three of us. How treasurers are added, promoted or handed over, I haven't thought about. Your call.

**Q18.** Should a treasurer be prevented from removing themselves or the last remaining treasurer, i.e. must there always be at least one treasurer?

**A.** The last treasurer can't be removed. With nobody to approve or add one, it would need the developer. With two, one can remove the other, but the one left then can't be removed.

**Q19.** Should the treasurer(s) be emailed when a new claim is submitted, and should anyone else get other notifications (e.g. a welcome email when a member is added)?

**A.** No mail to treasurers when a claim comes in. Each treasurer gets one mail a day at 18:00 UK time, kind `digest`, listing the claims waiting, and none on a day with nothing waiting. After the plant sale twenty claims come in an hour. On a welcome mail for new members, I haven't thought about that. Your call.

**Q20.** What details should each email contain (claim id, amount, description, reason, etc.)?

**A.** Every mail has to say which claim it's about. "Your claim was approved" on its own tells nobody anything. Ask me about specifics.

**Q21.** Should a claim record and return who approved/rejected/paid it, the rejection reason, and decision/paid timestamps (and any other fields such as a payment reference), and do you want particular names for them?

**A.** Yes. The claim carries its `history`, a list of `{"at", "by", "what"}`, because the examiner asks who approved what and when every year. Marking paid needs the bank `reference` and may give `paid_on`, today if not given, and the claim shows both. The rejection reason is required.

**Q22.** Should every action (submit, approve, reject, paid, member added/removed, login) be recorded in an audit log of who did it and when, and should the treasurer be able to read it?

**A.** For claims, yes: each one carries its own `history` of who did what and when, and whoever can read the claim can read it. Logins and members being added or removed, I haven't thought about. Your call.

**Q23.** Can a member edit or withdraw their own claim before it is decided, and should that be recorded?

**A.** A member can withdraw their own claim while it's still `submitted` with `POST /claims/{id}/withdraw`. It then shows as `withdrawn` and nothing more can happen to it, and that goes in its `history`. Editing a claim that's still waiting, I haven't thought about. Your call.

**Q24.** Do you want any timed behaviour, such as reminders to the treasurer or member about claims left unapproved or approved-but-unpaid for N days, or expiry of old claims or login links? If so, what timings, who receives them, and should a reminder be sent only once per claim?

**A.** When a claim has been approved for 10 days and still isn't paid, each treasurer gets one mail of kind `overdue` naming it, once per claim, and the member isn't sent it. Approving feels like finishing, and the transfer gets forgotten. Login links run out after 30 minutes. Expiring old claims, I haven't thought about. Your call.

**Q25.** Should POST /members with an email that already exists (compared case-insensitively, including one belonging to a deleted member) be refused, and with what error (e.g. 409)?

**A.** I haven't thought about that. Your call.

**Q26.** If a member double-submits or retries a claim, should near-identical claims (same member, amount, description, spent_on) be refused or treated as duplicates, or always created as new?

**A.** Refused. Same member, amount, spend date and description, while the first isn't rejected or withdrawn, gets a 409 with `duplicate_of` naming the first claim. Paying twice is the mistake that's hard to undo. Compare descriptions ignoring capitals and spaces at the ends.

**Q27.** Should POST /claims accept an optional Idempotency-Key header so retries don't create duplicate claims?

**A.** That's up to you.

**Q28.** Should earlier unused login links stop working when a new one is requested, and should there be a limit on login-link requests per email per hour?

**A.** Yes. Only the newest link works, and asking again ends the older unused ones, because people ask three times and then click the oldest mail. A limit on requests per hour, I haven't thought about. Your call.

**Q29.** If sending an email fails or the server crashes midway through a status change, should the status change still stand and the email be retried afterwards, so it is never lost and never sent twice?

**A.** Yes. A mail that can't be sent doesn't undo the action. It waits and is tried again at least once a minute until it goes, and it goes once. Mail still waiting is kept through a restart.

**Q30.** Must the server survive restarts and crashes without losing members, claims, sessions or unsent emails (and without re-sending emails already sent), and is a brief outage acceptable?

**A.** Yes, nothing is lost on a restart or a hard stop, including mail still waiting to go. Whether a brief outage is fine, I haven't thought about. Your call.

**Q31.** Is there a limit on how much or how many claims a single member can submit in total (per day, month, year, or outstanding at once)?

**A.** I haven't thought about that. Your call.

**Q32.** Should claims be paid only to the claimant, or can they be paid to someone else, and are payment details (bank account) needed on the claim?

**A.** I haven't thought about that. Your call.

**Q33.** Should the treasurer be able to filter GET /claims (e.g. by status or member), and should members be able to list other members or see their own profile, and should the treasurer be able to list members?

**A.** Yes, by status: `GET /claims?status=approved`, and members can filter their own too. Every list is oldest first, because claims are paid in the order they came in. Filtering by member, and who can list members or see a profile, I haven't thought about. Your call.

**Q34.** What should DELETE /members/{id} return for an already deleted or unknown id (404 or 200)?

**A.** I haven't thought about that. Your call.

**Q35.** How long should claims and their history be kept, and may anything ever be truly deleted, or only marked as removed? When a member is removed, should their name/email stay on past claims and the audit trail or be erased?

**A.** When a member is removed their claims stay, and their name still shows on them in the export. The group still owes them, and the books have to add up. How long to keep things otherwise, I haven't thought about. Your call.

**Q36.** Should changing TREASURER_EMAIL after first start add a treasurer or be ignored?

**A.** I haven't thought about that. Your call.

**Q37.** If the clock in now.txt moves backwards or the file is malformed or empty, should I ignore it and use the last good time or the real clock?

**A.** I haven't thought about that. Your call.

**Q38.** Is it enough for backups that all data lives under DATA_DIR so the folder can be copied, or do you want an export endpoint (e.g. CSV of paid claims for the accounts)? Also, should outgoing emails stay in the outbox forever or be cleaned up after some time?

**A.** I want an export: `GET /export/claims.csv` with exactly the spreadsheet's columns, `number,member,category,spent_on,amount,status,paid_on,reference`, for treasurers and the examiner only. The year-end accounts are done in the spreadsheet, and that won't change. Cleaning up the outbox, I haven't thought about. Your call.

**Q39.** Should server logs be kept, for how long, and may they contain member emails? Will the front-end be served from a different address (CORS needed), and what is the real base URL for login links?

**A.** I haven't thought about that. Your call.

**Q40.** Claims over `second_approval_over` (£100.00) need a second approval: must two different treasurers approve, and can the same treasurer not approve twice? While it has only one approval, should the claim stay `submitted` and what should it show (status, who approved)? Is the `approved` mail sent only after the second approval? Is a claim of exactly £100.00 covered (does 'over' mean strictly more than)? If there is only one treasurer, is the claim stuck?

**A.** Yes, a claim over `second_approval_over` needs two different treasurers, as on the bank mandate. Both calls are `POST /claims/{id}/approve`, and the first one answers 200. After the first approval the claim stays `submitted`, the same treasurer approving again changes nothing, and the member gets the `approved` mail only after the second. £100.00 exactly needs one approval, and the limit is checked against the setting at the moment of approval. With only one treasurer, I haven't thought about that. Your call.

**Q41.** Who is 'the examiner' who may download the export? Is it a member with a special role or flag (for example on POST /members) that a treasurer sets, or a separate kind of login? Is it read-only, and may they see anything besides the export (all claims, history)?

**A.** The examiner is a member a treasurer adds with `"examiner": true` on `POST /members`. They are not a treasurer. They can read every claim, with its history, plus `/summary`, `/settings` and the export, and they can change nothing. The accounts are examined once a year, and today that means printing everything.

**Q42.** The export has a `category` column and settings include `mileage_rate` (0.45). Does a claim carry a `category`: is it required, and is it free text or a fixed list (which values)? Can a member claim by miles (sending `miles`), with the server working out miles × rate, fixed at the rate on the day of the claim?

**A.** Each claim has a `category` from a fixed list, kept in `categories.txt` beside `server.py`, one per line, so a treasurer can edit it. `GET /categories` gives it as `{"categories": [...]}`. It starts as seeds and plants, tools, hall hire, refreshments, printing, travel, other. A claim with no category is `other`, and a category not on the list is refused. A member can claim mileage by sending `miles` as a whole number in place of `amount`, paid at the `mileage_rate` of 45p, which is the tax office's rate. A claim with both miles and an amount is refused, no receipt is needed, and a mileage claim with no category is `travel`. Whether the rate is fixed on the day of the claim, I haven't thought about that. Your call.

**Q43.** When a member resubmits a rejected claim, does it go back to `submitted` with the same number? May they change amount, description, spent_on and receipt? Do all the usual rules (60-day window, £500 limit, receipt, duplicate check) apply again to the new values, and is the 60 days counted from spent_on to the resubmit date? Should the earlier version and its rejection stay visible in `history`?

**A.** Yes, it goes back to `submitted` with the same number, because one number per purchase keeps the books readable. The member may change `amount`, `description`, `spent_on`, `receipt`, `category` or `miles`, and anything they don't send stays as it was. Earlier approvals don't carry over, the 60 days aren't counted again, and a resubmit isn't a duplicate. Whether the other limits apply again, and whether the old version shows in history, I haven't thought about that. Your call.

**Q44.** Settings: may any treasurer change them via PUT /settings, and may members or the examiner read them (for example to show limits on screens)? Does a change apply only to claims made from then on (existing claims and resubmits judged by the values at the time of the action)? Should nonsense values (negative amounts, a window of 0 days) be refused, and should changes be recorded (who, when, old and new value)?

**A.** Any treasurer can change them with `PUT /settings`, and a member's `PUT` is refused, since the committee votes on these and nobody should need a developer. A change applies at once and is kept, so an action is judged by the settings as they are when it's taken. A value that makes no sense is refused and nothing changes. The examiner can read them. Whether members can read them, and whether changes are recorded, I haven't thought about that. Your call.

**Q45.** Decision rules: should a treasurer be refused (403) when approving, rejecting or marking paid their own claim? If a decision is repeated on a claim already in that state, should I return 200 with no second email or history entry, or a 409? Is a 409 with a JSON error right for conflicting states (e.g. paid on a submitted claim)? If two treasurers act at the same instant, is first-wins with a 409 for the other acceptable?

**A.** A treasurer approving their own claim is refused, and the claim stays `submitted`. The exact code is your call. Rejecting or paying their own claim, I haven't thought about that. Your call. A repeat must change the claim once and send one mail, and whether it comes back as a quiet success or an error is up to you, as is 409 for conflicting states. If two treasurers act at the same instant, it must happen once with one mail, and nothing must break. How the other one is answered is your call.

**Q46.** What should each email say? For example, should `approved`, `rejected` and `paid` name the claim by number, amount and description, and should `paid` also give the bank reference and paid date? Should the login-link email say anything beyond the link, such as how long it lasts and that it can be used once?

**A.** The subject of the `approved`, `rejected` and `paid` mails has the claim's number and the amount written like `£37.25`. "Your claim was approved" three times over tells nobody anything. The `paid` mail carries the bank reference, and the `rejected` mail carries the reason word for word. Beyond that, including the login mail, I haven't thought about it. Your call.

**Q47.** In the export, should `member` be the member's name, email or id (and which name should past rows show if a name changes or is reused)? Should `number` be the claim id, `amount` plain like 12.50, `paid_on` and `reference` blank until paid, and are withdrawn claims included?

**A.** `member` is the member's name, and a removed member's name still shows. `number` is the claim's number, `amount` is plain like 12.50, and `paid_on` and `reference` stay empty until the claim is paid. There is one row for every claim, withdrawn ones included, oldest first. Which name shows if a name changes, I haven't thought about that. Your call.

**Q48.** In the 18:00 (UK time) digest, which claims count as 'waiting': only `submitted` ones, or also approved-but-unpaid ones? Should each line show number, member, amount and age, and should a treasurer's own claims be listed in their own digest? If the server was down over several 18:00 times, send just one digest for the latest missed time?

**A.** Waiting means `submitted`, including a claim over £100.00 that has only its first approval. Each claim is listed with its number and description. Whether to show member, amount and age, whether to include a treasurer's own claims, and what to do about missed evenings, I haven't thought about that. Your call.

**Q49.** For the 10-day `overdue` reminder: should the clock count from the latest approval (restarting if a claim is rejected, resubmitted and approved again, with a new mail allowed)? Should no mail go out if the claim is paid, rejected or withdrawn first, or if the treasurer receiving it has been removed?

**A.** The ten days run from the approval that made the claim `approved`, and each treasurer gets one `overdue` mail naming it, once per claim. If the claim is rejected or paid first, no mail goes. What happens with a removed treasurer, I haven't thought about that. Your call.

**Q50.** Validation edge cases: is exactly £500.00 allowed (only amounts over it refused)? When marking paid, must `reference` be non-empty (with any length limit), and should `paid_on` be refused if malformed, in the future, or earlier than the spend date?

**A.** £500.00 is allowed, and £500.01 is refused. Anything bigger goes to the committee and is paid by invoice. Marking paid needs a `reference`, because without it nobody can match the claim to the bank statement. A length limit, and checks on `paid_on`, I haven't thought about that. Your call.

**Q51.** If a removed member's email address is added again, should POST /members refuse with 409 (old claims stay with the old person), or bring back the same member and their old claims? If a treasurer is removed or demoted, should their earlier decisions stay in `history` with their name kept?

**A.** I haven't thought about that. Your call.

**Q52.** When a treasurer's decision or a member's claim is refused (e.g. approving their own claim, a missing receipt, a rejected amount), should the JSON error carry a plain-language message that the front-end can show to the user as it stands?

**A.** Yes. Every refusal has `reason`, a plain sentence a member could be shown as it stands. When one input is at fault it also has `field` naming it, like `amount` or `spent_on`, so the screen can put the message beside the right box.

**Q53.** Should members also be emailed on other events: when they withdraw a claim, resubmit one, or are added as a new member? Or should those be silent?

**A.** I haven't thought about that. Your call.

**Q54.** Members and access: should a treasurer see the member list (names, emails, who is a treasurer, who has never logged in), and should a member see their own profile? Can a treasurer submit a claim on behalf of a member without phone or email access? Are the 8-hour treasurer and 30-day member sessions fixed from login (not extended by use), with a promotion or demotion taking effect at once?

**A.** I haven't thought about that. Your call. The sessions are 8 hours for a treasurer and 30 days for a member. Whether they run from login or from last use is your call, as I said.
