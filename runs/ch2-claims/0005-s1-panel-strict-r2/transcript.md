# Questions put to the client, and the client's answers

**Q1.** Should ordinary members see only their own claims, with treasurers seeing everyone's, or may every member see all claims, including amounts and descriptions?

**A.** A member sees only their own claims, and treasurers see all of them. What people spend, and what they get turned down for, is their own business.

**Q2.** May a treasurer approve, reject or mark paid their own claim, or must a different treasurer do it (and what happens if there is only one)? Should the treasurer who approved a claim also be allowed to mark it paid?

**A.** A treasurer can't approve their own claim; another treasurer has to, because the treasurer buys more than anyone and it mustn't look as if they pay themselves. What happens with only one treasurer, and whether the approver can also mark it paid, I haven't thought about. Your call.

**Q3.** Can there be more than one treasurer, and may any treasurer promote or demote other members, for example at a handover?

**A.** Yes, there are two or three treasurers. Who can promote or demote whom I haven't thought about. Your call.

**Q4.** Must a claim be approved before it can be marked paid, with rejected and paid claims being final?

**A.** A rejected claim isn't final: the member can correct it and send it again, and it keeps its number. Whether a claim must be approved before it's marked paid I haven't thought about. Your call.

**Q5.** Can a treasurer undo a mistake, such as reversing an approval or rejection, or unmarking a claim wrongly marked paid (or paid but never received), and up to what point?

**A.** An approved claim can still be rejected, with a reason, right up until it's paid. Once it's paid it's final, because the money has left and the service can't get it back, so it shouldn't pretend to.

**Q6.** Can a member edit or withdraw a claim after sending it, and if so only while it is still awaiting a decision?

**A.** A member can withdraw their own claim while it's still `submitted`. It then shows as `withdrawn` and nothing more can happen to it. Call it `POST /claims/{id}/withdraw`. Editing it in place I haven't thought about.

**Q7.** After a claim is rejected, should the member send a new one, or be able to correct and resubmit the same one?

**A.** Correct and resubmit the same one, and it keeps its number. Most rejections are a wrong amount or a missing receipt, and one number per purchase keeps the books readable. Call it `POST /claims/{id}/resubmit`.

**Q8.** Do members need to attach or show a receipt, now or later, possibly only above a certain amount, and how (link, file upload, reference number or handed over on paper)?

**A.** A claim of £10.00 or more must say where its receipt is, as a short text field `receipt`, like "paper, in the green tin". No uploads. Under £10.00 no receipt is asked for, because nobody keeps the receipt for a ball of twine. The limit is the setting `receipt_from`.

**Q9.** How do you pay people, what should be recorded when a claim is marked paid (e.g. payment date, method, bank reference, batch), and should this service hold members' bank details or are they kept elsewhere?

**A.** We pay by bank transfer. When marking paid the treasurer must give the bank `reference` and may give `paid_on`, which is today if left out; otherwise nobody can match the claim to the statement. Whether the service holds bank details I haven't thought about. Your call.

**Q10.** Is there a maximum amount for a single claim (which would also catch typos), or a threshold above which a second person must approve, now or later?

**A.** Yes to both. The largest single claim is £500.00 (setting `largest_claim`), since anything bigger goes to a committee vote and is paid by invoice. Over £100.00 needs two different treasurers (setting `second_approval_over`), the same as the bank mandate.

**Q11.** Is there a time limit for claiming (e.g. only spending from the last 90 days or the current financial year), and should late claims be refused or just flagged?

**A.** A claim must be sent within 60 days of the spend, counted in UK dates, and day 60 is still in time. Later ones are refused, not flagged, because last summer's claims turn up after the accounts are closed. The setting is `claim_window_days`.

**Q12.** When a member is removed, what should happen to their unpaid claims (submitted or approved): still payable and visible to treasurers, cancelled or rejected, or should removal be refused until they are settled?

**A.** Their claims stay. Treasurers still see them and can approve and pay them. They left the group, but the group still owes them the money.

**Q13.** When a member is removed, should their sessions and unused login links stop working immediately?

**A.** Yes. A removed member can't log in or send new claims.

**Q14.** Should the service refuse to remove or demote the last remaining treasurer, while allowing any other treasurer (including the first one set by TREASURER_EMAIL) to be removed, even by themselves?

**A.** Yes. The last treasurer can't be removed, because with no treasurer nobody can approve anything or add one. Any other treasurer can be removed. Demoting I haven't thought about.

**Q15.** Do you need a permanent history on each claim of who approved, rejected or paid it and when, and who should be able to see it?

**A.** Yes. Each claim carries its `history`, every step with when, who and what, because the examiner asks this every year. Anyone who can see the claim can see it.

**Q16.** How long must claim records and receipts be kept, should a removed member's name, email and past claims be retained for the accounts, and must anything be deleted after a period?

**A.** I haven't thought about that. Your call.

**Q17.** If the same claim seems to be sent twice (e.g. a double tap, a retry, or the same member, amount and date), should the service block it, warn or flag it, or accept it as a separate claim?

**A.** Block it. A claim with the same member, amount, spend date and description, while the first isn't rejected or withdrawn, is refused with 409 and `duplicate_of` naming the first claim. Paying twice is the mistake that's hard to undo.

**Q18.** How long should an emailed login link stay valid, bearing in mind some members may not check email for a day or two, and should it work only once?

**A.** Thirty minutes, and once only. This is about money, and half an hour is enough to find the email.

**Q19.** How long should someone stay logged in before needing a new link, and should idle sessions expire sooner?

**A.** A treasurer's session lasts 8 hours, because they may use the shared laptop in the hall. A member's lasts 30 days, because they're on their own phone. Idle expiry I haven't thought about.

**Q20.** Do any members share an email address (e.g. couples or households) but need to claim separately?

**A.** I haven't thought about that. Your call.

**Q21.** Should treasurers be emailed about new claims, and if so immediately for each one or as a periodic summary?

**A.** No mail per claim. Each treasurer gets one mail a day at 18:00 UK time, kind `digest`, listing the claims waiting, and none on a day with nothing waiting. After the plant sale twenty claims come in an hour.

**Q22.** Should anyone be reminded about claims left waiting for approval or payment, and if so who and after how many days?

**A.** When a claim has been approved for 10 days and is still unpaid, each treasurer gets one mail of kind `overdue` naming it, once per claim, and the member isn't sent it. Approving feels like finishing, and the member is too polite to ask.

**Q23.** Do you need a spreadsheet (CSV) export, totals or an annual report for your accounts, committee or auditor, or a link to banking or accounting software, and what should it contain?

**A.** A CSV at `GET /export/claims.csv` with exactly the spreadsheet's columns: `number,member,category,spent_on,amount,status,paid_on,reference`, for treasurers and the examiner only. For totals, `GET /summary` gives `waiting`, `owed` and `paid` this year, exact to the penny.

**Q24.** Do claims need categories or a budget/project (e.g. seeds, tools, events) for reporting or separate spending limits, now or later?

**A.** Yes. Each claim has a `category` from a list in a plain text file, `categories.txt`, that a treasurer can edit. No category means `other`, and one not on the list is refused. Separate limits per category I haven't thought about.

**Q25.** Do treasurers need to filter the claim list, for example to see only those awaiting approval or approved but not yet paid?

**A.** Yes. `GET /claims?status=approved` and so on gives only those, and every list is oldest first, because claims are paid in the order they came in.

**Q26.** Do you need a way to change a member's email address while keeping their claim history, or is removing and re-adding them enough?

**A.** I haven't thought about that. Your call.

**Q27.** Can a removed member be added back later with the same email, and should they then see their old claims?

**A.** I haven't thought about that. Your call.

**Q28.** Should we limit how often a login link can be requested for one address, so nobody can flood a member's inbox?

**A.** I haven't thought about that. Your call.

**Q29.** Should other treasurers, or the affected person, be emailed when a member is added or removed or given treasurer rights, so that a misused treasurer account gets noticed?

**A.** I haven't thought about that. Your call.

**Q30.** Who will run and look after the server, and do you need a backup or restore method beyond copying the data folder?

**A.** I haven't thought about that. Your call.

**Q31.** Should the service refuse a spending date in the future, and should 'today' follow UK local time (including summer time) or is UTC fine?

**A.** Yes, a spend date in the future is refused. Dates follow UK time.

**Q32.** If there are claim limits or rules, should a treasurer be able to change them while the service is running, or is it fine for a developer to edit a config file?

**A.** A treasurer changes them while it's running, no developer needed, through `GET` and `PUT /settings`. The committee votes on them at the annual meeting. A change applies at once and is kept.

**Q33.** Should a removed member still get emails about their outstanding claims, such as 'approved' or 'paid'?

**A.** Yes. The `approved` and `paid` mails still go to their address, because the group still owes them the money.

**Q34.** Should anything happen automatically to a claim nobody acts on, such as expiring it or escalating it to someone else?

**A.** I haven't thought about that. Your call.

**Q35.** Do you want members to be able to log out, or log out of all devices, for example after using a shared computer?

**A.** Yes, `POST /logout` ends the session at once. Logging out of all devices I haven't thought about.

**Q36.** Besides member and treasurer, do you expect other roles soon, such as committee approvers or a read-only auditor?

**A.** Yes, the independent examiner, who can read every claim and change nothing; add them with `"examiner": true`. Today examining the accounts means printing everything.

**Q37.** Might you ever deal in currencies other than pounds, or need to reclaim VAT or Gift Aid on claims?

**A.** I haven't thought about that. Your call.

**Q38.** Might other groups or a second garden use this same service later, with their own members and treasurers?

**A.** I haven't thought about that. Your call.

**Q39.** Will someone in your group need to change the wording of the emails without touching the code?

**A.** I haven't thought about that. Your call.

**Q40.** Besides email, are you likely to want other notifications later, such as text or chat messages?

**A.** I haven't thought about that. Your call.

**Q41.** A claim over £100 needs two treasurers and nobody can approve their own, so with only two treasurers, a treasurer's large claim has just one eligible approver. Should it wait until another treasurer is added, should one approval be enough, or is there another rule you want?

**A.** It waits. For a treasurer's own claim over £100.00, both approvals have to come from other treasurers, so with only two of you it sits until a third is added. It's the same rule as the bank mandate, and it mustn't look as if the treasurer pays themselves. The limit is the setting `second_approval_over`.

**Q42.** How does the treasurer know which bank account to pay: do you already keep members' bank details elsewhere, or do you need members to give them through this service?

**A.** I haven't thought about that. Your call.

**Q43.** When a treasurer changes a setting such as the £100 two-approval threshold or the receipt limit, should claims already sent in or part-approved follow the new value or the one in force when they were sent?

**A.** The two-approval limit is checked when each approval is given, against the setting as it is at that moment. A change applies at once. What the receipt limit does to claims already sent in, I haven't thought about. Your call.

**Q44.** A single treasurer could raise the £100 two-approval limit, approve a claim and put it back, so should changes to the money settings need a second treasurer, or is it enough to record them and email the other treasurers?

**A.** I haven't thought about that. Your call.

**Q45.** May a treasurer mark their own claim as paid once others have approved it, or must a different treasurer do that?

**A.** I haven't thought about that. Your call.

**Q46.** If a rejected claim is corrected and resubmitted after the 60-day window has passed, should it be accepted (provided it was first sent in time) or refused? Is there any deadline for resubmitting, and how should the limit apply if the member changes the spend date?

**A.** Accept it. The 60 days aren't counted again when a rejected claim is corrected and sent back, because it was sent in time the first time. A deadline for resubmitting, or what happens if they change the spend date, I haven't thought about. Your call.

**Q47.** Are there existing claims in your spreadsheet, paid or still outstanding, that need loading into the service before you start using it?

**A.** I haven't thought about that. Your call.

**Q48.** Is the examiner strictly read-only, perhaps someone outside the group, or can they also be an ordinary member who sends in claims, or even a treasurer who approves them?

**A.** Strictly read-only. The examiner can read every claim and change nothing, and they aren't a treasurer. They're someone outside the committee who checks the accounts once a year. Whether they can also send in claims of their own, I haven't thought about. Your call.

**Q49.** Who may call `GET /summary`: only treasurers and the examiner, or also ordinary members, and if members, do they see the whole group's totals or just their own?

**A.** Only treasurers and the examiner. A member asking for `GET /summary` is refused, because it's the whole group's money and that isn't theirs to see.

**Q50.** In `GET /summary`, does "this year" mean the calendar year or your financial year (if the latter, what date does it start, and might that change), and is it judged by the date paid or the date spent?

**A.** Our financial year, 1 April to 31 March, because that's the year in the group's constitution. `paid` counts claims paid in the current one, so it goes by the date paid. Whether that date might change, I haven't thought about. Your call.

**Q51.** When a claim over £100 has had only one of its two approvals, should it still count as `submitted`, so that the member can withdraw it and it appears as waiting rather than owed?

**A.** Yes. After the first approval it's still `submitted`, and the member isn't told anything until the second approval. It counts as waiting and shows on the treasurers' evening `digest` as still waiting.

**Q52.** If a claim has one of its two approvals and that treasurer is then removed from the group, does their approval still count?

**A.** I haven't thought about that. Your call.

**Q53.** If a treasurer mistypes the bank reference or payment date when marking a claim paid, should they be able to correct just those details, leaving the claim paid and showing the change in the history?

**A.** I haven't thought about that. Your call.

**Q54.** What categories do you use in your spreadsheet today, and which should the list start with on day one?

**A.** Start with seeds and plants, tools, hall hire, refreshments, printing, travel, and other. They go in `categories.txt`, one per line, and a treasurer can add to it, because the committee adds one most years.

**Q55.** Is the committee or anyone else already talking about changing how claims work in the next year or so, and if so, what?

**A.** Yes, the way mail is sent. We're moving to our web host's mail service next year. So when `MAIL_COMMAND` is set, each mail should be handed to that command as JSON on its standard input, and nothing written to the outbox.
