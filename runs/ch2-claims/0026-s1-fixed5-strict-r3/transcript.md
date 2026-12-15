# Questions put to the client, and the client's answers

**Q1.** Can a regular member see only their own claims (treasurers seeing all) in GET /claims and GET /claims/{id}, or can anyone logged in see everyone's claims? Can a member see someone else's rejection reason?

**A.** A member sees only their own claims, and treasurers see all of them. That goes for the list and for a single claim, so no, a member never sees someone else's rejection reason. What people spend, and what they get turned down for, is their own business.

**Q2.** Can a treasurer approve, reject or pay their own claim, or must a different treasurer do it?

**A.** A treasurer cannot approve their own claim; another treasurer has to. The treasurer buys more than anyone, and it must not look as if they pay themselves. Rejecting or paying their own claim I haven't thought about. Your call.

**Q3.** Which status changes are allowed? Must a claim be approved before it is paid (submitted→approved/rejected, approved→paid only)? Should the server refuse invalid changes (e.g. approving a paid or rejected claim) and with which status code? Is repeating the same action (approving or paying twice) an error or a harmless no-op with no second email? Can a treasurer reverse a decision (reopen a rejected claim, un-approve, mark a paid claim unpaid)?

**A.** An approved claim can still be rejected, with a reason, until it is paid. A paid claim is final, so it can never be marked unpaid, because once the money has left the service can't get it back. A treasurer reopening a rejected claim I haven't thought about. The rest, including the status codes and repeated actions, is your call.

**Q4.** Is there a rule that decides which claims need treasurer approval (e.g. an amount threshold, a second treasurer's sign-off above some amount, receipts required), or does a treasurer decide every claim by hand?

**A.** A treasurer decides every claim, but a claim over £100.00 needs two different treasurers to approve it, the same as the bank mandate. After the first approval it is still `submitted`, and £100.00 exactly needs only one. Make the limit a setting called `second_approval_over`. Separately, a claim of £10.00 or more must say where its receipt is, in a short text field `receipt`, with the limit in the setting `receipt_from`.

**Q5.** What counts as a valid amount: is there a maximum or minimum, and what happens with zero, negative, non-numeric, more than two decimals, very large values, or formats like "12.5", "12", "£12.50" and "1,200.00"?

**A.** Take amounts the way people write them: a leading `£`, no decimals or one, and spaces around are all fine, and show them back as `12.50`. A third decimal or a comma is refused, never rounded, because rounding someone's money without telling them loses trust. So `1,200.00` is refused. Zero or less is refused, and the largest single claim is £500.00, set by the setting `largest_claim`, because anything bigger goes to the committee.

**Q6.** What counts as a valid spent_on: is a future date refused, and how old can it be (e.g. a 30/60/90-day deadline or a financial-year cut-off)?

**A.** A future spend date is refused. A claim must be sent within 60 days of the day the money was spent, counted in UK dates, and day 60 is still in time. Claims from last summer turn up after the accounts are closed. Make it the setting `claim_window_days`.

**Q7.** Can a member withdraw or edit a claim after submitting it, and until which status?

**A.** A member can withdraw their own claim while it is still `submitted`, with `POST /claims/{id}/withdraw`. It then shows as `withdrawn` and nothing more can happen to it. Editing a claim that is still waiting I haven't thought about. Your call.

**Q8.** When a claim is rejected, can the member correct and resubmit it, or must they send a fresh claim?

**A.** They correct it and send it again, and it keeps its number. Most rejections are a wrong amount or a missing receipt, and one number per purchase keeps the books readable. Call it `POST /claims/{id}/resubmit`.

**Q9.** When a member is deleted (DELETE /members/{id}), what happens to their open (submitted or approved) claims? Should unpaid approved claims still be payable, and should their past claims remain visible and be kept for the accounts? Can a member with unpaid approved claims be deleted at all?

**A.** Their claims stay and can still be approved and paid, and the mails still go to that person's old address. They've left the group, but the group still owes them the money. Their past claims are kept, and their name still shows in the export.

**Q10.** When a member is deleted, should their sessions stop working immediately and their login links be blocked?

**A.** Yes, a removed member can't log in or send new claims any more.

**Q11.** How long should a login link stay valid, and is it single-use?

**A.** Thirty minutes, and once only. This is about money, and half an hour is enough to find the email.

**Q12.** How long should a session last before it returns 401?

**A.** A treasurer's session lasts 8 hours and a member's lasts 30 days. A treasurer may be on the shared laptop in the hall, while a member on their own phone shouldn't have to keep logging in. `POST /logout` ends a session at once.

**Q13.** Should POST /login/request for an unknown or deleted email give the same 200 response as for a known one (sending no email), or reveal that the address is not a member?

**A.** Tell them, with a 404 and a line saying to ask the treasurer, and send no mail. The membership list is pinned to the hall noticeboard, so it's no secret, and a silent "check your email" leaves people waiting for a mail that never comes.

**Q14.** Should login link requests be rate-limited per email (how many per hour), and should a new link request invalidate the earlier link?

**A.** I haven't thought about rate limits. Your call. On the second part, yes: only the newest link works, and asking for a new one ends that person's older unused links, because people ask three times and then click the oldest mail.

**Q15.** Can there be several treasurers? Can a treasurer promote another member to treasurer or demote one (e.g. when the role changes hands each year), and how? Can a member be created as a treasurer? Must the last remaining treasurer be protected from deletion or demotion, including a treasurer deleting themselves?

**A.** There are two or three of us. The last treasurer can't be removed, including by removing themselves, because with no treasurer nobody can approve anything or add a new one. Promoting, demoting and creating members as treasurers I haven't thought about. Your call.

**Q16.** Should the claim record and show who approved, rejected or paid it and when (an audit trail), so the treasurer can account to the group later?

**A.** Yes, the examiner asks this every year. Each claim carries a `history`: a list of steps, each with `at`, `by` and `what`.

**Q17.** Is the rejection reason required and non-empty, is there a length limit, should it be shown on the claim, and should it be included in the rejection email? Is a description required, and is there a maximum length?

**A.** A rejection must have a reason, and a blank one is refused. The `rejected` mail carries it word for word, because the reason is what lets the member fix it. A description is required and can be at most 140 characters, which is the width of the column in the spreadsheet. A length limit on the reason, and showing it on the claim, I haven't thought about. Your call.

**Q18.** Who should be emailed on each event? Should the treasurer(s) be emailed when a new claim arrives, and should the claimant be emailed on every status change, including on submission?

**A.** Treasurers get no mail when a claim comes in. Each treasurer gets one mail a day at 18:00 UK time, of kind `digest`, listing the claims waiting, and nothing on a day with nothing waiting. The member is mailed when their claim is approved, rejected (with the reason) and paid. A mail on submission I haven't thought about.

**Q19.** Should there be reminders or timed actions, e.g. reminding the treasurer (or the member) about claims left undecided or approved-but-unpaid after N days, and how often? Should anything auto-expire or auto-reject?

**A.** When a claim has been approved for 10 days and still isn't paid, each treasurer gets one mail of kind `overdue` naming the claim. It goes once per claim, and not to the member. Approving feels like finishing, and the transfer gets forgotten. Reminders about undecided claims, or anything expiring on its own, I haven't thought about.

**Q20.** Should a member's email be unique and compared case-insensitively? What should POST /members do if the email already exists (409, return the existing member, or re-activate)? Can a deleted member's email be re-added later?

**A.** I haven't thought about that. Your call.

**Q21.** If the same claim is submitted twice (same member, amount, description and date, e.g. a double-click or retry), should I treat it as a duplicate and return the existing claim, refuse it, or create a second claim?

**A.** Refuse it with a 409 and put `duplicate_of` in the body with the first claim's number. It counts as a duplicate while the first is not rejected or withdrawn. Paying twice is the mistake that's hard to undo.

**Q22.** Is there a cap on how much one member can claim in total (per month, per year, or while claims are unpaid), a limit on open claims per member, or a group budget that should stop approvals?

**A.** I haven't thought about that. Your call.

**Q23.** Should members be able to list members (GET /members), and who can see other members' emails?

**A.** I haven't thought about that. Your call.

**Q24.** Should GET /claims support filtering (e.g. by status or member) for the treasurer's convenience?

**A.** Yes, `GET /claims?status=approved` and so on, and every list is oldest first by when the claim was sent in, because claims are paid in the order they came in. Filtering by member I haven't thought about.

**Q25.** Do you need reporting, such as totals paid per month or per member, or an export of claims for the group's accounts?

**A.** Yes to an export: `GET /export/claims.csv`, with exactly the spreadsheet's columns `number,member,category,spent_on,amount,status,paid_on,reference`, for treasurers and the examiner. Also `GET /summary`, giving `waiting`, `owed` and `paid` totals to the penny, because it's the first thing asked at every committee meeting. Totals per month or per member I haven't thought about.

**Q26.** If the server crashes or restarts between saving a status change and writing the email, must the email still be sent afterwards (persisted pending-mail queue)? Should pending login links, sessions and unsent emails survive a restart?

**A.** Yes, a mail that hasn't gone must still go, and only once, and mail still waiting is kept through a restart. Whether login links and sessions survive a restart I haven't thought about. Your call.

**Q27.** Should the outbox files be cleaned up or kept forever, and will a real mail sender later pick them up and need a sent/unsent marker?

**A.** How mail is sent will change, because we'll move to the web host's mail service next year. When `MAIL_COMMAND` is set, each mail is handed to that command as JSON on its standard input, and nothing is written to the outbox. Cleaning up the outbox I haven't thought about.

**Q28.** Do you want receipts or attachments on claims later, and should I leave room for that in the stored data now?

**A.** No pictures. The receipt is just a short text saying where it is, like "paper, in the green tin", in a field called `receipt`.

**Q29.** How long must claim records, status history and sent emails be kept, and is there any accounting or data-protection rule about deleting them after a period?

**A.** I haven't thought about that. Your call.

**Q30.** Is storing data as plain JSON files in DATA_DIR acceptable, and is it fine for the group to back up by copying DATA_DIR?

**A.** Keep each claim as its own readable file, `DATA_DIR/claims/<number>.json`, updated on every change. Then the examiner or the next treasurer can open one claim without the program. Backup I haven't thought about.

**Q31.** Should limits (maximum amount, link and session lifetimes, etc.), the sender from-address, the login link domain (garden.example) and the group name in emails be configurable by environment variable without code changes?

**A.** The money limits and day counts should be settings a treasurer can change without a developer: `receipt_from`, `second_approval_over`, `claim_window_days`, `largest_claim` and `mileage_rate`, through `GET` and `PUT /settings`. The committee votes on these at the annual meeting. The from-address, link domain and group name I haven't thought about.

**Q32.** Is there a limit on the number of members (about 80) that I should enforce?

**A.** I haven't thought about that. Your call.

**Q33.** What should the server log, and should logs avoid including emails and tokens?

**A.** I haven't thought about that. Your call.

**Q34.** Who will run and upgrade this, and should I include a short README on setup, environment variables, backup and restore?

**A.** I haven't thought about that. Your call.

**Q35.** How does mileage work? Do members send miles instead of an amount, is the amount miles times `mileage_rate` (in pounds per mile), is it a separate claim type or endpoint with its own limits, and who is told what? What default should `mileage_rate` have? If mileage isn't needed yet, should I only store the setting?

**A.** Members send whole miles in place of an amount on the same `POST /claims`, as a field called `miles`, and the amount is miles times `mileage_rate`, which starts at "0.45" because 45p is the tax office's rate. A claim with both miles and an amount is refused, and half miles are refused. A mileage claim never needs a receipt. Separate limits and who is told what I haven't thought about. Your call.

**Q36.** What is `category` in the export? Is it a field members send with a claim, is it required, and is it a fixed list of allowed values (what are they) or free text? If it needs no input, may I leave it empty or optional?

**A.** Each claim has a `category` from a list, because the accounts are reported by category and the committee adds one most years. The list is a plain text file, `categories.txt` beside `server.py`, one per line, that a treasurer can edit, starting with seeds and plants, tools, hall hire, refreshments, printing, travel and other. It's optional: a claim with none is `other`, and one not on the list is refused. Give the list out at `GET /categories`.

**Q37.** What are `paid_on` and `reference` in the export? Does the treasurer send a payment reference (e.g. a bank transfer ID) and optionally a date when marking a claim paid, is the reference required, and does `paid_on` default to today's UK date? Or is `reference` generated by the server?

**A.** The treasurer must give the bank `reference` when marking a claim paid, because without it nobody can match the claim to the bank statement. They may give `paid_on`, and without it it's today. The server doesn't make the reference up, and the `paid` mail carries it.

**Q38.** What can a treasurer do with their own claims? For an over-£100 claim by a treasurer, must two other treasurers approve it, or is one enough, and what happens with only 2 treasurers (stuck until a third exists)? May they reject or pay their own claim? Who may mark a claim paid, and may the approver also pay it? My default: they can't approve, reject or pay their own claim, and any other treasurer, including the approver, may pay.

**A.** A treasurer can't approve their own claim. For one of theirs over £100.00, both approvals must come from other treasurers, so it mustn't look as if they pay themselves. What happens with only two treasurers, rejecting or paying their own claim, and whether the approver may pay I haven't thought about. Your call.

**Q39.** For a claim over £100 (two approvals), should a second approval by the same treasurer be refused, and can the claimant's own approval never count? Can a different treasurer still reject a claim that has one approval? Should rejecting wipe any earlier approvals so fresh ones are needed, and should the first approver be shown in the history?

**A.** The same treasurer approving again changes nothing, and the claimant's own approval never counts. While it has one approval it's still `submitted`. When a rejected claim is sent again, earlier approvals don't carry over, so it needs fresh ones. The first approver shows in `history` as a step with `what` set to `first approval`.

**Q40.** When a rejected claim is resubmitted, may the member change amount, description, spent_on and receipt? Are the 60-day window (counted to the resubmission day or from the original submission), the £10/£100/£500 rules and the duplicate check applied to the new values? Do earlier approvals reset, does the claim return to `submitted` with a new or original place in the oldest-first order, does history keep earlier values, and are treasurers or the member emailed at once or only via the digest?

**A.** They may change `amount`, `description`, `spent_on`, `receipt`, `category` or `miles`, and anything not sent stays as it was. Earlier approvals don't carry over, and the 60 days aren't counted again. Sending a rejected claim again isn't a duplicate. The other limits, its place in the order, keeping earlier values and the mails I haven't thought about. Your call.

**Q41.** Who may read and change `GET/PUT /settings`, and who may use the export and summary (treasurers only, members get 403)? What are the default values (assumed receipt_from £10.00, second_approval_over £100.00, claim_window_days 60, largest_claim £500.00)? What should the PUT body look like (money as strings like "100.00", counts as whole numbers), are there sanity limits (no negatives), and should each change be recorded with who and when? Do changes apply only to claims submitted afterwards or also to claims already waiting and to resubmissions?

**A.** Only a treasurer may change the settings with `PUT /settings`, and a member's `PUT` is refused. The committee votes on these at the annual meeting. Your defaults are right, plus `mileage_rate` at "0.45". Money goes as strings like "100.00", `claim_window_days` as a whole number, and a value that makes no sense is refused with nothing changed. A change applies at once and is kept, and the £100 limit is tested when the approval is given. The examiner can read the settings, `/summary` and the export too. Recording who changed a setting I haven't thought about.

**Q42.** For boundaries and duplicates: is a claim of exactly £500.00 accepted, and is exactly £10.00 required to have a receipt? Is a blank or whitespace-only `receipt` treated as missing? Is a claim spent today accepted, and is the 60-day window counted by UK calendar date, with day 60 open until 23:59 UK time? Are duplicates the same member, amount and spent_on with a description that differs only in case or spaces, or only an identical description?

**A.** £500.00 exactly is taken, and £10.00 exactly needs a receipt. A spend date today is fine, since only the future is refused. The 60 days are counted in UK dates and day 60 is still in time. For duplicates, descriptions are compared without regard to capitals or spaces at the ends. A blank `receipt` I haven't thought about. Your call.

**Q43.** Can the treasurer role be changed after creation, via POST /members with `treasurer` true and PUT /members/{id}, by any treasurer only, with the last treasurer protected from demotion or deletion? Should a removed treasurer stop getting digests and overdue mails, and should treasurers be able to see who receives them?

**A.** The last treasurer can't be removed, because then nobody could approve anything or add a new one. Changing the role afterwards, demotion, and who gets the digests I haven't thought about. Your call.

**Q44.** For the 18:00 UK digest and the 10-day overdue mail: does the digest list all `submitted` claims (including ones with one of two approvals), and should a treasurer's own claims be left out of their digest? Is it sent on days when only already-listed claims remain waiting? Is the overdue clock counted from the final approval, and is it sent at most once per claim, or again if the claim is rejected and later approved again? If the server was down when a mail was due, should it be sent on restart or skipped? Do claims of removed members still count as waiting?

**A.** The digest lists every claim still waiting, including one over £100.00 with one approval, and it goes every day there's something waiting, even if it was listed before. The `overdue` mail counts ten days from the approval that made the claim `approved`, and it goes once per claim. A removed member's claims still count, because the group still owes them. Leaving out a treasurer's own claims, a second approval round, and mail due while the server was down I haven't thought about. Your call.

**Q45.** Which mails does a member get? Is it only approved, rejected and paid, with none for submit, withdraw or resubmit, and does the approved mail go only on the final approval? Which address is used if the member's email has since changed? If `MAIL_COMMAND` fails, should the mail stay pending and be retried (how often, how many tries)? May I make the login link base (default https://garden.example/login) and the group name environment variables, and should the from-address be in the mail JSON?

**A.** A member gets mail when their claim is approved, rejected and paid, and for a claim over £100.00 the `approved` mail only goes after the second approval. If `MAIL_COMMAND` fails, the action stands and the mail waits, tried again at least once a minute until it goes, and it goes once. The JSON has just `to`, `subject`, `body` and `kind`. Mails on submit, withdraw or resubmit, a changed email, and the link base and group name I haven't thought about. Your call.

**Q46.** Members and access: is a member's email unique ignoring case, with a duplicate returning 409, and can a removed member's address be re-added as a new member? Can ordinary members list members or see others' emails (default: treasurers only)? Do members see the full history with treasurer names and the rejection reason on their own claims, with others' claims returning 404? Can only the claimant withdraw or resubmit, and is login-link requesting limited to 5 per email per hour (then 429, no mail)?

**A.** Asking for another member's claim gives exactly the same 404 and the same words as a claim that doesn't exist, because claim numbers run in order and a different answer would give things away. Only the claimant can withdraw or resubmit. Unique emails, listing members, what members see in the history, and rate limits I haven't thought about. Your call.

**Q47.** In `GET /summary`, do `waiting` = total of `submitted` claims, `owed` = total of `approved` claims and `paid` = total of `paid` claims, with rejected and withdrawn left out? In the export, how should the `member` column be written (name, email or id), how should amount, spent_on and paid_on be formatted, and should a deleted member's name still show?

**A.** `waiting` and `owed` are right, but `paid` is claims paid this year, not all paid claims ever. Rejected and withdrawn are left out, and it's exact to the penny. In the export, `member` is the member's name, and a removed member's name still shows. `paid_on` and `reference` stay empty until it's paid, and rows run oldest first. Date formats I haven't thought about.

**Q48.** If a repeated action arrives (approve an approved claim, pay a paid claim, withdraw a withdrawn claim), may I answer 200 with no change and no second mail, while a genuinely invalid change (pay a rejected claim) gets 409? If two treasurers act on the same claim at once, may I serialise them so the second gets 409 if the action is no longer valid?

**A.** Repeated actions and status codes are your call. Two treasurers marking the same claim paid at the same moment must pay it once: one change and one mail. Nothing must be lost if the server is stopped hard just after. How you serialise it is up to you.

**Q49.** Storage and operations: should claim `number` be an incrementing integer from 1 that equals the `id` and is never reused? Where under DATA_DIR should members, settings, sessions, login tokens and the mail queue live, as readable JSON files, with sessions and links surviving restarts? Should everything be kept forever with no automatic deletion, and the stdout log leave out emails and tokens? Should files carry a schema version with automatic migration on start, and should the README cover setup, environment variables, backup and restore, and moving to MAIL_COMMAND, and at what level, given who will run it?

**A.** The number isn't a plain count. It's the year and a count, like `2027-001`, starting again each calendar year and never used twice, and it's the claim's `id` as a string. That matches the paper forms in my folder. Each claim lives in `DATA_DIR/claims/<number>.json`, and mail still waiting is kept through a restart. The rest of the storage, retention, logs and README is your call, and schema versions are up to you.
