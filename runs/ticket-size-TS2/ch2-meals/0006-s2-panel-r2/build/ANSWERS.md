# Questions put to the client, and the client's answers

**Q1.** Who may see each member's diet, allergies and notes: all organisers, only the organisers or leader of a trip that member is going on, or also a cook or others? (Suggestion: organisers see only the people going on their trip, and members see only their own.)

**A.** Only organisers see who has what diet and allergy (the `people` list). A cook sees counts only, and every other member sees just their own diet through `GET /diet`. Notes are never shown to anyone, because this is medical detail among 200 members.

**Q2.** When a meal contains something an attendee is allergic to, should the app refuse to save it, save it and warn the organiser, or just list who is affected?

**A.** Save it, but flag it hard. The meal carries `allergy_flags` with counts, and the cook and trip contacts get one `meal_allergy` mail that names the meal and the allergen but never the person. Safety comes first, and so does the person's privacy.

**Q3.** Allergies typed freely may not match ('peanut', 'peanuts', 'nuts'; 'dairy', 'milk'). Should members pick from a fixed list (which organisers could extend), or should the app match free words loosely and have organisers check anything unmatched?

**A.** I haven't thought about that. Your call.

**Q4.** Should a meal's headcount be just the people with a confirmed place (updating as people sign up or drop out), or also include those on the waiting list or holding an unanswered offer?

**A.** Only confirmed places count, meaning the seats of going bookings, guests included. The waiting list doesn't count, and the headcount should follow as people drop out and others get promoted.

**Q5.** Does everyone on a trip eat every meal, or must the app record who skips or joins particular meals (opting out, arriving late, leaving early, bringing their own)?

**A.** Yes, a member who is going can mark themselves out of one meal, and their guest follows them. It's `POST /trips/{id}/meals/{mid}/attendance {"eating": false}`, it can be repeated harmlessly or undone, and someone not going is refused. People miss a lunch for a pub or a hill.

**Q6.** Are there extra mouths who aren't signed up (organisers, leaders, guests, helpers) or extra portions needed, so that headcounts must be adjustable by trip or meal?

**A.** I haven't thought about that. Your call.

**Q7.** Who may add, change and delete meals and plan the food: any organiser, only certain organisers, or also a nominated non-organiser such as a volunteer cook?

**A.** Only organisers create, change or remove meals, and anyone else gets refused. Any logged-in member can read them.

**Q8.** Should the clash check run again, and organisers be emailed straight away, when someone with a clashing allergy gets a place or records a new allergy or diet after meals are planned?

**A.** Yes. Any new conflict mails the cook and trip contacts once (`meal_allergy`), naming the meal and the allergen, never the person. It only mails again if the conflict goes away and comes back.

**Q9.** Which food-related emails do you want, and who should receive an allergy clash warning: the organisers, the affected member, or both?

**A.** The one that matters most is the allergy warning, `meal_allergy`. It goes to the cook and the trip contacts, names the meal and allergen, and never names the member. Ask me about specifics.

**Q10.** If an ingredient has no allergens listed, can it be treated as safe, or should organisers be reminded to check labels?

**A.** I haven't thought about that. Your call.

**Q11.** Should an ingredient's name also be checked for allergies (e.g. 'peanut butter' with no allergen listed), with a warning to the organiser?

**A.** I haven't thought about that. Your call.

**Q12.** Should meals that don't suit a vegetarian or vegan attendee be flagged, and if so may ingredients be marked as meat, dairy or other animal products so the app can tell?

**A.** No, a preference like vegetarian never flags. Only allergies flag hard.

**Q13.** If a meal doesn't suit someone, should you be able to plan a substitute ingredient or dish just for them, with the shopping list split to match? Without a substitute, should it still buy the full quantity for everyone?

**A.** Yes, a meal can have `variants` per diet, and the shopping follows what each person actually eats. If someone's diet has no variant, `diet_fallbacks` lets them eat another one: a vegetarian can eat the vegan variant, but a vegan never eats the vegetarian one. With no variant and no fallback, they eat the main ingredients, so they're counted there.

**Q14.** If a member has never filled in their diet, should organisers see them as 'not told us', distinct from 'no restrictions'?

**A.** I haven't thought about that. Your call.

**Q15.** Should members who haven't recorded their diet be asked or emailed to do so when they sign up or get a place on a trip with meals?

**A.** I haven't thought about that. Your call.

**Q16.** Should organisers be able to enter or correct diet and allergies for a member (e.g. one who phones or rarely uses the app), and if so should the member be told?

**A.** I haven't thought about that. Your call.

**Q17.** Should organisers see, for each trip with meals, a named list of who is coming with their diet, allergies and notes?

**A.** Yes, organisers see `people` with each person's `member_id`, `name`, `diet` and `allergies`. Notes are never in it, though.

**Q18.** Who may view a trip's meal plan, ingredients, allergens and shopping list: any member, only people going on that trip, or only organisers?

**A.** Any logged-in member can read the meal plan, but the diet detail is limited as I said. The shopping list is only for organisers or a shopper of a meal on that trip, and everyone else gets refused.

**Q19.** If people sign up, drop out or get a place after the shopping list is sent or the food bought, should organisers be told? Is there a shopping cut-off, from and until how close to the trip, and does it vary by trip?

**A.** Once the shopper marks shopping done (`POST /trips/{id}/shopping/done`), what was bought is recorded and never shrinks, because you can't unbuy rice. A later increase shows a `top_up` and mails the shopper once per increase (`meal_topup`), or the trip contacts if there's no shopper. A drop-out just clears the top-up with no mail. Separately, the meal plan locks `meal_lock_hours` (48 by default) before the start, and that's one club setting, not per trip.

**Q20.** Should the shopping list show exact totals, or round up (whole items, pack sizes) or add a spare margin for late joiners and hungry walkers?

**A.** Round up. Add each line up first, then round it once per unit to pack sizes from `shopping_steps` (by default g 50, ml 50, each 1). I haven't thought about a spare margin, so that's your call.

**Q21.** When must the shopping list be final, and should it be emailed to organisers automatically a set time before the trip (how long before?) or only viewed on request?

**A.** The meal plan is locked from `meal_lock_hours` before the start, 48 by default, because the shopping is done by then. I haven't thought about emailing the list automatically. Your call.

**Q22.** Are any members under 18, and if so should a parent or guardian enter and see their dietary information?

**A.** I haven't thought about that. Your call.

**Q23.** Should people be told at the point of entry who can see their diet and allergy information, and must they agree before it is stored?

**A.** I haven't thought about that. Your call.

**Q24.** Should free-text diet notes, which may hold medical details, be visible to organisers or only to the member who wrote them?

**A.** Neither, in the views: notes never appear anywhere, not even to organisers. Only the member sees them, through their own `GET /diet`.

**Q25.** May other people on a trip, such as a cooking team, see others' allergies, and if so with names or only as anonymous totals?

**A.** The cook sees counts only, as anonymous totals, never names. Only organisers see who has what.

**Q26.** May emails name a person together with their allergy, or should they only report a clash and require logging in for details?

**A.** Emails never name the person. They name the meal and the allergen only.

**Q27.** Should organisers see dietary details for waiting-list people in advance, and should they lose access once a trip is over or cancelled or the person drops out?

**A.** I haven't thought about that. Your call.

**Q28.** When a member is removed from the club, should their diet, allergies and notes be deleted straight away?

**A.** I haven't thought about that. Your call.

**Q29.** How long should diet and allergy details be kept: until the member changes or removes them, or deleted after a period without trips?

**A.** I haven't thought about that. Your call.

**Q30.** Should members be emailed to confirm their diet and allergies are still right before each trip with meals, and if so how long before?

**A.** I haven't thought about that. Your call.

**Q31.** Should meals have a day, date or time so that a multi-day trip's menu is shown in order?

**A.** I haven't thought about that. Your call.

**Q32.** Which trips need meal planning: should an organiser switch it on per trip, or is a trip 'catered' once it has at least one meal?

**A.** I haven't thought about that. Your call.

**Q33.** Do you expect other diets beyond none, vegetarian and vegan (e.g. gluten-free, halal, dairy-free), and should organisers be able to add them?

**A.** Yes, we'll add pescatarian for one, so diets must be data, not code. They're set in config through `diet_fallbacks`, so adding one needs no programmer, and an unknown diet is refused.

**Q34.** Should the shopping list combine the same item and unit across all a trip's meals into one line, rather than listing it meal by meal?

**A.** Yes, the same item in the same unit is one line with the quantities added, ignoring case and spaces in the name. Different units stay as separate lines.

**Q35.** Is a plain shopping list enough, or do you need (now or later) to tick off purchases, assign who buys and carries items, or track cost?

**A.** Each meal can have a `shopper`, and the shopper or an organiser marks the shopping done, which records what was bought. I haven't thought about tracking cost, so that's your call.

**Q36.** Will you want to reuse meals or copy a whole menu from an earlier trip (a recipe collection), now or later?

**A.** I haven't thought about that. Your call.

**Q37.** When a trip is cancelled or its date changes, should anyone be told about the food, such as whoever is shopping?

**A.** I haven't thought about that. Your call.

**Q38.** Should meals be locked once a trip has started, or stay editable for corrections?

**A.** Locked, and earlier than the start: from `meal_lock_hours` before (48 by default), nobody can change meals or ingredients. An organiser can still name a cook or shopper, though.

**Q39.** Do you need units beyond g, ml and each (e.g. kg, packets, tins)?

**A.** I haven't thought about that. Your call.

**Q40.** Are breakfast, lunch, dinner and snack enough as meal kinds, or should the kind be any word?

**A.** Those four are the default, but the club sets its own list in config as `meal_kinds`. A bad value should stop the server with a plain message.

**Q41.** Who exactly are a trip's "trip contacts" (an existing role, a named leader, all organisers or someone else; can they be non-organisers), how are they set, and who should get the allergy warning if a trip has no contact and no cook?

**A.** I haven't thought about that. Your call.

**Q42.** How should a guest's diet and allergies be handled: recorded by the member bringing them (shown to organisers under that member's name) or by an organiser, assumed to match the member's, or treated as none?

**A.** I haven't thought about that. Your call.

**Q43.** Should an allergy be flagged only if the allergen is in what that person would actually eat (their variant or fallback, and only for meals they haven't opted out of)?

**A.** Yes. The check uses what each eater actually gets, their variant or fallback, so a vegan variant can clear a flag. Someone who has opted out of that meal doesn't count, and if they opt back in it counts again.

**Q44.** Should a meal variant replace the whole ingredient list for that diet, or only swap or remove particular ingredients from the main one?

**A.** A variant is the whole ingredient list for that diet, so `variants` maps each diet to its own list of ingredients. Anyone without a variant or fallback eats the main ingredients.

**Q45.** Who should see each meal's allergy flags and diet counts (all logged-in members, or only organisers and that meal's cook, since "1 peanut allergy" can identify someone), where should the cook see them, and should they cover just that meal's eaters, including the number with each allergy?

**A.** Only organisers and the meal's cook see the diet counts in `diets` and the `allergy_flags`, which give the number of people with each allergen and never names. Plain members see none of it, because this is medical detail among 200 members. I haven't thought about where in the app the cook sees them, so that's your call.

**Q46.** Until when may members opt out of or back into a meal: up to the meal plan lock, until shopping is marked done, right up to the trip, or even once it has started?

**A.** Opting out and back in still works after the meal plan locks, and the headcount keeps following. Beyond that, I haven't thought about it. Your call.

**Q47.** After the plan locks, a late sign-up or new allergy can create a clash. May organisers still change a meal to make it safe, or do they just get the warning and sort it out in person?

**A.** No. Once the plan locks, nobody can change meals or ingredients, organisers included, because the shopping is done by then. They get the warning and sort it out in person.

**Q48.** Is shopping marked done once for the whole trip or by each meal's shopper for their own meals? If it's for the whole trip, can any shopper mark it, and who then gets the top-up mail?

**A.** It's once for the whole trip, with `POST /trips/{id}/shopping/done`, done by a shopper or an organiser, because you can't unbuy what's bought. I haven't thought about which shopper gets the top-up mail when there are several. Your call.

**Q49.** Can any club member be named cook or shopper, even someone without a place on the trip, and should their access to counts and the shopping list end when the trip is over?

**A.** No. A cook or shopper must be a member who is going on the trip, and anyone else is refused. I haven't thought about access ending after the trip. Your call.

**Q50.** Might a meal or trip need more than one cook or shopper, for example two people splitting the shopping?

**A.** I haven't thought about that. Your call.

**Q51.** If a cook or trip contact is named or changed after an allergy warning or shopping top-up has been mailed, should the newcomer be sent the outstanding warnings?

**A.** I haven't thought about that. Your call.

**Q52.** If shopping is marked done by mistake, too early or with only part of the list bought, can the shopper or an organiser undo it, or does marking it again simply record the new total?

**A.** I haven't thought about that. Your call.

**Q53.** Apart from the allergy warning and top-up, do you want any other food mail, such as telling someone they've been named cook or shopper (and what to do), or sending the shopper the list? (Suggestion: tell them when they're named, nothing else.)

**A.** I haven't thought about a mail for being named cook or shopper, or for sending the list. Your call.

**Q54.** For members who ring up rather than use the app, may an organiser opt them out of (or back into) a meal on their behalf?

**A.** I haven't thought about that. Your call.

**Q55.** If a diet is later removed or renamed in the config while members or meal variants still use it, should the app refuse to start with a plain message, or carry on and treat those members as having no diet (eating the main ingredients)?

**A.** I haven't thought about that. Your call.
