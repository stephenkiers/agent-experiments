# Questions put to the client, and the client's answers

**Q1.** If a treasurer tries to approve, reject or mark paid a claim that is in the wrong state (e.g. approve a rejected claim, pay a claim that is only submitted, or change a rejected claim), should we refuse with a 4xx? Should an exact repeat of the same action be refused or treated as a harmless success?

**A.** I haven't thought about that. Your call.

**Q2.** Can a treasurer approve, reject or mark paid their own claim, or must a different treasurer do it (which is impossible if there is only one treasurer)? If it is allowed, should they still get the email?

**A.** A treasurer cannot approve their own claim; another treasurer has to. The treasurer buys more than anyone, and it must not look as if they pay themselves. I haven't thought about rejecting or marking paid their own.

**Q3.** When a member is deleted, what happens to their open claims (submitted, or approved but unpaid)? Should they stay on record, be auto-rejected, or be left for the treasurer, and may they still be approved and paid out?

**A.** Their claims stay. They can still be approved and paid, and the mails still go to that person's old address. They left the group, but the group still owes them the money.

**Q4.** When a member is deleted, should their active sessions and unused login links stop working immediately (401)?

**A.** Yes. A removed member cannot log in or send new claims.

**Q5.** Who can see which claims: does GET /claims and GET /claims/{id} show a regular member only their own claims, or everyone's (treasurers see all)? What should a member get when asking for someone else's claim (403 or 404)?

**A.** A member sees only their own claims, and treasurers see all of them. What people spend, and what they get turned down for, is their own business. Asking for someone else's claim gives exactly the same 404 and the same words as a claim that doesn't exist, because the numbers run in order and a different answer would give things away.

**Q6.** How long is a login link valid, can it be used only once, and if a member requests several links do the earlier ones stop working?

**A.** Thirty minutes, and once only. This is about money, and half an hour is enough to find the email. If someone asks again, only the newest link works and the older unused ones stop, because people ask three times and then click the oldest mail.

**Q7.** How long does a session last before it becomes invalid (401)?

**A.** A treasurer's session lasts 8 hours and a member's lasts 30 days. A treasurer may be on the shared laptop in the hall, while a member on their own phone shouldn't have to keep logging in. `POST /logout` ends one at once.

**Q8.** If someone requests a login link for an email that is not a member (or belongs to a deleted member), should we reply exactly as for a member (200) and send no email, to avoid revealing membership, or refuse with a 4xx?

**A.** Tell them so. Give a 404 with a line telling them to ask the treasurer, and send no mail. The membership list is pinned to the hall noticeboard, so it's no secret, and a silent "check your email" leaves people waiting for a mail that never comes.

**Q9.** What is the maximum amount allowed on a single claim, and should anything above it be refused with a 4xx?

**A.** Five hundred pounds. £500.00 is taken and anything above it is refused. Anything bigger goes to a committee vote and is paid by invoice. It's the setting `largest_claim`.

**Q10.** Should zero, negative, non-numeric, or more than two decimal amounts (e.g. "12.505") be refused or rounded, and are formats like a comma or a currency sign ("£12.50") acceptable?

**A.** Zero and negative are refused. Take amounts the way people write them: a leading £, no decimals or one decimal, and spaces around are fine. "£12.5" is kept as 12.50. A third decimal, a comma or words are refused and never rounded, because rounding someone's money without telling them is how a treasurer loses trust.

**Q11.** Should the last remaining treasurer be protected from being deleted or demoted, so the group is never left with nobody in charge?

**A.** Yes, the last treasurer cannot be removed. With no treasurer nobody can approve anything or add one, and it would need the developer.

**Q12.** Can a treasurer delete or demote themselves?

**A.** If they're the only treasurer, no, they can't remove themselves. Beyond that I haven't thought about it. Your call.

**Q13.** Can a treasurer create another treasurer via POST /members with treasurer true, and are there limits? Can there be more than one treasurer at once, or exactly one?

**A.** There can be more than one. We have two or three treasurers. I haven't thought about limits. Your call.

**Q14.** Can a member be promoted to treasurer or demoted after creation, and if so by whom and through which call (the contract only sets treasurer at creation)? Should a demoted treasurer's existing sessions lose powers immediately?

**A.** I haven't thought about that. Your call.

**Q15.** When the treasurer hands over to a successor, should the outgoing treasurer lose rights immediately or only once the successor first logs in? Do claims the outgoing treasurer approved but did not pay stay valid and payable by the new treasurer?

**A.** I haven't thought about that. Your call.

**Q16.** If TREASURER_EMAIL is changed on a later start, should the new address also become a treasurer, replace the old one, or be ignored because a treasurer already exists?

**A.** I haven't thought about that. Your call.

**Q17.** Should POST /members refuse an email that already belongs to a member (case-insensitively)? May a deleted member's email be re-added, and if so as a new person with a new id or with their old claims restored?

**A.** I haven't thought about that. Your call.

**Q18.** Should a non-treasurer calling a treasurer-only endpoint get 403, and a claim id that does not exist get 404?

**A.** Only treasurers approve, reject and mark paid, so a member is refused and nothing changes. A claim that doesn't exist is a 404. The exact codes otherwise are your call.

**Q19.** Should the treasurer(s) be emailed when a new claim is submitted, and should the member get a confirmation email?

**A.** Treasurers get no mail when a claim comes in. Each treasurer gets one mail a day at 18:00 UK time, kind `digest`, listing the claims waiting, and none on a day with nothing waiting. After the plant sale twenty claims come in an hour. I haven't thought about a confirmation to the member.

**Q20.** Should the approved, rejected and paid emails go to the claim's member only? If the member was deleted before the event, should the email still be sent, and should a removed member be told they were removed?

**A.** Yes, they go to the claim's member. If the member has been removed, the mails still go to their old address, because we still owe them the money. I haven't thought about telling someone they were removed.

**Q21.** Should the reject email include the treasurer's reason verbatim, and is a reason required (reject refused with 4xx if missing or empty)? Is there a maximum reason length?

**A.** A reason is required. No reason or a blank one is refused, and the `rejected` mail carries it word for word. A bare "rejected" makes the member phone. I haven't thought about a maximum length.

**Q22.** What should the approved and paid emails contain (amount, description, claim id, how/when payment was made)?

**A.** I haven't thought about that. Your call.

**Q23.** What are the valid ranges for spent_on: should a future date (relative to now.txt), an impossible date (e.g. 2027-02-30), or a very old date be refused, and is there a time limit after which expenses cannot be claimed (e.g. 90 days)?

**A.** A future spend date is refused, and a claim must be sent within 60 days of the day the money was spent. Day 60 is still in time, counting in UK dates. Claims from last summer turn up after the accounts are closed. It's the setting `claim_window_days`. I haven't thought about impossible dates.

**Q24.** Should description be allowed to be empty, and what is the maximum length of description (e.g. 500 or 2000 characters)?

**A.** At most 140 characters. Longer is refused, because that's the width of the column in the spreadsheet. I haven't thought about empty ones.

**Q25.** Should a rejected claim be allowed to be resubmitted or reopened, or must the member send a new one? Can a member edit or withdraw a claim after submitting it?

**A.** A rejected claim can be corrected and sent again by its member, and it keeps its number, with `POST /claims/{id}/resubmit`. A member can also withdraw their own claim while it is still submitted, with `POST /claims/{id}/withdraw`; it then shows `withdrawn`. I haven't thought about editing otherwise.

**Q26.** If the same member submits an identical claim (same amount, description and date) twice in quick succession, should the second be refused as a duplicate or accepted as a separate claim?

**A.** Refused, as long as the first one isn't rejected or withdrawn. Give a 409 with `duplicate_of` naming the first claim. People press the button twice, and paying twice is the mistake that's hard to undo.

**Q27.** Should claims left unapproved or approved-but-unpaid for a long time trigger anything on a timer (reminder emails, auto-reject or auto-expiry, flagging)? If so, after how long and to whom?

**A.** When a claim has been approved for 10 days and is still not paid, each treasurer gets one mail of kind `overdue` naming it, once per claim, and the member is not sent it. Approving feels like finishing, and then the transfer gets forgotten. I haven't thought about anything else on a timer.

**Q28.** Should login link requests be rate-limited per email address or in total (e.g. 5 per hour), and what should be returned when the limit is exceeded?

**A.** I haven't thought about that. Your call.

**Q29.** Should there be limits on claiming: a per-member total per month or year, a cap on how many claims can be waiting as submitted, or a garden-wide budget that approvals must stay within? What happens when a limit would be exceeded?

**A.** I haven't thought about that. Your call.

**Q30.** Is there a higher amount that needs a second treasurer's approval?

**A.** Yes. Over £100.00 needs two different treasurers, the same as the bank mandate. After the first approval it stays submitted and the member is told only after the second. £100.00 exactly needs one. The setting is `second_approval_over`.

**Q31.** What order should GET /claims return claims in, and should it support filtering by status or member, or paging with a page size limit (e.g. 100)?

**A.** Oldest first, by when the claim was sent in, because claims are paid in that order. Filtering by status, yes: `GET /claims?status=approved`. I haven't thought about paging.

**Q32.** Should we keep an audit log of who approved, rejected or paid each claim and when, visible to treasurers only?

**A.** Yes. The claim carries its `history`, with each step showing when, who and what. The examiner asks this every year.

**Q33.** Should claim IDs be unguessable (random) rather than sequential numbers?

**A.** No. The number is the year and a count, like 2027-001, starting again each year and never reused. It matches the paper forms in the treasurer's folder.

**Q34.** If now.txt is missing, unreadable or contains an invalid time, should we fall back to the real system clock? If the clock moves backwards, should anything already issued (sessions, tokens) be affected?

**A.** That's up to you.

**Q35.** Is there a cap on the number of members (e.g. 80 or 100), and what happens when POST /members would exceed it?

**A.** I haven't thought about that. Your call.

**Q36.** Should other treasurers (or the outgoing one) be emailed when a treasurer is added, removed or demoted?

**A.** I haven't thought about that. Your call.

**Q37.** Should emails be plain text only, in British English with amounts shown as £12.50, and is any other language needed? Should they greet the member by name, and what sign-off or group name and tone should be used (e.g. 'Community Garden Treasurer')?

**A.** I haven't thought about that. Your call.

**Q38.** Should the rejected email mention that the member may submit a new claim or give a contact for questions? Should the login email include an expiry notice and 'ignore this if you did not ask for it', and is the base link https://garden.example/login?token=... fixed as in the contract?

**A.** I haven't thought about that. Your call.

**Q39.** If a claim is marked paid by mistake, is a correction notice or reversal needed, or is paid final?

**A.** Paid is final. Once the money has left, the service can't get it back, so it shouldn't pretend to.

**Q40.** For a claim over £100.00, must the two approvals come from two different treasurers, neither of them the claim's own member (so a repeat approval by the same treasurer is refused)? If the claim belongs to a treasurer, do two OTHER treasurers need to approve, and what should happen if there are too few other treasurers (for example only two in total): should the claim simply wait?

**A.** Yes, over £100.00 needs two different treasurers, and the same treasurer approving again changes nothing; it simply doesn't count. If the claim is a treasurer's own, both approvals must come from other treasurers. I haven't thought about what happens when there aren't enough other treasurers. Your call. The limit is the setting `second_approval_over`.

**Q41.** Can a treasurer reject or mark paid their own claim, or is only approving barred? Proposal: a treasurer may not approve, reject or mark paid their own claim, and another treasurer does it. Also, may the treasurer who approved a claim also be the one who marks it paid, or must those be different people?

**A.** Only approving your own claim is something I've decided against. I haven't thought about a treasurer rejecting or marking paid their own claim, or whether the approver can also mark it paid. Your call.

**Q42.** When a treasurer is removed or demoted, should their sessions and unused login links stop working or lose treasurer powers immediately (powers checked on every call), with a demoted person remaining an ordinary member with a 30-day session? Should claims they approved but did not pay stay valid for another treasurer to pay, and should their earlier first approval on an over-£100 claim still count as one of the two?

**A.** A removed treasurer is a removed member, so they can't log in any more. I haven't thought about demotion, about whether claims they approved stay payable, or about whether their first approval still counts. Your call.

**Q43.** Besides creating treasurers via POST /members, should there be a call letting a treasurer (and only a treasurer) promote or demote an existing member (e.g. PATCH /members/{id} or POST /members/{id}/treasurer with {"treasurer": true/false})? Proposal: the last treasurer can never be demoted or deleted, a treasurer may delete or demote themselves if another exists, and if TREASURER_EMAIL differs on a later start, the new address is added as an extra treasurer and nobody is removed. Is that right?

**A.** The last treasurer can never be removed, because with no treasurer nobody can approve or add one. I haven't thought about a promote or demote call, a treasurer removing themselves when another exists, or a changed `TREASURER_EMAIL`. Your call.

**Q44.** When a rejected claim is resubmitted, are the £500 cap, 140-character limit, duplicate check and 60-day window applied again as of the resubmission date (so a claim rejected late can no longer be resubmitted)? May the member change amount, description and spent_on, does it go back to status submitted under the same id, with the earlier rejection kept in the history, and is there a limit on the number of resubmissions? If the amount moves across £100.00, does the two-approver rule apply to the new amount, and do approvals given before the rejection or withdrawal carry over or must all be redone?

**A.** It goes back to `submitted` under the same number, with `POST /claims/{id}/resubmit`. They may change amount, description, spent_on, receipt, category or miles, and whatever isn't sent stays as it was. Earlier approvals don't carry over, the over-£100 rule is judged on the amount when it's approved, the 60 days aren't counted again, and it isn't treated as a duplicate of itself. Only a rejected claim can be resubmitted, not a withdrawn one, and I haven't thought about the other limits or a cap on resubmissions.

**Q45.** Is 'within 60 days' counted from spent_on to the UK calendar date of submission, with the UK date taken from the now.txt time (e.g. 23:30Z in summer is already the next day in the UK)? Should impossible or badly formatted dates (e.g. 2027-02-30), empty or whitespace-only descriptions, and reject reasons over a maximum length (my plan: 500 characters) be refused with a 4xx?

**A.** Yes, it's counted in UK dates, so the UK calendar date is what matters, and day 60 is still in time. I haven't thought about impossible dates, empty descriptions or a length limit on reasons. Your call.

**Q46.** Should the duplicate rule block a claim identical to one of the same member that is submitted, approved or paid (everything except rejected or withdrawn), where 'identical' compares the amount after normalisation ('£12.5' equals '12.50') and the trimmed description, and is the check per member only?

**A.** Yes. It's per member, and it blocks anything not rejected or withdrawn with the same amount, spend date and description. Descriptions are compared ignoring capitals and spaces at the ends. Give a 409 with `duplicate_of` naming the first claim.

**Q47.** Is the 10-day overdue clock counted from the final approval (the second approval for claims over £100.00)? If the server was down or the clock jumps several days, should every claim past 10 days still get exactly one overdue mail? Should it go to every current treasurer at the time it fires (not to people removed or demoted, and a treasurer added later does not receive old overdue mails)?

**A.** Yes, the ten days run from the approval that made the claim `approved`, so the second one for a claim over £100. If it's rejected or paid first, no mail goes. I haven't thought about downtime or which treasurers count. Your call.

**Q48.** For the 18:00 UK daily digest: does 'claims waiting' mean only submitted claims (including those with one of two approvals), or also approved-but-unpaid ones? Should it leave out the recipient treasurer's own claims, and show a count and total in pounds plus claim id, member name, amount and description? Should it follow UK clock changes (GMT/BST), be sent once for that day only after downtime (not once per missed day), go to current treasurers only, and should a treasurer added after 18:00 get that day's digest or start the next day?

**A.** Waiting means submitted claims, and that includes one over £100 with only one approval. The `digest` lists each claim with its number and description. It's 18:00 UK clock time, summer and winter. I haven't thought about the rest. Your call.

**Q49.** If POST /members uses an email already belonging to a current member (case-insensitive), should it be refused with 409? May a removed member's email be re-added as a new member with a new id and no access to the old claims, which stay linked to the old member id and whose mail goes to the address stored on the old member record?

**A.** I haven't thought about duplicate addresses or re-adding someone. Your call. Mail about a removed member's old claims still goes to that person's old address, because we still owe them the money.

**Q50.** What can a removed member still do? Proposal: nothing. Their sessions die (401), they cannot read their claims, and they cannot resubmit or withdraw earlier claims, so only treasurers act on them. May treasurers still approve, reject or pay claims of a removed member, and may a member with unpaid approved claims be removed at all, without a warning?

**A.** Right, a removed member can't log in or send claims. Treasurers can still approve and pay their claims, because the group still owes them the money, and removing a member with claims outstanding is allowed. I haven't thought about a warning. Your call.

**Q51.** Should login-link requests be limited (my plan: 5 per hour per email, with 429 and no mail beyond that)? Should a request for a removed member return the same 404 and message as for a non-member? Should login tokens and session values be long random secrets (at least 128 bits), stored only as hashes, with DATA_DIR files readable only by the server's user?

**A.** I haven't thought about rate limiting. Your call. A removed member's address gets the same 404 with a line telling them to ask the treasurer. How tokens and files are secured is up to you.

**Q52.** Apart from the three specified mails, should members get email on withdrawal or resubmission? Should the rejected email name the treasurer who rejected it, or only give the reason and sign off as 'the Treasurer'? Should amounts, descriptions and reasons go into emails as plain text exactly as typed, with line breaks stripped from the subject so no headers or fake text can be injected?

**A.** I haven't thought about that. Your call.

**Q53.** Who can see a claim's history and the treasurer's reason? Proposal: the owning member sees status, reason and history entries, but treasurer names only appear to treasurers (members see 'treasurer'). The history keeps recording the acting treasurer's name and member id even after that person is removed. Is that right?

**A.** Each step's who and when is recorded on the claim's `history`, because the examiner asks every year. I haven't thought about hiding names from members. Your call.

**Q54.** Smaller points: (a) in a claim id like 2027-001, is the year the UK year of submission and is the count shared across all members? (b) should GET /claims?status= with an unknown value return 400 or an empty list, and is 'withdrawn' a valid filter? (c) should a claim be marked paid for exactly its approved amount only, with no partial payments or other amounts recorded?

**A.** (a) The id is the year and a count across the whole group, like 2027-001, starting again each calendar year and never used twice. It matches the paper forms. (b) I haven't thought about that. Your call. (c) I haven't thought about that. Your call.
