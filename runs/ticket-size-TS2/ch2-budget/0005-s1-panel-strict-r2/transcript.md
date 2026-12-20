# Questions put to the client, and the client's answers

**Q1.** Who should share a trip's costs by default: everyone with a confirmed place, only those who actually went, or a list the organiser can adjust for each trip? Should anyone on the waiting list or who turned down a place, and so never had one, pay nothing?

**A.** The people who went share it, and a member's guest counts as one more head, with the member paying the guest's share. The guest isn't in the system, so the host answers for them. Anyone on the waiting list, or who never had a place, pays nothing.

**Q2.** If someone drops out late or doesn't show up, do they still owe a share (perhaps only for costs like the minibus or a pre-booked hut), and does it matter how late they dropped out?

**A.** Someone who drops out inside the late window still pays their share of all the costs, plus their guest's, because the minibus was booked for them. Someone who dropped out earlier than that owes nothing. Make it a setting, `late_dropout_pays`, on by default.

**Q3.** Is every cost shared by the same people, or can some be split among only some of them (e.g. a tea stop, tolls for one car, or the hut for those staying overnight)?

**A.** Every cost is shared by the people who went. That's all I've thought about.

**Q4.** Does everyone sharing a cost pay an equal amount, or do some pay less, nothing or more (e.g. organisers, volunteer drivers, leaders, juniors, students, concessions or guests)?

**A.** Everyone pays an equal share. The only twist is that a member pays their guest's share as well.

**Q5.** If people join, drop out or are removed after costs are entered, should shares recalculate automatically, or be fixed at some point (e.g. trip start, or when the organiser closes the accounts)?

**A.** Shares follow whoever is on the trip until an organiser settles the accounts. Settling freezes the costs, and an organiser can reopen them if there's a mistake.

**Q6.** If a trip is cancelled after money has been spent (e.g. a non-refundable hut deposit), can that cost be recorded, and who should share it, if anyone?

**A.** I haven't thought about that. Your call.

**Q7.** Can costs be added before the trip (e.g. deposits and advance bookings), with shares following changes to who's going, and is there a time limit after the trip for adding them?

**A.** I haven't thought about that. Your call.

**Q8.** Can the payer be someone who isn't going on the trip (e.g. an organiser who booked the hut), and be repaid in full without owing a share?

**A.** The cost is shared among the people who went, so someone who didn't go owes no share. An organiser can record a cost for anyone.

**Q9.** Should the club itself ever pay or subsidise part or all of a cost from its funds, or be owed money, or is it always between members?

**A.** I haven't thought about that. Your call.

**Q10.** Do you need to record money coming in that reduces what people owe (e.g. a returned deposit, a refund, deposits collected in advance or a club subsidy)?

**A.** I haven't thought about that. Your call.

**Q11.** Should people who owe pay those who fronted the money directly, using as few payments as possible, or should everyone pay one person (such as the organiser or a treasurer) who repays the others?

**A.** People pay whoever fronted the money directly, using as few payments as possible. Keep that working-out as its own part that can be swapped with `SETTLEMENT_PLANNER`, because clubs argue about the best way.

**Q12.** Do you need the service to record that someone has paid (e.g. Sam has paid Alex £12), so the settlement shows only what is still outstanding?

**A.** I haven't thought about that. Your call.

**Q13.** If so, who may mark a payment as made (the payer, the recipient or an organiser), and can it be undone if marked by mistake?

**A.** I haven't thought about that. Your call.

**Q14.** Should a trip's costs be locked at some point (e.g. when an organiser closes them, or a set time after the trip), so figures can't change, and who can close or reopen them?

**A.** Yes. An organiser settles the accounts once the trip has started, and after that costs can't be added, changed or deleted. Only an organiser can settle or reopen.

**Q15.** If a cost is corrected or added, or someone drops out, after people have been told what to pay or have paid, how should it be put right? Is it enough to show the difference as further payments owed?

**A.** An organiser reopens the accounts, fixes it, and settles again. Beyond that I haven't thought about it. Your call.

**Q16.** May any member on the trip edit or delete any cost, or only the person who entered it, the named payer and organisers?

**A.** A member can only change or delete their own entries. An organiser can change or delete anything.

**Q17.** May a member add a cost naming someone else as the payer, or only record what they paid themselves, with organisers able to record for anyone?

**A.** A member records only what they paid themselves. If they leave out `paid_by`, it means them, and naming someone else is refused. Organisers can record for anyone.

**Q18.** Who may see a trip's costs and settlement (or add costs): only those with a confirmed place, or also people on the waiting list, and people who dropped out or were removed but still owe or are owed money?

**A.** Only the people who went can see the costs, and anyone not on the trip can't add any. Waiting-list people and those who dropped out early see nothing. A late drop-out who still pays counts as having gone and sees their own share.

**Q19.** Should everyone on the trip see everyone's shares, balances and payments, or should ordinary members see only their own lines, with organisers seeing all?

**A.** Ordinary members see the costs and the total, but only their own share and the payments they're part of. Organisers see everything. What a person owes is their business.

**Q20.** Should people be emailed what they owe, and if so when (on each cost change, when an organiser declares costs final, or some time after the trip)? Who may trigger or re-send it?

**A.** When an organiser settles the accounts, each person who owes gets one email with their amount and who to pay. Settling a second time sends nothing new.

**Q21.** How do people pay each other (e.g. bank transfer or cash), and should the service show or email bank details or phone numbers? If so, where would these come from?

**A.** I haven't thought about that. Your call.

**Q22.** If a member is removed from the club while they still owe or are owed money, should their entries be kept under their name until settled, or should removal be blocked?

**A.** I haven't thought about that. Your call.

**Q23.** Should people who haven't paid get automatic reminders, and if so after how long, how often and until when?

**A.** I haven't thought about that. Your call.

**Q24.** Do you want a history of who added, changed or deleted each cost and when, to settle disputes, and may all members on the trip see it or only organisers?

**A.** Yes. Keep a record of every add, change and delete, with who did it, when, and the figures before and after. Only organisers can read it.

**Q25.** Should the named payer (or anyone else) be emailed when someone else adds, changes or deletes a cost in their name, so mistaken or false entries get noticed?

**A.** I haven't thought about that. Your call.

**Q26.** Should settlement emails show each person only their own amounts, or the whole trip's breakdown?

**A.** Only their own: the amount they owe and who to pay.

**Q27.** Is each trip always settled on its own, or should debts carry over and be netted across trips?

**A.** I haven't thought about that. Your call.

**Q28.** Is everything in pounds sterling, or are some trips' costs paid in another currency?

**A.** Pounds by default, but the currency sign is a setting, `currency_symbol`, so the club can change it without a rewrite.

**Q29.** Are there money debts from past trips (e.g. in the email thread) that need entering into the service, or does it start fresh with new trips?

**A.** I haven't thought about that. Your call.

**Q30.** When an amount doesn't divide exactly into pence, is it fine for some people to pay a penny more, or should the payer or club absorb the difference?

**A.** Yes, some people pay a penny more. The odd pennies go one each to the first people in sign-up order, and each cost is divided on its own. That's fair and comes out the same every time.

**Q31.** Should there be an upper limit on a single cost, above which it is refused or needs an organiser, and if so what amount?

**A.** I haven't thought about that. Your call.

**Q32.** The service has no way to record guests yet, so how should it learn that a member is bringing one: does the member add the guest (at sign-up or later), does an organiser, or either; up to when can a guest be added or removed (before the trip, after it has started, or until settling), given that it changes what the host owes; and can a member bring more than one?

**A.** I haven't thought about that. Your call.

**Q33.** Should a guest take up one of the trip's places, so that a full trip means the member and guest may have to wait, and might guests later get places of their own?

**A.** I haven't thought about that. Your call.

**Q34.** If someone had a place but didn't turn up and never dropped out, should they pay as if they went, and should an organiser be able to correct who actually went before settling (including no-shows and people who came along without a place)?

**A.** I haven't thought about that. Your call.

**Q35.** If someone drops out inside the late window and a person from the waiting list takes their place and goes, does the one who dropped out still pay a share as well as their replacement?

**A.** Yes. The one who dropped out late still pays their share because the minibus was booked for them, and the replacement went, so they pay too.

**Q36.** If a guest is removed inside the late window, does the guest's share still have to be paid, as for a late drop-out?

**A.** I haven't thought about that. Your call.

**Q37.** If an organiser reopens a trip, changes the figures and settles again, should people whose amount or payee has changed (including those who now owe nothing) get a corrected email, or does "nothing new is sent" apply even then?

**A.** I haven't thought about that. Your call.

**Q38.** If a setting or sharing rule changes after a trip has been settled, should that trip keep exactly the shares and payments people were told, even if it is later reopened and settled again?

**A.** I haven't thought about that. Your call.

**Q39.** If someone paid a cost but didn't go (say they booked the hut and then dropped out early), should they be able to see that cost and the repayments due to them, or do only organisers see it?

**A.** Only organisers see it. Someone who didn't go sees nothing of the trip's costs.

**Q40.** Is each of these choices (late drop-outs paying, the payment method, the currency sign) always one for the whole club, or might an organiser want to vary any of them for a particular trip?

**A.** Late drop-outs paying and the currency sign are club settings, `late_dropout_pays` and `currency_symbol` in `config.json`. I haven't thought about varying them per trip, or about the payment method. Your call.

**Q41.** Which changes to cost sharing do you think the club is likely to want later, such as splitting a cost among only some people, discounts for drivers or juniors, or different rules for different kinds of cost?

**A.** Weighted shares, like half price for juniors. So keep dividing a cost as its own part that can be swapped with `COST_SPLITTER`.

**Q42.** What other ways of working out who pays whom do clubs argue for (for example, everyone pays a treasurer), so that the swappable part is given what it would need?

**A.** I haven't thought about that. Your call.

**Q43.** Might a treasurer or trip leader later need to settle accounts or manage costs without being a full organiser?

**A.** I haven't thought about that. Your call.

**Q44.** Are you likely to want to record who has paid, or take payments online, at a later stage?

**A.** I haven't thought about that. Your call.
