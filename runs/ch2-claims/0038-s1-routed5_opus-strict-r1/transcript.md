# Questions put to the client, and the client's answers

**Q1.** Who can see which claims? Can ordinary members see everyone's claims (amounts, descriptions, status) via GET /claims and GET /claims/{id}, or only their own, with treasurers seeing all? If only their own, should others' claims return 404 or 403? Should claims show other members' names or emails, or only member_id?

**A.** A member sees only their own claims; treasurers see all of them. What people spend, and what they get turned down for, is their own business. Someone else's claim should get exactly the same 404 and the same words as a number that doesn't exist, because the numbers run in order and anything different gives that away. Whether to show names or emails rather than the member id I haven't thought about. Your call.

**Q2.** Can a treasurer approve, reject or mark paid their own claim, or must a different treasurer act on it? If there is only one treasurer, who handles that treasurer's own claims?

**A.** A treasurer can't approve their own claim; another treasurer has to. I buy more for the garden than anyone, and it must not look as if I pay myself. So with only one treasurer, that treasurer's own claims wait until there's a second.

**Q3.** Which status changes are allowed? Can a rejected claim be reopened, or edited and resubmitted (and how many times)? Can an approved claim be un-approved or rejected before payment? Can a claim go straight from submitted to paid? Is paid completely final? Is there a time window for changing a decision?

**A.** A rejected claim can be corrected and sent again by its member, and it keeps its number, with `POST /claims/{id}/resubmit`. An approved claim can still be rejected, with a reason, right up until it's paid, because approvals by mistake happen. Paid is final: once the money has left, the service can't get it back. Whether there's a limit on resubmits, whether submitted can go straight to paid, and any time window I haven't thought about. Your call.

**Q4.** Can a member edit or withdraw their own claim while it is still 'submitted'? Should that be blocked once a treasurer has started looking at it, or after approval?

**A.** A member can withdraw their own claim while it's still `submitted`, with `POST /claims/{id}/withdraw`; it shows as `withdrawn` and nothing more happens to it. Once it's approved it can't be withdrawn. Editing while submitted I haven't thought about. Your call.

**Q5.** Can there be more than one treasurer at the same time? Can a treasurer create a new treasurer directly (POST /members with "treasurer": true), promote an existing member, or demote another treasurer? Can any treasurer do this to any other, and should promotion need confirmation or acceptance by the new treasurer? On a handover, should the outgoing treasurer lose their powers immediately or keep them for an overlap period?

**A.** Yes, there are two or three of us at once. How treasurers get created, promoted or demoted, and handovers, I haven't thought about. Your call.

**Q6.** Must there always be at least one treasurer, so the server refuses to delete or demote the last one? Can a treasurer delete themselves or step down on their own?

**A.** The last treasurer can't be removed. With nobody left, nobody can approve or add a treasurer, and it would need you. Beyond that I haven't thought about stepping down. Your call.

**Q7.** When a member is deleted, what happens to their claims? Should submitted claims stay, be withdrawn, or still be processable? Should approved-but-unpaid claims still be payable? Should past claims stay visible in GET /claims with member_id intact? Should claim emails and scheduled reminders still go to their old address?

**A.** Their claims stay. They can still be approved and paid, and the mails still go to that person's old address. They left the group, but the group still owes them the money.

**Q8.** When a member is deleted, should their existing sessions and unused login links stop working immediately (401)?

**A.** A removed member can't log in or send new claims. Beyond that, your call.

**Q9.** When a treasurer is demoted or deleted, or a member is promoted, should existing sessions gain or lose treasurer powers immediately, or only at next login?

**A.** I haven't thought about that. Your call.

**Q10.** Should the TREASURER_EMAIL person be made a treasurer again on every restart, or only set up on the very first start and then be removable like anyone else? If TREASURER_EMAIL changes between restarts, should the new address be an extra treasurer, replace the old one, or be ignored?

**A.** I haven't thought about that. Your call.

**Q11.** Should each claim record which treasurer approved, rejected and paid it, and when, so this stays clear after that person leaves? Should these times and names appear in the claim returned by the API and be visible to the claiming member? Who can read this audit history?

**A.** Yes. Each claim carries its `history`, a list of steps with when, who and what (`at`, `by`, `what`), because the examiner asks who approved what every year. Who else gets to read it I haven't thought about. Your call.

**Q12.** When a claim is marked paid, should the treasurer supply the date the money actually went out (which may be earlier than the marking) or a payment reference, or is the time it was marked enough? Can the paid date be earlier than the approval?

**A.** The treasurer must give the bank reference, because without it nobody can match the claim to the statement. They may give `paid_on`; without one it's today. Both show on the claim, and the `paid` mail carries the reference. Whether paid can predate approval I haven't thought about.

**Q13.** What amounts are allowed? Should zero or negative amounts be refused, is there a minimum (e.g. £0.01 or £1), and is there a maximum per claim? Should a claim above the maximum be refused outright or accepted but flagged?

**A.** Nothing for zero or less. The largest single claim is £500.00, the setting `largest_claim`; anything bigger is refused outright, because that goes to a committee vote and is paid by invoice. Any other minimum I haven't thought about.

**Q14.** Above some amount, should a claim need approval from two different treasurers before it counts as approved? If so, what amount?

**A.** Yes. Over £100.00 needs two different treasurers, same as the bank mandate; £100.00 exactly needs one. After the first approval it's still `submitted` and the member hears only after the second. Call the setting `second_approval_over`.

**Q15.** How should amount formats be handled? Should values like "12", "12.5", "12.505", "£12.50", "12,50", "1,200.00" or "abc" be refused, or rounded/normalised? Is everything in pounds sterling, or might other currencies ever be used?

**A.** Take them as people write them: a leading £, no decimals or one, spaces around, shown back as `12.50`. So "12" and "12.5" and "£12.50" are fine, but "12.505", "12,50", "1,200.00" and "abc" are refused, never rounded. Rounding someone's money without telling them is how a treasurer loses trust. It's all pounds.

**Q16.** Can a treasurer approve a smaller amount than was claimed (e.g. claimed £50, approve £40)? Can a claim be paid in parts, or always in full in one go?

**A.** I haven't thought about that. Your call.

**Q17.** Which spent_on dates are allowed? Should future dates be refused? Is there a limit on how old the date can be (e.g. within 90 days), or a cut-off such as before the member joined or the start of the financial year?

**A.** A future date is refused, and a claim must be sent within 60 days of spending, day 60 still in time, counted in UK dates. Call the setting `claim_window_days`. Claims from last summer turn up after the accounts are closed. Anything about joining dates I haven't thought about.

**Q18.** Is there an overall garden budget, or a per-member limit (e.g. £X per month or year), that claims count against? What should happen when approving or submitting would go over it: refuse, or allow with a warning? Who sets the figure?

**A.** I haven't thought about that. Your call.

**Q19.** When does your financial year (or budget period) start and end? Does a claim's year depend on spent_on or submission date? Is there a year-end cut-off after which old-year claims can no longer be submitted, approved or paid?

**A.** Our year runs 1 April to 31 March; that's in the constitution. Which date decides a claim's year, and any year-end cut-off, I haven't thought about. Your call.

**Q20.** Is a rejection reason required, and what should happen if it is missing or empty? Should the reason be visible to the claiming member, and to anyone else?

**A.** A reason is required; none or a blank one is refused. The `rejected` mail carries it word for word to the member, because the reason is what lets them fix it. Who else sees it I haven't thought about.

**Q21.** Should treasurers get an email when a new claim is submitted? Should it go to all treasurers or just one, and immediately or as a daily or weekly digest/summary of totals waiting? If scheduled, at what time and how often?

**A.** No mail when a claim comes in. Each treasurer gets one mail a day at 18:00 UK time, kind `digest`, listing the claims waiting with number and description, and nothing on a day with nothing waiting. After the plant sale twenty claims come in an hour.

**Q22.** Should members be emailed when they are added, removed, made treasurer or stop being treasurer? Should the other treasurers be emailed when a treasurer is added, removed or steps down?

**A.** I haven't thought about that. Your call.

**Q23.** Should claims left 'submitted' trigger a reminder to treasurers, or approved-but-unpaid claims trigger a payment reminder? After how many days? Should reminders repeat until acted on or be sent once? Should the member also be told if their claim is still waiting?

**A.** When a claim's been approved 10 days and still isn't paid, each treasurer gets one mail of kind `overdue` naming it, once per claim, and not the member. Approving feels like finishing and the transfer gets forgotten. A reminder for submitted claims I haven't thought about.

**Q24.** Should an unanswered claim ever expire or be automatically rejected after a time limit? If so, how long?

**A.** I haven't thought about that. Your call.

**Q25.** Should scheduled times follow UK local time including summer time, or be fixed in UTC?

**A.** UK clock time, summer and winter.

**Q26.** If the clock jumps forward past several reminder times (e.g. the server was down), should every missed reminder be sent or only one catch-up? Should a reminder be skipped if the claim was acted on in the gap? If the clock in now.txt moves backwards, should expired links and sessions stay expired?

**A.** The overdue mail goes once per claim, and not at all if the claim was rejected or paid first. The rest I haven't thought about. Your call.

**Q27.** Should emails about a claim include the amount and description, or keep details out and just say 'log in to see'?

**A.** Mails should say which claim they're about. Put the claim's number and the amount, written like `£37.25`, in the subject of the `approved`, `rejected` and `paid` mails.

**Q28.** How long should a login link stay valid (e.g. 15 minutes, 1 hour, 24 hours)? Should it work only once?

**A.** Thirty minutes, and once only. This is about money, and half an hour is enough to find the email.

**Q29.** If someone requests several login links in a row, should older unused links stop working, so only the newest works?

**A.** Yes, only the newest works. People ask three times and then click the oldest mail.

**Q30.** How long should a session last? Is it a fixed lifetime from login, or extended by activity / expired after inactivity?

**A.** A treasurer's lasts 8 hours from login, a member's 30 days. A treasurer may be on the shared laptop in the hall; a member on their own phone shouldn't keep logging in.

**Q31.** Can a member have several active sessions at once (e.g. phone and laptop)? Is there a limit, and what happens to the oldest when it is exceeded? Should members be able to log out, ending their session on the server?

**A.** Yes, they can log out, `POST /logout`, and it ends at once. Several sessions at once I haven't thought about. Your call.

**Q32.** When a login link is requested for an email that isn't a member, or belongs to a deleted member, should the reply look identical to a real member's (200, no email sent) so outsiders can't discover who is or was a member, or should it be refused?

**A.** Tell them, with 404 and a line saying to ask the treasurer, and send no mail. The membership list is on the hall noticeboard, and a silent "check your email" leaves people waiting for nothing.

**Q33.** Should login link requests be rate-limited per address or overall (e.g. 5 per hour), and what should happen when the limit is hit: an error, or 200 with nothing sent? Should failed logins with bad tokens be limited or slowed to stop guessing?

**A.** I haven't thought about that. Your call.

**Q34.** Can two members have the same email? Should emails be matched case-insensitively with spaces trimmed? When adding a member whose email already exists, should the server refuse or return the existing member?

**A.** I haven't thought about that. Your call.

**Q35.** Can a deleted member be added back later with the same email? If so, do they get their old member_id and claims back, or start fresh with a new id?

**A.** I haven't thought about that. Your call.

**Q36.** If two treasurers act on the same claim at nearly the same moment (e.g. one approves, one rejects), should the first win and the second be refused? What should repeating an action do (e.g. approving an already-approved claim or marking paid twice): succeed quietly with no second email, or return an error?

**A.** Marking paid at the same moment pays it once: one change, one mail. And the same treasurer approving again changes nothing. Approve against reject at the same moment I haven't thought about. Your call.

**Q37.** What length limits apply to the claim description and rejection reason? Is an empty description allowed? Should longer text be refused or cut short? Are there other input size limits?

**A.** A description is at most 140 characters, longer refused, not cut; that's the column width in the spreadsheet. An empty one is refused. Other limits I haven't thought about.

**Q38.** Should there be limits on claims (e.g. claims per member per day, or claims waiting at once) or on group size (about 80 members)? Should the server spot likely duplicate claims (same member, amount and date) and refuse or flag them?

**A.** The same claim twice is refused: same member, amount, spend date and description, while the first isn't rejected or withdrawn. Give 409 with `duplicate_of` holding the first claim's id. People press the button twice. Rate limits I haven't thought about.

**Q39.** How should GET /claims be ordered (submission time, spent_on; newest or oldest first)? Should it be paged, and with what page size? Should it return totals (submitted, approved, paid), per member or for the whole group?

**A.** Oldest first, by when the claim was sent in, because claims are paid in the order they came. Paging I haven't thought about. Totals go in `GET /summary`, not the list.

**Q40.** Other scope questions: Is there any role besides treasurer (e.g. a chair or auditor who can see all claims but not approve)? Do members need to attach receipts, and who may view them? How long should claims, emails and personal data be kept, and should members be able to see or export their data (e.g. GDPR)? Will the service be reachable from the public internet, or only behind screens on the same machine?

**A.** Yes, the independent examiner, added with `"examiner": true`. They read every claim and change nothing. Receipts aren't files, just a short text `receipt` saying where it is, needed from £10.00. Retention and public access I haven't thought about.

**Q41.** When a treasurer sends in a claim over £100.00, must both approvals come from two other treasurers, so that with only two treasurers the claim waits until a third exists, or is one other treasurer's approval enough?

**A.** Both approvals must come from other treasurers. So with only two of us, a claim over £100.00 from one of us waits until there's a third.

**Q42.** May a treasurer reject, resubmit or mark paid their own claim, or must a different treasurer do every treasurer step on it? And must the treasurer who marks any claim paid be different from the treasurer(s) who approved it?

**A.** Resubmitting their own rejected claim is the member's step, so a treasurer does that like anyone else. Rejecting or marking paid their own claim, and whether the payer must differ from the approver, I haven't thought about. Your call.

**Q43.** If a treasurer gives the first of two approvals and is then removed or stops being treasurer before the second, does that first approval still count, or must two current treasurers approve?

**A.** I haven't thought about that. Your call.

**Q44.** When a claim is rejected (whether it had one of two approvals or was fully approved) and is then resubmitted, do earlier approvals still count, or does it need fresh approval(s) from scratch?

**A.** It needs fresh approvals from scratch. Earlier approvals don't carry over.

**Q45.** When a rejected claim is resubmitted, may the member change the amount, spend date, description and receipt? Are the £500.00 limit, receipt rule and duplicate check applied again? Is the 60-day window checked against the original submission or the resubmission date? Does the claim keep its place in the oldest-first order or move to the back? Is there a limit on how many times, or how long after rejection, it can be resubmitted?

**A.** They may change `amount`, `description`, `spent_on`, `receipt`, `category` or `miles`, and whatever they don't send stays as it was. The 60 days aren't counted again, and a resubmitted claim is never a duplicate of itself. Whether the £500.00 and receipt rules are checked again, where it sits in the order, and any limit on how often or how late I haven't thought about. Your call.

**Q46.** Should the settings (largest_claim, second_approval_over, claim_window_days) be changeable through the service at all, and if so by one treasurer alone or two? If they change, do claims already sent in follow the old or the new figures?

**A.** Yes, a treasurer can change them without you, through `PUT /settings`, and it applies at once and is kept, because the committee votes on them at the annual meeting. For the second-approval limit, it's tested when the approval is given, against the setting as it is then. Whether it takes two treasurers, and the other limits for claims already in, I haven't thought about. Your call.

**Q47.** Can the examiner also be a treasurer, or a member who sends in claims, or should the server refuse to combine those roles to keep the examiner independent?

**A.** An examiner is not a treasurer. Whether they can also send in claims I haven't thought about. Your call.

**Q48.** Who may add or remove the examiner (any single treasurer, or something more), can there be more than one examiner at a time, should the examiner get any mails (digest, overdue reminders), and should their session last 8 hours like a treasurer or 30 days like a member?

**A.** A treasurer adds them like any member, with `"examiner": true` on `POST /members`. More than one at once, their mails and their session length I haven't thought about. Your call.

**Q49.** Can one treasurer make another person treasurer alone, or must a second treasurer agree, like the bank mandate? Can a treasurer step down or remove themselves while another remains, and should that end their powers immediately in any open session? If TREASURER_EMAIL names someone later removed, should a restart bring them back?

**A.** The last treasurer can't be removed; with two, one can remove the other. How treasurers are made, stepping down, open sessions and `TREASURER_EMAIL` on restart I haven't thought about. Your call.

**Q50.** Who may call GET /summary and what should it show: totals and counts by status, for the whole group, per member, per financial year? Should a member see only their own totals? Which date places a claim in a financial year: spent_on, submission, approval or paid date? And should a member see by name which treasurer approved or rejected their claim, or only that it happened and when?

**A.** Treasurers and the examiner can call `GET /summary`; a member is refused. It shows three whole-group sums, `waiting`, `owed` and `paid`, with `paid` counting claims paid in the current 1 April to 31 March year. Whether a member sees which treasurer approved or rejected their claim I haven't thought about. Your call.

**Q51.** What are the exact amount rules: is £500.00 exactly allowed, does a receipt become required at exactly £10.00, is £0.01 acceptable, and which formats are accepted ("12.500", ".50", "012.50", "+12.50", "£12.50", JSON number 12.5)? Should the duplicate check ignore case and spacing in descriptions and differences in how the amount was written? Should there be any cap on claims waiting per member or total claimed per member per year?

**A.** £500.00 exactly is allowed, and a receipt is needed from exactly £10.00. Anything above nothing is taken, so £0.01 is fine; a third decimal like "12.500" is refused, and "£12.50" is fine. The duplicate check ignores capitals and spaces at the ends of descriptions, and compares the amount as money, not as typed. ".50", "012.50", "+12.50", JSON numbers and any per-member caps I haven't thought about. Your call.

**Q52.** May paid_on be in the future, before the claim was approved, or before spent_on, and which should be refused? Is there a length or format limit on the bank reference and receipt text, and may two claims share one bank reference?

**A.** I haven't thought about that. Your call.

**Q53.** Is the 10-day overdue period counted from the final (second) approval, and measured as exactly 240 hours or by UK calendar dates? If an approved claim is rejected, resubmitted and approved again, does the clock restart, and can a second overdue mail go out?

**A.** It runs from the approval that made the claim `approved`, so the second one, and it's ten full days: nothing at 9 days 23 hours. It's once per claim, so no second `overdue` mail. Whether the clock restarts after a re-approval I haven't thought about. Your call.

**Q54.** Should the 18:00 digest list only claims awaiting a decision (including ones with one of two approvals), or also approved-but-unpaid ones? Should a treasurer's digest leave out their own claims and ones they already gave the first approval to? Should it and the approved/paid mails show amounts and a total? If the server was down or the clock jumps past several 18:00s, send one catch-up digest or one per missed day?

**A.** The digest lists claims waiting for a decision, including ones over £100.00 with only one approval, each with its number and description, not approved-but-unpaid ones. Leaving out a treasurer's own claims, amounts or totals in it, and catch-up after missed days I haven't thought about. Your call.

**Q55.** Edge cases: for the 60-day window is the spend day day 0 or day 1 (spent 1 January: is the last day 1 or 2 March)? Are login links and sessions still valid at exactly 30 minutes / 8 hours / 30 days? Can a member withdraw a claim that has one of two approvals? If an approval and a rejection arrive at the same moment, should the first win and the other get a 409?

**A.** The spend day is day 0 and day 60 is still in time, so spent 1 January, 2 March is the last day. A claim with one of two approvals is still `submitted`, so the member can withdraw it. The exact boundaries for links and sessions, and approve against reject at the same moment, I haven't thought about. Your call.
