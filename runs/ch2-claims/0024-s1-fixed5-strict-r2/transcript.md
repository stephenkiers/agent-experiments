# Questions put to the client, and the client's answers

**Q1.** Should a member see only their own claims in GET /claims and GET /claims/{id}, with the treasurer seeing all, or can every member see everyone's claims? If a member requests someone else's claim, should the answer be 403 or 404?

**A.** A member sees only their own claims. Treasurers see all of them, because what people spend is their own business. Asking for someone else's claim gets 404, with exactly the same words as a claim that doesn't exist. Numbers run in order, so any other answer would tell a member that someone else has claimed.

**Q2.** Which claim status changes are allowed? For example: can a rejected claim be approved later, can an approved claim be rejected before payment, must a claim be approved before it can be marked paid, and is anything final once paid? What should a disallowed change return (e.g. 409)?

**A.** A rejected claim isn't approved later. The member corrects it and sends it again with `POST /claims/{id}/resubmit`, and it keeps its number. An approved claim can still be rejected, with a reason, up until it's paid, because approvals by mistake happen. A paid claim is final, since once the money has left we can't get it back. On whether it must be approved before it's paid, and what status code a refusal gets, I haven't thought about that. Your call.

**Q3.** If the treasurer approves, rejects or marks paid the same claim twice (e.g. a double click), should the repeat succeed quietly with no second email, or be refused with a 4xx?

**A.** What matters to me is that it happens once and only one mail goes. Whether the repeat is a quiet success or a refusal is your call.

**Q4.** Can a treasurer approve, reject or pay their own claim, or must another treasurer do it? If another is required and there is only one treasurer, what happens?

**A.** A treasurer can't approve their own claim. Another treasurer has to, because the treasurer buys more than anyone and it mustn't look as if they pay themselves. What happens when there's only one treasurer I haven't thought about. Your call.

**Q5.** How long should a login link stay valid, and should it be single-use? What should happen (status code) if someone uses an expired or already-used link?

**A.** Thirty minutes, and once only. This is about money, and half an hour is enough to find the email. The status code I'll leave to you.

**Q6.** How long should a session last before the member must log in again (fixed lifetime or idle timeout), and what is returned once it has expired?

**A.** A treasurer's session lasts 8 hours, because they may be on the shared laptop in the hall. A member's lasts 30 days, so they aren't logging in again on their own phone each time. `POST /logout` ends a session at once. What it returns after that is your call.

**Q7.** For POST /login/request with an unknown or deleted email, should the reply always be 200 with no email sent, so that strangers cannot learn who is a member?

**A.** No. An unknown address gets a 404 and a line telling them to ask the treasurer, and no mail goes. The membership list is pinned to the hall noticeboard anyway, and a silent "check your email" leaves people waiting for a mail that never comes.

**Q8.** When a member is deleted, should their sessions and unused login links stop working immediately, and what should happen to their open (submitted/approved but unpaid) claims: keep and still process them, reject or cancel them, or block deletion until settled?

**A.** A removed member can't log in any more. Their claims stay, and they can still be approved and paid, with the mails going to their old address. They left the group, but the group still owes them the money.

**Q9.** Should deleting a member keep their record and name on past claims (marked as removed) for the accounts, rather than hard deleting, and should GET /claims still show their claims?

**A.** Yes, keep them. Their claims stay, treasurers still see them, and their name still shows in the export, because the accounts still need it.

**Q10.** Can the treasurer promote or demote other members later (beyond POST /members with treasurer true), and must at least one treasurer always remain (refusing deletion of the last one)?

**A.** On promoting or demoting later, I haven't thought about that. Your call. But the last treasurer can't be removed. With no treasurer nobody could approve anything or add one, and it would need you.

**Q11.** Can a treasurer delete themselves?

**A.** Not if they're the only treasurer. Then nobody could approve anything or add another.

**Q12.** Can a member edit or withdraw a claim after submitting it, and until when? If not, how is a mistaken claim put right (e.g. the treasurer rejects it)?

**A.** A member can withdraw their own claim while it's still submitted, with `POST /claims/{id}/withdraw`. It then shows as `withdrawn` and nothing more happens to it, which saves the treasurer a rejection. Otherwise it's put right by rejection: the member corrects it and sends it again under the same number.

**Q13.** What makes an amount invalid: zero, negative, more than two decimal places (refuse or round), or above a maximum? Please give the maximum and minimum and the status code returned.

**A.** Zero or less is refused. So is a third decimal place, and it's never rounded, because rounding someone's money without telling them is how a treasurer loses trust. The largest single claim is £500.00, the setting `largest_claim`, since anything bigger goes to the committee and is paid by invoice. The status code is your call.

**Q14.** Are amounts always in GBP, and should values with a currency symbol or thousands separators (e.g. "£12.50", "1,200.00") be accepted or refused?

**A.** Always pounds. A leading £ is fine, as are spaces around it, and "£12.5" is kept as 12.50. A comma is refused, never guessed at.

**Q15.** Should a spent_on date in the future be refused, and how old may spent_on be before a claim is refused (e.g. 30, 60 or 90 days)?

**A.** A future date is refused. A claim must come in within 60 days of the spend, and day 60 is still in time, counted in UK dates. Call the setting `claim_window_days`. Claims from last summer otherwise turn up after the accounts are closed.

**Q16.** Is an empty description refused, and is there a maximum description length?

**A.** Yes, an empty one is refused. The maximum is 140 characters, which is the width of the column in the spreadsheet.

**Q17.** Is a rejection reason mandatory (non-empty), and is there a maximum length?

**A.** Mandatory. A blank reason is refused, because a bare "rejected" just makes the member phone. On a maximum length, I haven't thought about that. Your call.

**Q18.** Should the rejection reason be stored on the claim and shown to the member (on the claim and verbatim in the rejection email), and who may see it?

**A.** The `rejected` mail carries the reason word for word, because the reason is what lets them fix it. Like the rest of the claim, it's the member's business and the treasurers', nobody else's.

**Q19.** Should the treasurer get an email when a new claim is submitted (to all treasurers or only one)? Should members get a confirmation email on submission, and should anyone else be notified besides the claimant?

**A.** No mail to treasurers when a claim comes in. Each treasurer gets one mail a day at 18:00 UK time, kind `digest`, listing what's waiting, and nothing on a day with nothing waiting. After the plant sale twenty claims come in within an hour. On a confirmation to the member, I haven't thought about that. Your call.

**Q20.** If POST /members is given an email that already exists (different capitalisation, or a deleted member's email), should it be refused with 409 or should the old member be re-activated?

**A.** I haven't thought about that. Your call.

**Q21.** Is there a spending limit or approval rule to enforce, such as a cap on total claims or unpaid amount per member per month or year, or a second approver for large amounts?

**A.** A claim over £100.00 needs two different treasurers to approve it, the same as the bank mandate. £100.00 exactly needs only one. Call the setting `second_approval_over`. A per-member cap I haven't thought about.

**Q22.** Are receipts required for claims, or should members be able to attach a receipt or receipt reference, or is that left for the screens later?

**A.** A claim of £10.00 or more must say where its receipt is, in a short text field `receipt`, like "paper, in the green tin". No files. Under that, no receipt is asked for, because nobody keeps the receipt for a ball of twine. Call the limit `receipt_from`.

**Q23.** Should every claim record who decided it and when (approver, timestamps, payment reference), and should every status change be kept as a history with who, when and reason?

**A.** Yes. Each claim carries its `history`, a list of steps with `at`, `by` and `what`, because the examiner asks who approved what and when every year.

**Q24.** Should the paid email carry payment details (date, amount, reference), and should the treasurer be able to add a payment note or reference when marking paid?

**A.** The treasurer must give the bank reference when marking paid, and may give `paid_on`, which is today if left out. The `paid` mail carries the reference. Without it nobody can match a claim to the bank statement.

**Q25.** Does the treasurer need a payment summary (e.g. total owed to each member for approved-but-unpaid claims) to make bank transfers, or is the claim list enough?

**A.** The treasurer needs the totals. `GET /summary` gives three sums, `waiting`, `owed` and `paid` this year, exact to the penny. It's the first thing asked at every committee meeting. Ask me about specifics.

**Q26.** Should approved-but-unpaid claims trigger reminder emails (to the member or the treasurer) after some number of days, and if so after how many days and what exactly happens?

**A.** Yes. When a claim has been approved for 10 days and isn't paid, each treasurer gets one mail of kind `overdue` naming the claim, once per claim. The member isn't sent it. Approving feels like finishing, and the member is too polite to ask.

**Q27.** Should a submitted claim that nobody has decided for N days trigger a reminder to the treasurer or be auto-expired? If so, after how long?

**A.** Waiting claims are in the treasurer's evening digest every day anyway. Beyond that, I haven't thought about that. Your call.

**Q28.** If a member double-submits the same claim (same amount, description, date) within moments, should I return the original claim or create two claims?

**A.** Neither. The second one is refused with 409, and `duplicate_of` names the first claim's number. Paying twice is the mistake that's hard to undo.

**Q29.** If sending an email fails or the server restarts partway through an action, should the status change still stand and the email be retried later, so nobody is told twice or never?

**A.** Yes. The action stands, and the mail waits and is tried again at least once a minute until it goes, once. Waiting mail survives a restart. Otherwise nobody knows which approvals to redo.

**Q30.** Should requesting a new login link invalidate earlier unused links for that email, and should repeated requests for one address be rate-limited (e.g. one email per minute, or N per hour)?

**A.** Yes. Only the newest link works, because people ask three times and then click the oldest mail. On rate limiting, I haven't thought about that. Your call.

**Q31.** How long must claim and payment records be kept (e.g. 6 years for accounts), and should anything ever be purged?

**A.** I haven't thought about that. Your call.

**Q32.** Do you want a log of logins and treasurer actions kept for auditing, and for how long?

**A.** I haven't thought about that. Your call.

**Q33.** Is a single server process with plain files under DATA_DIR fine for backup (copying the folder), or do you need a specific backup or export format such as CSV for the accounts?

**A.** I need a CSV, `GET /export/claims.csv`, with exactly the spreadsheet's columns: `number,member,category,spent_on,amount,status,paid_on,reference`. It's for treasurers and the examiner only, because the year-end accounts are done in the spreadsheet.

**Q34.** Should settings such as login-link lifetime, session lifetime, base URL (garden.example), sender address and claim limits be configurable via environment variables rather than fixed in code?

**A.** The money limits and day counts should be settings a treasurer can change without a developer, through `GET /settings` and `PUT /settings`, taking effect at once and kept. The committee votes on them at the annual meeting.

**Q35.** For a claim over £100.00 that needs two approvals: what status does it show after the first approval (still 'submitted' or something else)? Must the two approvers be different treasurers, and can a treasurer who is the claimant count as one of them? If there is only one treasurer, or no other eligible treasurer (including when the only other one is removed or demoted while the claim is pending), should the claim simply wait until another treasurer exists?

**A.** After the first approval it still shows `submitted`, and the member isn't told anything until the second. Both approvals go through the same `POST /claims/{id}/approve`, and the first one answers 200. Yes, it needs two different treasurers, and if a treasurer sent the claim in, both approvals must come from other treasurers, the same as the bank mandate. What happens when there's only one treasurer or no other eligible one, I haven't thought about. Your call.

**Q36.** When a rejected claim is resubmitted, which fields may change (amount, description, spent_on, receipt)? Are all earlier approvals cleared so it needs fresh approvals from scratch, and does it go back to 'submitted'? Must it pass all rules again at resubmit time (60-day window counted from the original spent_on, £500 cap, receipt, duplicate check)? Is the window checked only on submission/resubmission and not at approval, and is 'today' the UK calendar date (BST/GMT aware)? Also: can a withdrawn claim ever be resubmitted, and should approve/reject/paid on a withdrawn claim be refused with 409 if a withdrawal and a treasurer action happen at the same time?

**A.** On a resubmit the member may change `amount`, `description`, `spent_on`, `receipt`, `category` or `miles`, and anything not sent stays as it was. It goes back to `submitted`, and earlier approvals don't carry over. The 60 days aren't counted again, and a resubmit of a rejected claim isn't a duplicate. Whether the other rules are checked again, and whether the window is checked at approval, I haven't thought about. Your call. Days are counted in UK dates. A withdrawn claim is finished, so it can't be resubmitted or approved. The status code for that is your call.

**Q37.** Can a claim be marked paid only from fully approved (two approvals if needed), refused with 409 from submitted or rejected? May the treasurer who approved a claim also mark it paid, and may a treasurer pay their own claim (or must another treasurer)? If the bank reference or paid date was entered wrongly, can it be corrected afterwards with the history kept, or is a paid claim fully locked?

**A.** I haven't thought about whether it must be approved first, who may mark it paid, or correcting a wrong reference afterwards. Your call.

**Q38.** How should the duplicate check (409) work: only within the same member's claims, against claims in all statuses or ignoring withdrawn and rejected ones (so a corrected claim can be sent again), for how long (forever or only a short period), and is the amount compared as a value (12.5 equals 12.50)?

**A.** It's the same member, the same amount, the same spend date and the same description, with capitals and spaces at the ends ignored. It only counts while the first claim isn't rejected or withdrawn. There's no time limit beyond that. Amounts are pounds, so 12.5 and 12.50 are the same. The refusal is 409, with `duplicate_of` holding the first claim's `id`.

**Q39.** Which settings must GET/PUT /settings contain and accept (largest_claim 500.00, claim_window_days 60, second_approval_over 100.00, receipt_from 10.00, and also overdue days 10, digest time 18:00, login-link and session lifetimes, description max 140)? What value formats and validation rules apply (money as strings like "500.00", no negatives, window ≥ 0)? Who may read and who may change them (treasurers only, any treasurer), and should each change be recorded in the audit history with who, when, old and new value?

**A.** The settings are five: `receipt_from`, `second_approval_over`, `claim_window_days`, `largest_claim` and `mileage_rate` (45p a mile, `"0.45"`). Money is written as strings like `"10.00"`, and `claim_window_days` is a whole number. A value that makes no sense is refused and nothing changes. Any treasurer can change them, and the examiner can read them. Recording each change I haven't thought about. Your call.

**Q40.** When a setting such as second_approval_over, receipt_from or claim_window_days is changed, does it apply only to new claims or also to claims already submitted or approved? Should the rule values in force at each decision be recorded in that claim's history?

**A.** The two-approval limit is tested when the approval is given, against the setting as it is then. For the others, and for recording the values in force, I haven't thought about that. Your call.

**Q41.** Can a treasurer promote or demote an existing member (e.g. PUT /members/{id} with treasurer), and is demoting the last treasurer refused with 409? Do a demoted treasurer's sessions drop to member rights immediately, and do their earlier approvals on unpaid claims still count toward the two-approval rule?

**A.** I haven't thought about promoting or demoting. Your call.

**Q42.** When a member is removed: do their sessions end at once (401), can they still view anything, and do their claims stay (even open ones)? Can a login email request for a removed member return the same 404 as an unknown address? Is re-adding the same email (compared case-insensitively, stored trimmed) refused with 409, or allowed and restoring the same member id and old claims, or creating a new member with a new id?

**A.** A removed member can't log in any more. Their claims stay, open ones too, and they can still be approved and paid, with the mails going to their old address. The group still owes them the money. The login reply for a removed member, and re-adding the same email, I haven't thought about. Your call.

**Q43.** What do the amounts in GET /summary mean: 'waiting' (submitted only, and do half-approved over-£100 claims count as waiting or owed?), 'owed' (approved but unpaid), and 'paid this year' (by paid_on; calendar year or financial year, and if financial which start month)? Should GET /summary and GET /export/claims.csv return 403 for ordinary members?

**A.** `waiting` is claims waiting for approval, and a claim over £100 with one approval is still waiting. `owed` is approved but not paid. `paid` is what was paid in the group's year, 1 April to 31 March, because that's the year in the constitution. All three are strings like `"25.00"`, exact to the penny. The summary and the export are refused for ordinary members, and the exact status code is your call.

**Q44.** The CSV has a 'category' column but claims have no category field: should members send an optional 'category' on claims (free short text or fixed values) or should the column stay empty? What should the 'member' column contain (name, id or email), what formats do 'paid_on' and 'amount' use (YYYY-MM-DD, 12.50), and should the export include every claim ever or be filterable by year?

**A.** Each claim has a `category` from a list kept in `categories.txt` beside `server.py`, one per line, so a treasurer can edit it. `GET /categories` shows the list. To start with it's seeds and plants, tools, hall hire, refreshments, printing, travel and other. A claim with no category is `other`, a mileage claim with none is `travel`, and a category not on the list is refused. In the CSV, `member` is the member's name, amounts look like 12.50, and `paid_on` and `reference` stay empty until it's paid. Every claim goes in, oldest first. A year filter I haven't thought about.

**Q45.** For the daily 18:00 UK digest and the overdue reminders: does 'waiting' mean submitted claims only or also approved ones awaiting a second approval or payment? Should they go only to current treasurers (not removed ones), and what should the digest list (claim number, member name, amount)? Is overdue counted as 10 full days from final approval (the second approval for large claims)? If the server was down at the scheduled time, should missed mails be sent once on startup, and must a digest or overdue mail never be sent twice for the same day or claim, even across restarts?

**A.** The `digest` lists claims waiting for approval, including one over £100 that has had its first approval, each with its number and description. There's exactly one a day, and none on a day with nothing waiting. Overdue counts 10 days from the approval that made the claim `approved`, so the second approval on a big one. It goes once per claim. Removed treasurers, and mail missed while the server was down, I haven't thought about. Your call.

**Q46.** What may each role see on claims: can treasurers see the claimant's name and email, and should members see their claim's history with step and time but with approver names hidden (treasurers see names)?

**A.** A member sees only their own claims, and treasurers see all of them. Beyond that, I haven't thought about which names or emails show to whom. Your call.

**Q47.** Which emails should members receive: only approved, rejected and paid mails, or also a confirmation when they submit, withdraw or resubmit, and a mail when the first of two approvals is given (or only on final approval)?

**A.** Members get the `approved`, `rejected` and `paid` mails. On a claim over £100 they're told only after the second approval. Mails for submitting, withdrawing or resubmitting I haven't thought about. Your call.

**Q48.** How long should the audit history (approvals, rejections, payments) and the login/treasurer-action log be kept, may anything be purged, and may sent outbox mail files be cleaned up after some time? Should the server also write a plain-text log of requests and errors to a file under DATA_DIR?

**A.** I haven't thought about keeping or purging anything. Your call. The request log is up to you.

**Q49.** Is it acceptable to store data as JSON files under DATA_DIR written atomically (write then rename), with no database, so a consistent backup can be taken by copying the folder while the server runs? Should the base URL in login links (https://garden.example) and the sender address be configurable by environment variable with those defaults?

**A.** Each claim must be kept as its own readable file, `DATA_DIR/claims/<number>.json`, updated on every change, so the examiner or the next treasurer can open one without the program. The rest of the storage, and the base URL and sender address, are up to you.
