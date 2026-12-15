# Questions put to the client, and the client's answers

**Q1.** Should a regular member see only their own claims in GET /claims and GET /claims/{id} (with the treasurer seeing all), or can every member see everyone's claims (names, amounts, descriptions)? Could that change later?

**A.** A member sees only their own claims, and treasurers see all of them. What people spend, and what they get turned down for, is their own business. As for changing it later, I haven't thought about that. Your call.

**Q2.** What are the allowed claim state changes? Is approve/reject only allowed from 'submitted', and must a claim be approved before it can be marked paid (no paying a submitted claim directly)? What status code should a wrong-state action return?

**A.** Reject isn't only from submitted. An approved claim can still be rejected, with a reason, until it's paid, because approvals by mistake happen. Whether a submitted claim can be paid directly, and which status code a wrong-state action gets, I haven't thought about. Your call.

**Q3.** Once a claim is approved, rejected or paid, can the decision be changed later (reconsider a rejection, un-approve, reject after approve, undo paid), or is each decision final?

**A.** An approved claim can still be rejected, with a reason, until it's paid. A paid claim is final: once the money has left, the service can't get it back, so it shouldn't pretend to. A rejected claim isn't reconsidered by us. The member corrects it and sends it again with `POST /claims/{id}/resubmit`, and it keeps its number.

**Q4.** Can a treasurer approve, reject or pay their own claim, or must another treasurer handle it (and what happens if there is only one treasurer)?

**A.** A treasurer can't approve their own claim. Another treasurer has to, because the treasurer buys more than anyone and it mustn't look as if they pay themselves. On rejecting or paying their own, and on what happens with only one treasurer, I haven't thought about that. Your call.

**Q5.** Is there a maximum claim amount (or an amount above which extra care such as a second approver is needed)? Should zero, negative, malformed (e.g. '1e3', '12.5') or more-than-two-decimal amounts be refused?

**A.** The largest single claim is £500.00, and anything bigger is refused. That's the setting `largest_claim`, because bigger sums go to a committee vote and are paid by invoice. Over £100.00 needs two different treasurers to approve, the same as our bank mandate. That's the setting `second_approval_over`. Zero and negative are refused. '12.5' is fine and kept as 12.50, a leading £ and spaces are fine, but a third decimal, a comma or anything like '1e3' is refused, never rounded.

**Q6.** How long should a login link stay valid, and should it be single-use?

**A.** Thirty minutes, and once only. This is about money, and half an hour is enough to find the email.

**Q7.** How long should a session last before the member has to request a new link, and should logging in again invalidate older sessions?

**A.** A treasurer's session lasts 8 hours, since they may be on the shared laptop in the hall. A member's lasts 30 days, so they aren't logging in again on their own phone every time. `POST /logout` ends one at once. Whether logging in again ends older sessions, I haven't thought about that. Your call.

**Q8.** When a member is deleted, what happens to their existing claims (especially approved-but-unpaid ones)? Are they kept, still payable and visible in history and reports, cancelled, or must deletion be refused?

**A.** Their claims stay. They can still be approved and paid, and the mails still go to that person's address. They left the group, but the group still owes them the money. Their name still shows in the export.

**Q9.** When a member is deleted, should their sessions and unused login links be revoked immediately so they cannot log in again?

**A.** Yes. A removed member can't log in or send new claims.

**Q10.** Can a deleted member's email be re-added as a member later?

**A.** I haven't thought about that. Your call.

**Q11.** Can the treasurer make other members treasurers or remove treasurer status (the contract only shows creating a member with the treasurer flag)? Must there always be at least one treasurer, so the last one cannot be deleted or demoted?

**A.** On making someone a treasurer or taking the status away, I haven't thought about that. Your call. But the last treasurer can't be removed. With no treasurer nobody can approve or add one, and it would need you.

**Q12.** If someone requests a login link for an email that is not a member (or was deleted), should the response be the same 200 with no email sent, so membership cannot be probed?

**A.** No. Tell them the address isn't on the list, with a 404 and a line saying to ask the treasurer, and send no mail. The membership list is pinned on the hall noticeboard anyway, and a silent 'check your email' leaves people waiting for a mail that never comes.

**Q13.** Should the treasurer be emailed when a new claim is submitted? If so, to which address(es)?

**A.** No mail when a claim comes in. Each treasurer gets one mail a day at 18:00 UK time, kind `digest`, listing the claims waiting, and nothing on a day with nothing waiting. After the plant sale twenty claims come in an hour, and the evening is when the treasurer sits down to it anyway.

**Q14.** Should the rejection reason be mandatory, included in the rejection email, and shown on the claim record? Can other members see it?

**A.** Yes, a claim can't be rejected without a reason, and the `rejected` mail carries it word for word. A bare 'rejected' just makes the member phone. Other members can't see it, because they only see their own claims. Whether it shows on the claim record itself, I haven't thought about. Your call.

**Q15.** Should a spent_on date in the future be refused, and should there be a time limit on how old it can be (e.g. 90 days or 6 months)?

**A.** A future date is refused. A claim must be sent within 60 days of the day the money was spent, counted in UK dates, and day 60 is still in time. That's the setting `claim_window_days`. Claims from last summer turn up after the year's accounts are closed.

**Q16.** Can a member edit or withdraw a claim after submitting it (while still 'submitted')? If so, until when?

**A.** A member can withdraw their own claim while it's still `submitted`, with `POST /claims/{id}/withdraw`. It then shows as `withdrawn` and nothing more can happen to it, which saves the treasurer a rejection. Editing a submitted claim, I haven't thought about. Your call.

**Q17.** Is the currency always pounds, or might another currency be needed later?

**A.** Pounds and pence. Another currency, I haven't thought about that. Your call.

**Q18.** Do claims need a receipt or attachment (photo or PDF)? If so, roughly how large and how many per claim, or is the description enough for now?

**A.** No attachments. A claim of £10.00 or more must say where its receipt is, as a short text in `receipt`, like 'paper, in the green tin'. Under £10.00 nothing is asked for, because nobody keeps the receipt for a ball of twine. The limit is the setting `receipt_from`.

**Q19.** Should the treasurer be able to record payment details (date, reference, method) when marking a claim paid, and should the paid email include them? Might the way money is paid out change (bank transfer, cash, a payment service)?

**A.** Yes. Marking it paid must give the bank `reference`, and may give `paid_on`, which is today if left out. The claim shows both, and the `paid` mail carries the reference. Without the reference nobody can match a claim to the bank statement. Whether the way we pay out might change, I haven't thought about that. Your call.

**Q20.** Should the approval email tell the member roughly when to expect payment or give payment details such as bank transfer? If so, what wording?

**A.** I haven't thought about that. Your call.

**Q21.** Should the system send reminders for claims left unreviewed or approved-but-unpaid for a long time (or auto-expire them)? If so, to whom and after how long?

**A.** When a claim has been approved for 10 days and still isn't paid, each treasurer gets one mail of kind `overdue` naming the claim, once per claim, and not to the member. Approving feels like finishing, the transfer gets forgotten, and the member is too polite to ask. Claims not yet reviewed are already in the daily digest. Auto-expiring, I haven't thought about. Your call.

**Q22.** Do you want an audit trail or history of who approved, rejected or paid each claim and when, visible to treasurers?

**A.** Yes. The claim carries its `history`, each step with when, who and what. The examiner asks this every year.

**Q23.** Should login requests and login attempts be rate limited (e.g. 5 link requests per email per hour)? What limit?

**A.** I haven't thought about that. Your call.

**Q24.** Should members get a confirmation email that their claim was received?

**A.** I haven't thought about that. Your call.

**Q25.** Should duplicate claims (same member, amount, date and description) be flagged, refused or accepted?

**A.** Refused, while the first isn't rejected or withdrawn. Give a 409 with `duplicate_of` holding the first claim's number, so they can see which one. People press the button twice, and paying twice is the mistake that's hard to undo.

**Q26.** Should there be a limit on how many open claims a member may have at once?

**A.** I haven't thought about that. Your call.

**Q27.** Should GET /claims be filterable by status, member or date range, and should the treasurer see a total of unpaid approved amounts to plan payouts?

**A.** Filter by status, `GET /claims?status=approved`, with every list oldest first by when the claim was sent in, since claims are paid in the order they came in. For the totals, `GET /summary` gives waiting, owed and paid, exact to the penny, for treasurers and the examiner. Filtering by member or date range, I haven't thought about. Your call.

**Q28.** Must all data (members, claims, sessions, unused login tokens, queued emails) survive a server restart? (Plan: store everything under DATA_DIR, written atomically.)

**A.** Yes, everything must survive a restart, including mail still waiting to go. Each claim should also be kept as its own readable file, `DATA_DIR/claims/<number>.json`, updated on every change. That way the examiner or the next treasurer can open one claim without the program.

**Q29.** Is it fine to store only hashed login tokens and sessions on disk, with the data directory readable only by the server user?

**A.** That's up to you.

**Q30.** What name should the treasurer created on first start get (plan: use the email as the name), and what should happen if TREASURER_EMAIL is not set?

**A.** The name, I haven't thought about. Your call. If `TREASURER_EMAIL` isn't set, it shouldn't start. It prints one plain line naming `TREASURER_EMAIL` and stops, because otherwise it starts with nobody able to do anything.

**Q31.** Is there a maximum length for the claim description, and should request body size be capped?

**A.** A description is at most 140 characters, and longer is refused. That's the width of the column in the spreadsheet. Capping the request body is up to you.

**Q32.** Is the approval rule likely to change (e.g. a second approver above a certain amount, or per-member or monthly spending limits)? What is the first rule you expect to add?

**A.** I want a second approver from the start. A claim over £100.00 needs two different treasurers, the same as the bank mandate, and the limit is the setting `second_approval_over`. Ask me about specifics.

**Q33.** Do you expect more roles than member and treasurer later (e.g. auditor, view-only secretary, several treasurers)?

**A.** Yes, a third kind: the independent examiner, who can read every claim and change nothing. Add them with `"examiner": true` on `POST /members`. Today the yearly examination means printing everything.

**Q34.** Besides approved, rejected, paid and new-claim notifications, which other email events do you expect later (e.g. a monthly summary to the treasurer)?

**A.** The one that matters is the treasurer's daily mail at 18:00, kind `digest`, listing the claims waiting, instead of a mail per claim. Ask me about specifics.

**Q35.** Might you want other login methods later (password, SSO)?

**A.** I haven't thought about that. Your call.

**Q36.** Should claims later support categories, budgets or projects (e.g. 'Seeds', 'Tools') for reporting, or is free-text description enough?

**A.** Yes, categories from a list in a plain text file, `categories.txt` beside `server.py`, one per line, that a treasurer can edit. The claim field is `category`, a claim with none is `other`, and one not on the list is refused. The accounts are reported by category, and the committee adds one most years.

**Q37.** Will you want exports or reports later (CSV, yearly totals for accounts), and in which format?

**A.** Yes, a CSV at `GET /export/claims.csv` with exactly the spreadsheet's columns: `number,member,category,spent_on,amount,status,paid_on,reference`. It's for treasurers and the examiner only. The year-end accounts are done in the spreadsheet, and that won't change.

**Q38.** Should email wording be editable by you without a developer (e.g. templates in a file), and might other languages be needed?

**A.** I haven't thought about that. Your call.

**Q39.** Do you expect the member count or claim volume to grow well beyond 80 members, or will this stay small?

**A.** I haven't thought about that. Your call.

**Q40.** Can a treasurer approve, reject or pay their own claim? If there is only one treasurer (or a claim over £100.00 needs two different treasurers and the claimant is one of them), should the claim stay stuck with a clear 'needs a second treasurer' message, or be allowed another way? Must the two approvers always be two different people, so the same treasurer cannot give both approvals? Can a treasurer approve their own claim up to £100.00?

**A.** No, a treasurer can never approve their own claim, at any amount. Another treasurer has to, because it mustn't look as if they pay themselves. Over £100.00 the two approvals must come from two different treasurers, and if a treasurer sent the claim in, both must be other treasurers. The same treasurer approving twice changes nothing. Rejecting or paying their own, and what happens with only one treasurer, I haven't thought about. Your call.

**Q41.** Can a submitted claim be paid directly, or must it be approved first? Does the second approval apply only to claims over £100.00 (exactly £100.00 needing one), and must both approvals be in before paying? After the first of two approvals, should the status stay 'submitted' or show a visible state such as 'awaiting second approval'? Should the 'approved' email be sent only after the final approval?

**A.** Whether a submitted claim can be paid directly, I haven't thought about. Your call. Only claims over £100.00 need a second approval, and £100.00 exactly needs one; that's the setting `second_approval_over`. After the first of two approvals the status stays `submitted`, and the member gets the `approved` mail only after the second approval.

**Q42.** When a rejected claim is resubmitted, which fields can the member change (amount, description, date, category, receipt)? Do the 60-day window, limits and duplicate check apply again from the resubmit date, and does the status go back to 'submitted'? Are earlier approvals cleared, so fresh approvals are needed from scratch? If a claim with one approval is rejected, do those approvals count again after resubmission?

**A.** They may change `amount`, `description`, `spent_on`, `receipt`, `category` or `miles`, and anything not sent stays as it was. It goes back to `submitted` under the same number. Earlier approvals don't carry over, so it needs fresh ones. The 60 days aren't counted again, and a resubmitted claim isn't a duplicate of itself. Whether the other limits are checked again, I haven't thought about. Your call.

**Q43.** Which settings (largest_claim, second_approval_over, claim_window_days, receipt_from, the 18:00 digest time, the 10-day overdue period) should you be able to change without a developer: environment variables, a config file re-read live, or a treasurer-only API call? Should a change apply to claims already submitted or part-approved, or only to new ones? Should edits to categories.txt apply without a restart, and should old claims keep a removed category and still show and export it? Might the approval rule later need more than two approvers, or different limits for different people or categories?

**A.** A treasurer changes them with `PUT /settings`, read with `GET /settings`: `receipt_from`, `second_approval_over`, `claim_window_days`, `largest_claim` and `mileage_rate`. A change applies at once and is kept, because the committee votes on these at the annual meeting. The second-approval limit is tested when an approval is given, against the setting as it is then. `categories.txt` is read when the server starts. The digest time, the overdue period, old claims keeping a removed category, and more approvers or per-person limits, I haven't thought about. Your call.

**Q44.** Is the examiner only ever a read-only account, or can an examiner also be a treasurer or a member who submits claims? Can they see all claims, history, summary and export? Do they log in with the same emailed link, and what session length should they get (30 days like a member, or 8 hours like a treasurer)?

**A.** The examiner is read-only. They can read every claim, `/summary`, `/settings` and the export, and change nothing. They aren't a treasurer. Whether they can also submit claims, how they log in and how long their session lasts, I haven't thought about. Your call.

**Q45.** Should treasurers be able to promote or demote members to treasurer or examiner after creation, with the last treasurer protected from demotion and deletion? May a treasurer remove another treasurer or themselves if one remains? Can a treasurer change a member's email address, and does that need confirmation? What name should the first treasurer get when created from TREASURER_EMAIL? When a member is removed, should treasurers still see their name and email on old claims and in the export? Can the removed email be re-added later as the same member (restoring old claims) or only as a new member? Should a removed member's login-link request get 404 with the 'ask the treasurer' line?

**A.** Promoting or demoting, changing an email, the first treasurer's name, and re-adding a removed address, I haven't thought about. Your call. The last treasurer can't be removed, but with two, one can remove the other. A removed member's claims stay, and their name still shows in the export. A removed member asking for a login link gets the 404 with the 'ask the treasurer' line.

**Q46.** What HTTP status codes and messages do you want for a wrong-state action (e.g. approving a paid claim or paying a rejected one), for a member requesting another member's claim (may I return 404 so claim numbers cannot be probed), and for a validation failure? Should the error body name the field and say plainly what to fix (e.g. 'amount must be at most £500.00') so the screen can show it to a volunteer?

**A.** Yes, return 404 for another member's claim, with exactly the same words as for a claim that doesn't exist, because claim numbers run in order. Every refusal carries `reason`, a plain sentence a member could be shown. When one input is at fault it also carries `field` naming it, so the screen can put the message by the right box. Which status codes to use for wrong-state actions and validation failures, I haven't thought about. Your call.

**Q47.** What exactly should the receipt rule do at £10.00 and on resubmission? What should paid_on be allowed to be (future date, or before spent_on)? May a treasurer mark a claim paid with a blank reference?

**A.** At £10.00 or more the claim must say where its receipt is, in `receipt`. Under £10.00 nothing is asked, and a mileage claim never needs one. How it applies on resubmission, and what dates `paid_on` may take, I haven't thought about. Your call. No, a blank reference isn't allowed, because without it nobody can match the claim to the bank statement.

**Q48.** Should the member see the rejection reason and the history entries (who, when, what, including the rejecting treasurer's name) on their own claim? Should the member's own GET /claims list include withdrawn claims?

**A.** Whether the reason and the history show on the member's own claim, and whether withdrawn claims stay in their list, I haven't thought about. Your call.

**Q49.** Should the 18:00 daily digest list only claims still 'submitted', or also those approved once and awaiting a second approval, or approved and awaiting payment? Should it show member name, amount and description? Should it go to deleted treasurers? If the server was down at 18:00, should it send the missed digest on restart or skip until the next 18:00? If the 10-day overdue point passed while the server was down, should the reminder go out on restart (once per claim) or not at all? Should the overdue timer count from the final approval?

**A.** The digest lists the claims waiting, including a claim over £100.00 that has only one approval, with each claim's number and description. Approved claims waiting for payment, member name and amount, deleted treasurers, and missed digests or reminders after downtime, I haven't thought about. Your call. The overdue ten days run from the approval that made the claim `approved`.

**Q50.** Which member emails do you want? Should a withdrawn claim send any email to the member or treasurers? Should a recorded first approval on a claim needing a second one send an email, so members are not told 'approved' too early? Should there be a 'we received your claim' confirmation (I propose no)? Is the approved-mail wording 'approved; the treasurer will pay it by bank transfer and you'll get another email with the reference' fine?

**A.** The member gets a mail when their claim is approved, rejected with the reason word for word, and paid with the reference. No mail goes after a first approval; the member is told only after the second. A withdrawal mail, a 'received' confirmation and the approved-mail wording, I haven't thought about. Your call.

**Q51.** Is anything outside this service collecting files from DATA_DIR/outbox/ and sending them, and may it delete them once sent, or must they stay as a permanent record? If an email file cannot be written, should the action fail with a 5xx so nothing changes unannounced, or succeed and retry the mail later? Should login and other mails contain only the link and no claim details, and is the link domain https://garden.example fixed or configurable?

**A.** How mail is sent will change. When `MAIL_COMMAND` is set, each mail goes to that command as JSON on standard input and nothing goes to the outbox. Whether anything collects or deletes the outbox files, I haven't thought about. If a mail can't be sent, the action still stands and the mail is tried again at least once a minute until it goes, and it goes once. Mail contents and the link domain, I haven't thought about. Your call.

**Q52.** Should login-link requests be rate limited (I propose 5 per email per hour and 10 failed token attempts per hour per client, returning 429)? Is it acceptable that requesting a new link invalidates the earlier unused one? Should logging in again end a member's older sessions, or leave them valid until they expire or are logged out?

**A.** Rate limiting, I haven't thought about. Your call. Yes, a new link ends that person's older unused links, so only the newest works. People ask three times and then click the oldest mail. Whether logging in again ends older sessions, I haven't thought about. Your call.

**Q53.** Should GET /summary and the CSV export be exact snapshots of the data at that moment, including claims from removed members and withdrawn claims (withdrawn counted in none of waiting, owed or paid)? Should the CSV 'member' column show name or member id, including for deleted members? Should the CSV guard against spreadsheet formula injection (prefixing a quote to values starting with =, +, -, @)? Should only examiners and treasurers see member names and emails, and is a treasurer-only member list endpoint wanted or not?

**A.** Removed members' claims stay and count like any others. The CSV `member` column is the member's name, removed members included. `/summary` gives waiting, owed and paid, so a withdrawn claim isn't in any of them. Formula injection and a member list endpoint, I haven't thought about. Your call.

**Q54.** Technical limits: is it fine to cap request bodies at 64 KB and reason, reference and receipt text at 500 characters? Must claim numbers be simple counting numbers (1, 2, 3) because they appear in the spreadsheet and file names, or may they be non-guessable random ids? If a data file under DATA_DIR is damaged at startup (e.g. a half-written claim file), should the server refuse to start and name the file, or skip it and carry on?

**A.** The body cap is up to you, and the 500-character text limits I haven't thought about. Your call. Claim numbers are the year and a count, like `2027-001`, used as the claim's `id`. The count starts again each calendar year and a number is never used twice, which matches the paper forms in the treasurer's folder. A damaged data file at startup, I haven't thought about. Your call.
