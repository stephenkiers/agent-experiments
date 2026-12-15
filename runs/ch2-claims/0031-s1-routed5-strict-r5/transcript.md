# Questions put to the client, and the client's answers

**Q1.** Which claims can members see in GET /claims and GET /claims/{id}: only their own, or everyone's (the contract says 'anyone logged in')? Do treasurers see all claims, and what status should a member get when viewing someone else's claim (403 or 404)?

**A.** A member sees only their own claims, and treasurers see all of them. What people spend, and what they get turned down for, is their own business. Someone else's claim should get exactly the same 404 and the same words as a claim that doesn't exist. Claim numbers run in order, so any other answer tells them someone claimed.

**Q2.** Which claim status transitions are allowed? For example, submitted→approved/rejected and approved→paid only. What should happen when a treasurer approves, rejects or pays a claim in the wrong state (paying a 'submitted' claim, acting on an already rejected or paid claim, or repeating the same action)? Should it be refused with 4xx (e.g. 409) or treated as a harmless repeat, and should a repeat send no extra email?

**A.** A paid claim is final, so anything done to it is refused. Once the money has left, the service can't get it back. For the other cases, the status code and whether a repeat is harmless, I haven't thought about it. Your call.

**Q3.** Can a treasurer approve, reject or mark as paid their own claim, or must another treasurer do it? What happens if there is only one treasurer, and should other treasurers be told when it happens?

**A.** A treasurer can't approve their own claim; another treasurer has to. I buy more for the garden than anyone, and it must not look as if I pay myself. I haven't thought about rejecting or paying their own, the single-treasurer case, or telling the others. Your call.

**Q4.** How long is a login link valid, is it single use, and what should happen (which status) when it is expired, already used or unknown? Does requesting a new link invalidate earlier unused ones? (Suggestion: single use, 15 minutes.)

**A.** Thirty minutes, and once only. This is about money, and half an hour is enough to find the email. Asking for a new link ends the older unused ones, so only the newest works, because people ask three times and then click the oldest mail. I haven't thought about which status for a bad link. Your call.

**Q5.** How long does a session last (fixed expiry or sliding with use), and what should happen once it expires (401)? (Suggestion: 24 hours.)

**A.** A treasurer's session lasts 8 hours and a member's lasts 30 days. A treasurer may be on the shared laptop in the hall, and a member on their own phone shouldn't have to keep logging in. After that, 401 is fine, and `POST /logout` should end one at once. I haven't thought about fixed versus sliding. Your call.

**Q6.** What should POST /login/request do for an email that is not a member (or a removed member): return the same 200 and send nothing, to avoid revealing membership, or return an error or a 'not a member' email?

**A.** Tell them, with a 404 and a line saying to ask the treasurer, and send no mail. The membership list is pinned to the hall noticeboard, and a silent "check your email" leaves people waiting for a mail that never comes. A removed member can't log in either.

**Q7.** When a member is deleted via DELETE /members/{id} (including a treasurer), should their sessions and unused login links stop working immediately?

**A.** Yes. A removed member can't log in any more.

**Q8.** When a member is deleted, what happens to their claims: are submitted or approved-but-unpaid claims kept for the treasurer to process (can an approved claim still be marked paid and the member still emailed), automatically rejected or removed? Do paid and rejected claims stay in the history with the member's name or email kept for the group's records?

**A.** Their claims stay. Waiting claims can still be approved and paid, and the mails still go to their old address. They left the group, but the group still owes them the money. Their name still shows in the records.

**Q9.** Can there be more than one treasurer, and can a treasurer promote or demote another member after creation (beyond the 'treasurer' flag in POST /members)? When the role passes to someone new, does the previous treasurer keep it or lose it automatically?

**A.** Yes, there are usually two or three of us. I haven't thought about promoting or demoting afterwards. Your call.

**Q10.** Must the system always keep at least one treasurer, i.e. refuse to delete or demote the last one, or to let a treasurer delete themselves? If so, what status should be returned?

**A.** The last treasurer can't be removed, whether by themselves or by anyone else. With no treasurer nobody could approve anything or add one, and it would need you. I haven't thought about which status code, or about demotion. Your call.

**Q11.** What are the valid amount rules: strictly positive, minimum, maximum per claim, and how many decimals? Which inputs should be rejected or normalised to two decimals (e.g. '12.5', '12', '12.505', '0', '-3', '1e2', ' 12.50 ', '£12.50')? What 4xx status applies?

**A.** Take amounts the way people write them, and show them back with two decimals. So '12.5' is 12.50, '12' is 12.00, and ' 12.50 ' and '£12.50' are fine. '12.505', a comma and words are refused, never rounded, and so are 0 and -3. Nothing over £500.00, the `largest_claim` setting, because bigger goes to the committee. I haven't thought about '1e2' or the status code. Your call.

**Q12.** Should spent_on be rejected if it is in the future relative to the clock, or older than some limit (e.g. 90 days)? What limits do you want?

**A.** A spend date in the future is refused, and a claim must come in within 60 days of the spend, counted in UK dates, with day 60 still in time. Claims from last summer turn up after the accounts are closed. Make it the setting `claim_window_days`.

**Q13.** How should email addresses be compared (case-insensitively, ignoring surrounding spaces)? What should happen when adding a member whose email already exists (409?), including the email of a previously deleted member?

**A.** I haven't thought about that. Your call.

**Q14.** If a deleted member's email is added again, should they be a new member (new id, no access to old claims) or the same member restored? Should a deleted member be told by email?

**A.** I haven't thought about that. Your call.

**Q15.** Are description and reject reason required to be non-empty, and what is the maximum length of each? Should a reject without a reason be refused?

**A.** A description is required, and it's at most 140 characters, which is the width of the column in the spreadsheet. A reject with no reason, or a blank one, is refused. I haven't thought about a maximum length for the reason. Your call.

**Q16.** Should the reject reason be shown to the member who made the claim (in the email and on the claim record), and may other members see it?

**A.** Yes, the `rejected` mail carries the reason word for word, because the reason is what lets them fix it. Other members never see someone else's claims at all.

**Q17.** Should login requests be rate-limited per email (e.g. 5 per hour), and what status is returned when the limit is exceeded (429)?

**A.** I haven't thought about that. Your call.

**Q18.** Should the claim record include extra fields for the screens, such as reject reason and submitted/decided/paid timestamps? Which ones?

**A.** Anything of £10.00 or more should show where its receipt is, as a short text called `receipt`. Ask me about specifics.

**Q19.** Should an audit record be kept of which treasurer approved, rejected or paid each claim and when (e.g. approved_by, paid_by), and shown on the claim?

**A.** Yes. The claim carries its `history`, a list of steps, each with `at`, `by` and `what`. The examiner asks every year who approved what and when.

**Q20.** Can a member withdraw or edit a claim while it is still submitted, or is that out of scope?

**A.** A member can withdraw their own claim while it's still submitted, with `POST /claims/{id}/withdraw`. It then shows as `withdrawn` and nothing more can happen to it. It saves the treasurer a rejection. I haven't thought about editing a submitted claim. Your call.

**Q21.** Can a treasurer change their mind before payment (e.g. reject an approved claim or reopen a rejected one)?

**A.** An approved claim can still be rejected, with a reason, until it's paid, because approvals by mistake happen. Once it's paid it's final. I haven't thought about a treasurer reopening a rejected one. Your call.

**Q22.** Should GET /claims support filtering (by status or member), and what order should the list be in? Should it be paginated or capped, and with what default page size?

**A.** Yes, filter by status, as in `GET /claims?status=approved`. Every list is oldest first, by when the claim was sent in, because claims are paid in the order they came. I haven't thought about filtering by member or paging. Your call.

**Q23.** Should the treasurer(s) be emailed when a new claim is submitted (all of them if there are several), and should the member get a confirmation email?

**A.** No mail to treasurers when a claim comes in. Each treasurer gets one mail a day at 18:00 UK time, kind `digest`, listing what's waiting, and nothing on a day with nothing waiting. After the plant sale twenty claims come in an hour. I haven't thought about a confirmation to the member. Your call.

**Q24.** What should happen to a submitted claim nobody decides on for a long time: reminders to treasurers or automatic closing after N days, and how often?

**A.** It stays on the daily `digest` at 18:00 for as long as it's waiting. That's the reminder. I haven't thought about closing claims automatically. Your call.

**Q25.** Should an approved but unpaid claim have any reminder (to the member or treasurer) or expiry, or can it stay approved indefinitely?

**A.** When a claim has been approved for 10 days and still isn't paid, each treasurer gets one mail, kind `overdue`, naming the claim, once per claim and not to the member. Approving feels like finishing, so the transfer gets forgotten, and the member is too polite to ask.

**Q26.** What content should the notification emails have? Should approved, rejected and paid emails include amount, description, date spent, claim id, the reject reason verbatim, payment date or method, or only a minimal notice, given that mail may be seen by others?

**A.** The `rejected` mail must carry the reason word for word. Ask me about specifics.

**Q27.** What tone, wording and sign-off should emails use? What is the group's name for subjects, should emails address members by name, should they name the acting treasurer, and should amounts be formatted as '£12.50'?

**A.** I haven't thought about that. Your call.

**Q28.** When a member is added by the treasurer, should they get a welcome email with a login link, or nothing until they request a login?

**A.** I haven't thought about that. Your call.

**Q29.** Should treasurers be emailed when a member is removed or a new treasurer is added, and if a treasurer leaves with approved but unpaid claims, should the remaining treasurers be told?

**A.** I haven't thought about that. Your call.

**Q30.** Should members get a security notice when a login link is requested for their address or used from a new session, or is that unnecessary?

**A.** I haven't thought about that. Your call.

**Q31.** Should there be duplicate-claim detection (same member, amount, description and date submitted twice, e.g. a repeated request), and should duplicates be refused or allowed?

**A.** Refuse it. That means the same member, amount, spend date and description, with descriptions compared ignoring capitals and spaces at the ends, while the first claim isn't rejected or withdrawn. Give a 409 with `duplicate_of` holding the first claim's id. Paying twice is the mistake that's hard to undo.

**Q32.** Are there spending caps: a total per member per month or year, a limit on open (submitted but unpaid) claims per member, or a group budget that approved claims count against? What happens when they are reached?

**A.** The only cap I have is £500.00 for a single claim, the setting `largest_claim`. Anything bigger goes to a committee vote and is paid by invoice. I haven't thought about totals or budgets. Your call.

**Q33.** Should claims above some amount need extra handling, such as a second approval or a receipt reference, and what is that amount?

**A.** Over £100.00 needs two different treasurers, the same as the bank mandate, with £100.00 exactly needing one; make it the setting `second_approval_over`. And £10.00 or more must say where its receipt is, setting `receipt_from`, because nobody keeps the receipt for a ball of twine.

**Q34.** Which status codes should be used for a nonexistent or malformed ID in the path (404 for both?) and for invalid JSON, a missing field or a wrong type (400 or 422)?

**A.** That's up to you.

**Q35.** If the clock in now.txt moves backwards, or the file is missing or has invalid content, what should happen (fall back to system time, keep the last good value)?

**A.** I haven't thought about that. Your call.

**Q36.** After a server restart, should all members, claims, sessions, login tokens and outbox mail persist exactly as they were, including if the clock jumped while it was off?

**A.** Yes, it should all be there after a restart, including mail still waiting to go. I haven't thought about the clock jumping. Your call.

**Q37.** Is it acceptable to store member details (including emails) as plain JSON files under DATA_DIR with no encryption at rest?

**A.** I haven't thought about encryption. Your call.

**Q38.** Should the treasurer who created each member be recorded, or is it enough that members just exist?

**A.** I haven't thought about that. Your call.

**Q39.** Is there any cap on the number of members or treasurers beyond the roughly 80 expected?

**A.** I haven't thought about that. Your call.

**Q40.** For a claim over £100.00, what status does it show after the first approval (still `submitted`, or `approved`)? Should each approval, including the second approver's name, be recorded as a separate step in `history`? Should the member's `approved` mail go out only after the second approval, with nothing sent after the first? And if the same treasurer tries to approve twice, should the second attempt be refused, and with which 4xx (409 if you have no preference)?

**A.** After the first approval it stays `submitted`, and the member gets nothing until a second, different treasurer approves; then it's `approved` and the mail goes. Both are in `history`, the first as `first approval` and the second as `approved`, each with who and when, because the examiner asks who approved what. The same treasurer approving again changes nothing. The first approval answers 200, but the status code for the repeat is your call.

**Q41.** For a claim over £100.00 made by a treasurer, must both approvals come from other treasurers (the claimant never counts)? If fewer than two other treasurers exist, should the claim simply stay waiting until another treasurer is added, or should it be allowed some other way, such as the claimant counting as one of the two?

**A.** Yes, both approvals must come from other treasurers. The claimant never counts, or it looks as if they pay themselves. I haven't thought about what happens when there aren't two others. Your call.

**Q42.** If an over-£100.00 claim has one approval and then it is rejected, or withdrawn, or the approving treasurer is removed or demoted before the second approval, should that earlier approval still count?

**A.** If it's rejected and the member sends it again, earlier approvals don't carry over and it starts afresh. A withdrawn claim is finished anyway. I haven't thought about the approver being removed or demoted. Your call.

**Q43.** How are the settings (`largest_claim`, `claim_window_days`, `second_approval_over`, `receipt_from`) supplied: environment variables, a settings file under DATA_DIR, or fixed constants with the stated defaults? What are the exact names and formats?

**A.** They're settings a treasurer changes without a developer, through `GET /settings` and `PUT /settings`: `receipt_from`, `second_approval_over`, `claim_window_days`, `largest_claim` and `mileage_rate`. Money values are strings like "10.00", and `claim_window_days` is a whole number. A change applies at once and survives a restart, and a value that makes no sense is refused with nothing changed. The committee votes on these at the annual meeting.

**Q44.** What are the rules for `receipt`? Is it required, and must it be non-blank, for claims of £10.00 or more (including exactly £10.00), and refused with a 4xx if missing or blank? Is there a maximum length? Is it allowed or ignored on claims under £10.00?

**A.** A claim of £10.00 or more, exactly £10.00 included, must say where its receipt is, in the field `receipt`, and is refused without one. Under £10.00 nobody is asked for one. It's just words, like "paper, in the green tin", not a picture. I haven't thought about a maximum length. Your call.

**Q45.** The `overdue` mail goes out 10 days after approval. For an over-£100.00 claim, are the 10 days counted from the final approval (the one that made it `approved`) rather than the first? If a claim is rejected after approval and later approved again, does the clock restart and can the mail fire again? Should it go to whoever is a treasurer at the time it fires?

**A.** The ten days run from the approval that made it `approved`, so the second one. If it's rejected or paid before the ten days are up, no mail goes. I haven't thought about it being approved again later. Your call.

**Q46.** May the treasurer who approved a claim also mark it paid, or must a different treasurer do so? May a treasurer mark their own claim as paid (only approval is barred)?

**A.** I haven't thought about that. Your call.

**Q47.** Which claims should the 18:00 `digest` list: only claims waiting for approval (`submitted`, including those with one of two approvals), or also approved claims waiting to be paid (in a separate section)? Should a treasurer's own waiting claim appear in their own digest (marked as 'your claim') even though they cannot approve it? Should the digest go only to current treasurers?

**A.** It lists the claims waiting for approval, and that includes a claim over £100.00 that has only one approval. Each treasurer gets one. I haven't thought about approved claims waiting to be paid or a treasurer's own claim. Your call.

**Q48.** When is the digest sent and what happens on missed runs? Is 18:00 UK local time with daylight saving (GMT/BST)? If the server was off or the clock jumps over several 18:00 times, should each treasurer get one `digest` per missed day, or only one for the latest?

**A.** 18:00 UK clock time, summer and winter alike. I haven't thought about missed days. Your call.

**Q49.** Should the `approved`, `rejected` and `paid` mails include the claim number, amount (as £12.50), description, spend date and the member's name in the greeting? Should a member get a confirmation mail when they withdraw their own claim, or nothing?

**A.** The subject of the `approved`, `rejected` and `paid` mails should have the claim's number and the amount written like £37.25. "Your claim was approved" three times over tells nobody anything. I haven't thought about the rest of the content or a mail on withdrawal. Your call.

**Q50.** What are the exact limits? Is £500.00 exactly allowed for `largest_claim` (only above £500.00 refused)? For the 60-day window, is it counted from `spent_on` to the UK date of the clock at submission, with day 60 allowed and day 61 refused?

**A.** £500.00 exactly is taken, and £500.01 is refused. The window is counted in UK dates from the spend date to the day it's sent in. Day 60 is still in time and day 61 is refused.

**Q51.** When may a member withdraw a claim? Is `withdraw` allowed on a claim with one of two approvals, and is it refused once the claim is fully approved?

**A.** While it's still `submitted`, and a claim with one of its two approvals is still `submitted`, so yes. Once it's `approved` it can't be withdrawn.

**Q52.** When a treasurer is demoted, should their current session lose treasurer rights immediately, as with removal?

**A.** I haven't thought about that. Your call.

**Q53.** Which amount formats should be accepted? For example, should '£ 12.50' (space after the pound sign), multiple £ signs, or a leading '+' be accepted or refused?

**A.** I haven't thought about that. Your call.

**Q54.** Should GET /claims for a treasurer include claims of removed members, and should the member id/name be shown on each claim?

**A.** Yes, a removed member's claims stay and the treasurer still sees them. They left the group, but the group still owes them the money. Each claim shows whose it is.
