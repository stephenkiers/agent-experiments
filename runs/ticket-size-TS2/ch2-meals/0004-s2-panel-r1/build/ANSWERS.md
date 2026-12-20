# Questions put to the client, and the client's answers

**Q1.** Who should be able to add, change and delete a trip's meals: only organisers, or also a designated trip cook or any member going on the trip?

**A.** Only organisers create, change or remove meals. A member trying it gets refused, though anyone logged in can read them.

**Q2.** Should each meal's headcount be worked out automatically from the people with a confirmed place, updating as people drop out, move up or the trip is cancelled, or should waiting-list or offered people be counted too?

**A.** Work it out automatically from the seats of going bookings, members plus their guests. The waiting list doesn't count, and when someone is promoted the count picks them up.

**Q3.** When a meal contains something that a person going is allergic to, what should happen: save it and warn someone, or refuse to save the meal?

**A.** Save it, but flag it hard. An allergy is a hard flag and shows in `allergy_flags`, while a preference like vegetarian never flags. Safety comes first, but it isn't a refusal.

**Q4.** Who should be told about an allergy clash, and how: all organisers, only whoever added the meal, the affected member, or some combination?

**A.** The cook and the trip contacts get one `meal_allergy` mail. It names the meal and the allergen, never the person.

**Q5.** Should the allergy check and warning also apply when a clash arises after the meal is planned, for example when someone signs up, moves up from the waiting list or updates their diet?

**A.** Yes, any new clash counts, however it arises, because the check runs on whoever is actually eating. It mails once, and only mails again if the clash goes away and then comes back.

**Q6.** Who may see each member's diet, allergies and free-text notes: only organisers (all of them, or only those running that trip), or also a cook or other members on the trip? Should non-organisers see names, only totals, or nothing?

**A.** Plain members see no diet information at all. The cook and organisers see counts by diet and `allergy_flags`, as counts only. Only organisers see `people`, which is who has what. Free-text notes never appear anywhere, because this is medical detail across 200 members.

**Q7.** Should allergies be free text or picked from a club list that organisers can extend? If free text, must related words such as 'peanut', 'Peanuts' and 'nuts' (or 'dairy') match, or should organisers be shown anything that needs a human check?

**A.** I haven't thought about that. Your call.

**Q8.** Should the service check whether meals suit vegetarians and vegans, and if so how would it know: by marking each ingredient (meat, fish, dairy and so on), marking the whole meal, or leaving it to organisers to judge?

**A.** Each meal can carry `variants`, a list of ingredients per diet, and the organiser writes those. Someone whose diet has no variant eats the main ingredients, unless a fallback in `diet_fallbacks` says otherwise. For example, a vegetarian can eat the vegan variant, but a vegan never eats the vegetarian one.

**Q9.** When a meal doesn't suit someone's diet or allergy, should they get an alternative dish or substitute ingredient, with the service working out who gets which and splitting headcounts and shopping quantities?

**A.** Yes. Each eater gets their own diet's variant, or the fallback set in `diet_fallbacks`, and the counts and shopping follow from that.

**Q10.** Do guests, leaders or other people without a member's place ever eat on trips, so that organisers need to add them, have their diets considered, or override the headcount?

**A.** Guests on a member's booking do eat, and their seats count in the headcount. Beyond that I haven't thought about it. Your call.

**Q11.** Do people attend only part of a trip, skip particular meals, arrive late or bring their own food, so that the service needs to track who eats each meal?

**A.** Yes. A going member can mark themselves out of a single meal with `POST /trips/{id}/meals/{mid}/attendance {"eating": false}`, and their guest follows them. It's harmless to repeat and can be undone, and someone who isn't going is refused. People miss a lunch for a pub or a hill.

**Q12.** If someone on a trip has never filled in their diet, should organisers be shown them as 'unknown' rather than assuming they can eat everything?

**A.** I haven't thought about that. Your call.

**Q13.** Can organisers enter or correct a diet for a member who can't or won't use the service, or may only members edit their own?

**A.** I haven't thought about that. Your call.

**Q14.** Should members' free-text notes (which may include medical details such as coeliac, diabetes or an EpiPen) be shown to organisers as written, and should they be more restricted than allergies?

**A.** No, notes never appear to anyone through the service, organisers included. It's medical detail.

**Q15.** Should organisers see one summary per trip of who is going with their diet, allergies and notes, a who-eats-what list on each meal, or are warnings on meals enough?

**A.** Organisers see `people` on the meal view, with each person's `member_id`, `name`, `diet` and `allergies`. Nobody else sees names.

**Q16.** Who may view a trip's meals and shopping list: any logged-in member, only people with a place plus organisers, or organisers only?

**A.** Any logged-in member can read the meals. The shopping list is only for an organiser or the shopper of a meal on that trip, and others are refused.

**Q17.** How long should diet and allergy information (and past trips' meals) be kept: should health information be deleted or hidden when a trip is over or cancelled, or when a member is removed from the club?

**A.** I haven't thought about that. Your call.

**Q18.** Is it enough to tell members who can see their diet information, or must they give explicit consent before their allergies are stored or shared with organisers?

**A.** I haven't thought about that. Your call.

**Q19.** If numbers or dietary needs change after the shopping list has been sent or the food bought, should organisers or the buyer be told, and up to how long before the trip?

**A.** Once the shopper or an organiser marks shopping done with `POST /trips/{id}/shopping/done`, the quantities are recorded as `bought` and a drop in numbers never shrinks that. If numbers go up, a `top_up` shows and the shopper gets one `meal_topup` mail per increase, or the trip contacts get it if there's no shopper. If people then drop out again, the top-up just clears with no mail. You can't unbuy rice.

**Q20.** Should the shopping list, meal plan or food summary (headcount and allergies) be emailed automatically or be printable before the trip, and if so to whom and how long before?

**A.** There's a printable sheet at `GET /trips/{id}/shopping/print` for an organiser or a shopper, with no names or diets on it. Whether to email it automatically I haven't thought about. Your call.

**Q21.** Should members be emailed to fill in or check their diet and allergies, for example when they get a place on a trip with meals?

**A.** I haven't thought about that. Your call.

**Q22.** May an allergy warning email name the person and their allergy, given it may sit in inboxes or be forwarded, or should it only say there is a clash and leave the details in the service?

**A.** Never name the person. The mail names the meal and the allergen only.

**Q23.** Should people on the waiting list have the same access to meals and shopping as people going, and should their allergies be included in what organisers see?

**A.** They can read meals like any member, but they aren't counted, can't skip meals, and the allergy check only covers people who are actually eating.

**Q24.** Should shopping quantities be exact, or rounded up to practical amounts or pack sizes with a spare margin, and might that rule differ by trip or item?

**A.** Add each line up first, then round it up once to the pack step for its unit, set in `shopping_steps`. The defaults are 50 for g, 50 for ml and 1 for each, and the club can change them because pack sizes change. It goes by unit, not by trip, and adds no spare margin.

**Q25.** Are g, ml and 'each' enough as units, or do you need others such as kg, litres, tins or packets (for example showing 2.4 kg rather than 2400 g)?

**A.** I haven't thought about that. Your call.

**Q26.** Do organisers want to reuse meals or whole menus from earlier trips, or keep a recipe collection, instead of retyping ingredients?

**A.** I haven't thought about that. Your call.

**Q27.** Do meals need a day or date so a weekend trip can be listed in order, or is a name and kind enough?

**A.** I haven't thought about that. Your call.

**Q28.** Should meals be available on every trip, with nothing to switch on, or only on some trips?

**A.** I haven't thought about that. Your call.

**Q29.** Is a diet set once per member and reused on every trip, or does it need to differ from trip to trip?

**A.** I haven't thought about that. Your call.

**Q30.** If a trip's date changes or it is cancelled, is there anything about food that someone needs to be told beyond the emails already sent?

**A.** I haven't thought about that. Your call.

**Q31.** Should the shopping list show allergens or warnings next to items, or just item, quantity and unit?

**A.** Just item, quantity and unit, sorted by item, with no names or diets.

**Q32.** Do you expect other diets soon (such as gluten-free, halal or pescatarian), so that organisers should be able to add to the list themselves?

**A.** Yes, diets are data, not code. The club will add pescatarian, so a new diet and its fallback in `diet_fallbacks` must work without calling a programmer.

**Q33.** Should the shopping list track who is buying what or what has already been bought, now or later?

**A.** Yes, now. Each meal has a `shopper`, and when they've been shopping they mark it done, which records the quantities as bought.

**Q34.** Are prices, a food budget or splitting food costs among walkers likely to be wanted later?

**A.** I haven't thought about that. Your call.

**Q35.** Who is "the cook" who sees diet counts and allergy flags and gets allergy mail: a named member per meal or per trip, the same person as the shopper, or someone else, and who appoints them?

**A.** The cook is a named member on each meal, held in the meal's `cook` field. That's separate from the meal's `shopper`, though the same person can hold both. An organiser appoints them, since only organisers change meals.

**Q36.** Who are the "trip contacts" who get allergy and top-up mails: every organiser, or specific people named on each trip (and if so, who names them and what happens if none are named)?

**A.** I haven't thought about that. Your call.

**Q37.** If an eater's diet variant avoids their allergen, should only what they actually get count for flags (our assumption), and should an allergy alone never switch them to another variant?

**A.** Yes. The check uses the variant each eater actually ends up with, so a vegan variant without the allergen clears the flag. The variant is chosen by diet and `diet_fallbacks`, so an allergy flags the meal rather than switching anyone's dish.

**Q38.** Besides the cook, shopper and organisers, should a member with an allergy be told when a meal they're eating clashes with it?

**A.** No. The `meal_allergy` mail goes to the cook and the trip contacts only, naming the meal and the allergen and never the person.

**Q39.** Should the club be able to say which allergy words mean the same thing or fall under a group (e.g. "peanuts" under "nuts") by editing the settings, without a programmer?

**A.** I haven't thought about that. Your call.

**Q40.** How are a meal's cook and shopper set: does an organiser assign them or can members volunteer, and can it be any club member or only someone with a going place?

**A.** An organiser names them in the meal's `cook` and `shopper` fields. It has to be someone with a going place; anyone waiting or unknown is refused, because nobody should be relying on a cook who isn't coming.

**Q41.** When a trip has several shoppers, does marking shopping done cover the whole trip or only that person's meals, and are the shopping list and printed sheet limited the same way?

**A.** I haven't thought about that. Your call.

**Q42.** After shopping is marked done, if a new meal, changed ingredients or a diet change means extra or different food is needed, should it show as `top_up` and send mail, just as a rise in numbers does?

**A.** I haven't thought about that. Your call.

**Q43.** After a top-up has been bought, does the shopper mark shopping done again to add it to `bought`?

**A.** I haven't thought about that. Your call.

**Q44.** If someone marks shopping done by mistake or before buying everything, do they need a way to undo or correct it, and who may do that?

**A.** I haven't thought about that. Your call.

**Q45.** Can members skip or rejoin a meal right up to and during the trip, or is there a cut-off after which the numbers are fixed?

**A.** Even after the meal plan locks, skips and late sign-ups keep changing the headcount, so there's no cut-off from that. Beyond that I haven't thought about it. Your call.

**Q46.** If a member phones to say they'll miss a meal, or can't use the website, should an organiser be able to mark them (and their guest) out of that meal for them?

**A.** I haven't thought about that. Your call.

**Q47.** If a cook or shopper drops out of the trip, is removed from the club or the trip is cancelled, should they lose that access and its mail, and should organisers be told so the job isn't left undone?

**A.** If a cook or shopper stops going, the role is cleared and the trip contacts get exactly one `meal_cook_gone` mail per meal naming it, even if the person held both roles. The person who left isn't mailed. Nobody should be waiting for a cook who left. Removal from the club or a cancelled trip I haven't thought about. Your call.

**Q48.** Once a trip has started, finished or been cancelled, should its meals, headcounts and shopping freeze, with no further mails and later changes to diets, pack sizes or member needs applying only to upcoming trips?

**A.** I haven't thought about that. Your call.

**Q49.** Who will change diets, fallbacks, pack sizes and shopping steps: is editing the settings file (`config.json`) and restarting the server acceptable, or must an organiser be able to do it through the running service?

**A.** Editing the settings and restarting is fine. It's `diet_fallbacks` and `shopping_steps` in config, and the point is only that the club can change them without a programmer touching code.
