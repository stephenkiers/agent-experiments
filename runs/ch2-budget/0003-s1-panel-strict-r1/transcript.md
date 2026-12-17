# Questions put to the client, and the client's answers

**Q1.** By default, who shares a trip's costs and how: equally among everyone with a place, only those who actually turned up, or some other way?

**A.** Equally among the people who went, counting a member's guest as one more head placed right after them. The member pays the guest's share, since the guest isn't in the system and the host answers for them.

**Q2.** Do some costs (such as the hut, the minibus or a tea stop) apply only to some people on the trip, so that whoever enters a cost needs to choose who shares it?

**A.** No, a cost is shared by everyone who went. There's no picking who shares each one.

**Q3.** If someone drops out after money has been spent, or too late for their place to be refilled, do they still owe a share, of which costs, who decides, and might that rule change?

**A.** If they drop out inside the late window they still share all the costs, for themselves and any guest, and keep their place in the sign-up order. The minibus was booked for them, so it isn't fair to leave the others to pay. Whether late drop-outs pay is a setting the club can change, `late_dropout_pays` in config, on by default. Someone who dropped out earlier pays nothing.

**Q4.** If someone had a place but did not turn up on the day, do they still pay their share, and does anyone need to be able to mark this?

**A.** I haven't thought about that. Your call.

**Q5.** If a dropout's place is filled from the waiting list, does the replacement pay the share and the person who dropped out pay nothing?

**A.** It depends on when they dropped out. If it was before the late window they owe nothing and the person who took the place went, so they share. If it was inside the late window the drop-out still pays their share.

**Q6.** Should anyone, such as drivers, trip leaders, organisers or juniors, go free or pay a reduced share?

**A.** No, everyone pays an equal share.

**Q7.** If people are added to or removed from a trip after costs have been entered (late sign-up, dropout, accepted waiting-list offer), should everyone's shares recalculate automatically?

**A.** I haven't thought about that. Your call.

**Q8.** If a trip is cancelled after money has been spent (such as a non-refundable hut deposit), who should pay it: those who had places, the club, or someone else?

**A.** I haven't thought about that. Your call.

**Q9.** Can costs be added before the trip happens, such as deposits paid weeks ahead, and should people who join later share them?

**A.** I haven't thought about that. Your call.

**Q10.** Do people ever pay the organiser deposits or money in advance for a trip, which should count against what they owe?

**A.** I haven't thought about that. Your call.

**Q11.** Should payments go directly between members (ideally in as few transfers as possible), or should everyone pay one person, such as the organiser or treasurer, who then repays those owed?

**A.** Directly between members, in as few payments as it can manage. Keep the working-out as its own part that can be swapped with `SETTLEMENT_PLANNER`, because clubs argue about the best way.

**Q12.** Should the service record payments as made, including part payments, so that it shows only what is still outstanding and nobody is asked or counted twice?

**A.** I haven't thought about that. Your call.

**Q13.** Who can mark or confirm a payment: the person paying, the person receiving, an organiser, or any of them?

**A.** I haven't thought about that. Your call.

**Q14.** Can the person who paid for something be someone without a place on the trip, such as an organiser or driver who didn't go, or someone who has since dropped out?

**A.** An organiser can record a cost as paid by anyone. Someone who isn't on the trip can't enter or touch costs themselves.

**Q15.** Can an ordinary member record a cost as paid by someone else, or only as paid by themselves (with organisers able to name anyone)?

**A.** Only as paid by themselves. If they leave out `paid_by` it means them, and naming someone else is refused. Organisers can name anyone, so nobody can put a debt on someone else.

**Q16.** Can any member on the trip edit or delete any cost, or only the person who entered it, the person who paid and organisers, and do you expect that rule to tighten later?

**A.** A member changes or deletes only their own entries, and an organiser can change or delete anything. I haven't thought about tightening it later.

**Q17.** Should a trip's costs be closed or locked at some point (when an organiser closes them, or a set number of days after the trip), and who can then change or reopen them?

**A.** An organiser settles the accounts, and only once the trip has started. That freezes the costs, so changes are refused with a plain message, and it mails each person who owes once. An organiser can reopen to fix a mistake, and settling twice does nothing new.

**Q18.** If a cost is added or corrected after some people have already paid, what should happen: should the service simply show the new difference to be paid or refunded?

**A.** I haven't thought about that. Your call.

**Q19.** Do you need to record money coming back, such as a hut refund or a returned deposit, as well as money spent?

**A.** I haven't thought about that. Your call.

**Q20.** Who should see a trip's costs and settlement: everyone on the trip and organisers see all amounts, or do ordinary members see only their own share and payments?

**A.** Everyone who went sees the costs and the total. Of the settlement, each person sees only their own share and the payments they're part of, and organisers see all. What a person owes is their business.

**Q21.** For seeing costs, does "member on the trip" mean only people with a confirmed place, or also those on the waiting list or holding an unanswered offer?

**A.** Only people who went. Anyone waiting or holding an offer sees nothing.

**Q22.** Should people on the waiting list who never got a place always owe nothing?

**A.** Yes, someone still waiting who never had a place owes nothing.

**Q23.** If someone paid for something and then dropped out or lost their place, should they still be able to see that trip's costs and settlement?

**A.** If they dropped out inside the late window they still pay, so they see the costs and their own share like a member who went. If they dropped out earlier they see nothing.

**Q24.** Which events should send money emails (each cost added or changed, an organiser saying the costs are final, a set time after the trip), and who should receive them?

**A.** Only the organiser settling the accounts sends money mail. It goes once to each person who owes, with the amount and who to pay, and settling again sends nothing new.

**Q25.** Should the people affected get an email when someone else adds, changes or deletes a cost, or when a correction changes an amount they have already been told?

**A.** I haven't thought about that. Your call.

**Q26.** Should the service chase unpaid amounts with reminder emails, and if so how long after, how often, until when, and should that schedule be adjustable?

**A.** I haven't thought about that. Your call.

**Q27.** What may the settlement or emails show so people can arrange payment: only names, or also email addresses, phone numbers, bank details or a payment note that the service would need to store?

**A.** A plain figure and a name to pay is what members want. I haven't thought about storing anything more.

**Q28.** When an amount doesn't divide evenly into pence, should some people pay a penny more, should the payer absorb the difference, or should shares be rounded up?

**A.** The odd pennies go one each to the first people in sign-up order, and each cost is divided on its own. So 1.00 among three is 34, 33, 33. It's fair and comes out the same every time.

**Q29.** If a member who still owes or is owed money is removed from the club, should removal be blocked, or allowed with their balance kept on record under their name for others to see?

**A.** I haven't thought about that. Your call.

**Q30.** Do non-members, guests or children ever come on trips and need to be counted, for example with one member paying more than one share?

**A.** Yes, a member's guest counts as one more head, and the member pays both shares. So a member with a guest and a member alone sharing 30.00 owe 20.00 and 10.00.

**Q31.** Is there, or might there later be, a club subsidy or a fixed contribution per head (such as a set minibus fare) instead of only splitting actual costs?

**A.** I haven't thought about that. Your call.

**Q32.** Do you need a history of who added, changed or deleted each cost and when, to settle disputes, and if so who can see it?

**A.** Yes. Every add, change and delete is kept with who did it, when, and the figures before and after, and only organisers can read it. That's how disputes about who changed what get settled.

**Q33.** Might there later be other roles, such as a treasurer or trip leader, who alone can edit costs or see the settlement?

**A.** I haven't thought about that. Your call.

**Q34.** Might balances later be carried across several trips, so people settle one running total instead of trip by trip?

**A.** I haven't thought about that. Your call.

**Q35.** Could people later pay online or by bank link, so that payments need to carry references, bank details or a status?

**A.** I haven't thought about that. Your call.

**Q36.** Are all costs in pounds sterling, or might some (such as tolls or tea stops on trips abroad) be in another currency?

**A.** Pounds by default, but the sign is a setting, `currency_symbol`, so the club can change it without a rewrite. I haven't thought about mixing currencies on one trip.

**Q37.** The sign-up service has no way to record a guest today. Should I add one as part of this work, and if so who records, adds or removes the guest: the member (at sign-up or later), an organiser, or either?

**A.** I haven't thought about that. Your call.

**Q38.** Does a guest take up one of the trip's places, so that a member with a guest needs two free places and otherwise both wait on the waiting list?

**A.** I haven't thought about that. Your call.

**Q39.** Costs are shared by everyone who went, but is it likely that some cost (say the minibus, for people who drive themselves) will need to be left off certain people?

**A.** No. A cost is shared by everyone who went, and there's no picking who shares each one.

**Q40.** If an organiser reopens a settled trip, corrects a mistake and settles again, should people whose amount or payee changed get a new email with the corrected figures, including anyone who was told to pay and now owes nothing? You said settling again sends nothing new.

**A.** I haven't thought about that. Your call. What I meant is that settling a trip that's already settled sends nothing new; I hadn't thought past a reopen and correction.

**Q41.** If a setting or rule (such as `late_dropout_pays`) or a trip's date changes later, should what people already owe stay fixed by what was in force at the time? This covers existing late drop-outs, and settled trips that an organiser reopens to fix a mistake.

**A.** I haven't thought about that. Your call.

**Q42.** If someone paid for something (say a deposit, or as a driver) but didn't go and isn't a late drop-out, for example because they dropped out early or never had a place, should they be able to see what they're owed and by whom, or see nothing for that trip?

**A.** They see nothing for that trip. Someone who didn't go, whether they dropped out early or never had a place, sees nothing.

**Q43.** Can someone who dropped out inside the late window, and so still pays, add costs they paid for (such as a hut booking) and change or delete their own, or can they only view, with an organiser entering costs for them?

**A.** I haven't thought about that. Your call.

**Q44.** If an organiser enters a cost as paid by a member, may that member change or delete it, or does "their own entries" mean only the ones they typed in themselves?

**A.** I haven't thought about that. Your call.

**Q45.** Until when can a guest be added or removed, and does a guest removed inside the late window still have to be paid for, as a late drop-out would?

**A.** I haven't thought about that. Your call.

**Q46.** Can a member bring more than one guest to a trip, now or later, and might a guest or junior ever count as less than a full share?

**A.** I haven't thought about more than one guest. For now everyone pays an equal share, though the club may want things like half price for juniors one day.

**Q47.** Will you want to enter and settle costs for trips that happened or were already booked before this goes live?

**A.** I haven't thought about that. Your call.

**Q48.** Two people sometimes enter the same bill, or a retry sends it twice. Should an identical cost be accepted and left for someone to delete, or refused?

**A.** I haven't thought about that. Your call.

**Q49.** Should the way costs are divided be swappable by a setting, as you asked for who-pays-whom, or is the equal split fixed enough to stay as it is?

**A.** Yes, make dividing a cost its own part that can be swapped with `COST_SPLITTER`. The club may want weighted shares later, like half price for juniors.

**Q50.** Which money rule do you think the committee is most likely to change in the next year or so: who pays, how it's split, rounding, or who can see what?

**A.** I haven't thought about that. Your call.

**Q51.** If a settlement email fails to send, is it enough that it is retried or logged like other failed club mail, or does an organiser need a way to resend it?

**A.** I haven't thought about that. Your call.
