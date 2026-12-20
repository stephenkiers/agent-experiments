# Questions put to the client, and the client's answers

**Q1.** Who may add, change and delete meals on a trip: only organisers, also a trip cook or meal planner who isn't an organiser (if there is one, what else may they see and change?), or any member going on the trip?

**A.** Only organisers create, change or remove meals; an ordinary member gets refused. Anyone logged in can read them.

**Q2.** Who may see a member's allergies, diet and notes: all organisers, only the organisers or cook for trips that person is on, or also other members going?

**A.** Diet data is private. Only organisers see who has what, in a `people` list. The cook sees counts only, plain members see none of it, and notes never appear to anyone.

**Q3.** When a meal clashes with the allergy or diet of someone going, what should happen: warn on screen or flag it in the meal list and accept it, or refuse to save the meal or accept the sign-up?

**A.** An allergy is a hard flag on the meal, in `allergy_flags`, but a preference like vegetarian never flags. The check uses whichever variant each eater actually gets.

**Q4.** Who should be told or emailed about a clash: all organisers, one named organiser or cook, the affected member, or some mix?

**A.** The cook and the trip contacts get one `meal_allergy` mail naming the meal and the allergen, never the person.

**Q5.** Should a clash warning also be raised or emailed when it arises after the meal is saved, for example when someone with an allergy signs up, gets a waiting-list place, or changes their diet or allergies?

**A.** Yes. Any new conflict mails once, however it arises. It only mails again if the conflict goes away and then comes back.

**Q6.** Should allergies be picked from a club list of allergens (which organisers could extend) or typed as free text, and if free text, should we match variants (peanut, peanuts, groundnut, nuts) and flag anything we can't match?

**A.** I haven't thought about that. Your call.

**Q7.** If an ingredient has no allergens listed but its name matches someone's allergy (e.g. 'peanut butter'), should it still be flagged, rather than relying on cooks to tag allergens?

**A.** I haven't thought about that. Your call.

**Q8.** If an ingredient has no allergens listed, can we treat it as safe, or should organisers be told it hasn't been checked?

**A.** I haven't thought about that. Your call.

**Q9.** If a member has never filled in their diet or allergies, should they be treated as eating anything, or shown to the organiser as unknown?

**A.** I haven't thought about that. Your call.

**Q10.** Should meat or animal-product dishes be flagged as clashing for vegetarians and vegans, and if so, may organisers mark this on each ingredient, or should we guess from its name?

**A.** No. Preferences like vegetarian or vegan never flag; only allergies do.

**Q11.** When a meal doesn't suit someone, should the organiser plan an alternative dish or substitute ingredient for just those people, change the meal for everyone, or is one shared meal with a warning enough?

**A.** The organiser plans a variant of the dish per diet, in a `variants` field. Diets are data, and `diet_fallbacks` says what a diet may eat when its own variant is missing. A vegetarian may eat the vegan one, but never the other way round. Anyone with no variant and no fallback eats the main ingredients.

**Q12.** For people whose diet or allergies clash with a meal, should the shopping list still count them in full, or leave them out and split quantities between the main dish and any alternative or substitute?

**A.** I haven't thought about that. Your call.

**Q13.** Should a headcount and shopping list cover only people with a confirmed place, updating automatically as people drop out or are offered places, or also include the waiting list or a spare margin?

**A.** Only the seats of going bookings, members plus their guests, not the waiting list. It follows drop-outs and promotions automatically.

**Q14.** Do organisers, leaders, guests or drivers who go without signing up through the app need to be fed, and should you be able to add extra portions by hand?

**A.** Guests on a going booking count in the headcount. Beyond that, I haven't thought about it. Your call.

**Q15.** Is everyone on a trip assumed to eat every meal, or should members or organisers be able to mark who skips particular meals (arriving late, leaving early, bringing their own food), now or later?

**A.** Yes, a going member can mark themselves out of one meal with `POST /trips/{id}/meals/{mid}/attendance {"eating": false}`, and their guest follows. It can be repeated harmlessly and undone. Someone not going is refused. People miss a lunch for a pub or a hill.

**Q16.** Should organisers see, for each trip, a named list of each person's diet and allergies (including who hasn't filled them in), or only counts, with names at most where there's a clash?

**A.** Organisers see the named list, `people`, showing who has what. Everyone else gets counts at most.

**Q17.** Should members' free-text diet notes (which may contain medical details, e.g. 'carries an EpiPen') be visible to anyone besides the writer, and if so to whom and only for trips they are on?

**A.** No, notes never appear to anyone else. It's medical detail among 200 members.

**Q18.** Should emails ever name a person alongside their allergy, or only say there is a clash and leave the details to be looked up after logging in?

**A.** Never name the person. Just the meal and the allergen.

**Q19.** If numbers, meals or allergy information change after shopping is likely done (say within 48 hours of the start, such as a late waiting-list promotion), who should be told, and how urgently?

**A.** Once the shopper has marked shopping done, a drop in numbers never shrinks what's recorded as bought, because you can't unbuy rice. An increase shows a `top_up` and mails the shopper once per increase, or the trip contacts if there's no shopper. A drop-out clears the top-up without any mail.

**Q20.** Should the service warn you if a vegetarian, vegan or allergic person has nothing suitable to eat at a particular meal?

**A.** I haven't thought about that. Your call.

**Q21.** May organisers view, enter or correct a member's diet and allergies on their behalf, for example for someone who doesn't use the app, or can only the member change them?

**A.** I haven't thought about that. Your call.

**Q22.** Can ordinary members see a trip's meal plan and shopping list, and if so only for trips they are going on (including or excluding the waiting list)?

**A.** Anyone logged in can read the meal plan. The shopping list is only for an organiser or a shopper of a meal on that trip.

**Q23.** Should members be asked by email to fill in or confirm their diet for a trip with meals, and if so when: on signing up, some days before the trip, or both?

**A.** I haven't thought about that. Your call.

**Q24.** Should the shopping list or a food summary (who eats what, allergies) be emailed before each trip, and if so to whom and how many days ahead?

**A.** I haven't thought about that. Your call.

**Q25.** Should the existing trip reminder also tell members what meals are planned and what allergies we have recorded for them, so they can correct it?

**A.** I haven't thought about that. Your call.

**Q26.** Should an organiser lose sight of a person's diet information once that person drops out, is removed from the trip's places, or the trip is over?

**A.** I haven't thought about that. Your call.

**Q27.** When a member is removed from the club, should their diet, allergies and notes be deleted straight away?

**A.** I haven't thought about that. Your call.

**Q28.** Should diet information be kept until the member changes it, or be deleted or re-confirmed after a period of not going on trips?

**A.** I haven't thought about that. Your call.

**Q29.** Do organisers need to reuse meals from earlier trips, for example by copying a meal or a whole trip menu, or is typing them in each time fine?

**A.** I haven't thought about that. Your call.

**Q30.** Should the shopping list give exact totals, or practical amounts such as kilograms and litres, rounded up to whole items?

**A.** Practical amounts. Each line is added up first, then rounded up once to pack steps set in `shopping_steps`, by default 50 g, 50 ml and 1 for items, because packs come in sizes and sizes change.

**Q31.** Should meals be tied to a particular day or time on the trip, so they list in order?

**A.** I haven't thought about that. Your call.

**Q32.** Which trips need food planning: should an organiser switch it on per trip, or is adding a meal to a trip enough?

**A.** I haven't thought about that. Your call.

**Q33.** Once a trip has started or passed, should its meals, headcount and shopping list be frozen as they were?

**A.** The plan locks earlier than that, from `meal_lock_hours` before the start (default 48), because the shopping is done by then. Nobody can add, change or remove meals or ingredients after that point. Headcount and skips keep following sign-ups.

**Q34.** If a trip is cancelled, should anyone be told anything about food already planned or bought?

**A.** I haven't thought about that. Your call.

**Q35.** Should the list of diet types be fixed for everyone, or should organisers be able to add new ones without a developer?

**A.** Organisers should be able to add new ones. Diets are data, not code, with fallbacks set in `diet_fallbacks`, because the club will add pescatarian.

**Q36.** Which food-related changes do you expect in the next year or so, such as more diet types (gluten-free, halal), more units or more meal kinds?

**A.** More diet types, pescatarian first, so diets have to be data the club can change without a programmer. Ask me about specifics.

**Q37.** Guests count in the headcount but have no login and aren't in the sign-up contract we have: how should each guest's diet and allergies be recorded (by the host, by an organiser, or not at all), and if nothing is recorded, should we assume they eat like their host or eat anything?

**A.** I haven't thought about that. Your call.

**Q38.** If a new allergy clash appears after meals have locked (for example a late promotion or a newly declared allergy), may organisers still change that meal's ingredients or add a variant to make it safe, or must it be handled outside the app?

**A.** No. Once the lock starts, nobody can change meals or ingredients, organisers included. They get a plain 409 sentence, so a late clash has to be handled outside the app. The shopping is done by then.

**Q39.** Might one person need two diets at once, such as vegetarian and gluten-free, either now or in the next year or so?

**A.** I haven't thought about that. Your call.

**Q40.** Is each diet variant a complete replacement ingredient list for the dish, or only the swaps and additions on top of the main ingredients?

**A.** Each entry in `variants` is that diet's own ingredient list for the dish. Anyone without a variant, and without a fallback, eats the main ingredients.

**Q41.** Who are the cook, shopper and "trip contacts"? Is each set per meal or per trip, do organisers assign them or can members volunteer, can it be any member (even someone not going), and can it change right up to the trip?

**A.** Cook and shopper are set per meal, in the meal's `cook` and `shopper` fields, and an organiser names them. They must be going members; anyone waiting or unknown gets refused. An organiser can still name them even after the meal plan locks. As for trip contacts, I haven't thought about that here. Your call.

**Q42.** Allergy flags can reveal that someone on the trip has a particular allergy: should they be visible to every logged-in member, or only to organisers and that meal's or trip's cook and contacts?

**A.** Only organisers and the cook see `allergy_flags`, and only as counts. Plain members don't see them at all, because it's medical detail among 200 members.

**Q43.** What may a cook, shopper or trip contact who isn't an organiser see or do for their own trip: edit meals, see counts per variant and exact counts per allergy (even if a count of 1 could identify someone), or see names so they know whom to help in an allergic reaction?

**A.** They can't edit meals; that's for organisers only. The cook sees the diet counts and the `allergy_flags` counts but never names. Only organisers see who has what.

**Q44.** If there is no cook or trip contact, or that person drops out, is waiting-listed or leaves the club, should their extra access and mails stop automatically, and who gets the allergy and top-up mails instead (all organisers?)?

**A.** When a cook or shopper stops going, the role is cleared automatically. The trip contacts get exactly one `meal_cook_gone` mail for that meal naming it, even if the person held both roles. The person who left isn't mailed. Nobody should be waiting for a cook who left.

**Q45.** Should a member with an allergy see on the meal plan, or be emailed, that a particular meal clashes with their own allergy, so they can bring their own food?

**A.** I haven't thought about that. Your call.

**Q46.** How is shopping marked as done: once for the whole trip or meal by meal, who can do it (including organisers), and can a mistaken tick be undone?

**A.** It's marked once for the trip with `POST /trips/{id}/shopping/done`, by the shopper or an organiser, and it records the quantities as bought. Whether a mistaken tick can be undone, I haven't thought about. Your call.

**Q47.** Some members may phone rather than use the app: should an organiser be able to mark them (and their guest) out of a meal on their behalf?

**A.** I haven't thought about that. Your call.

**Q48.** If a meal or ingredient changes before the lock but after shopping is done, so that a new item is needed or a bought one isn't, is showing the new item as a top-up and emailing the shopper enough?

**A.** I haven't thought about that. Your call.

**Q49.** Do pack sizes need to differ by ingredient (say rice in 500 g bags but spice in 50 g jars), or is one step per unit enough?

**A.** One step per unit is enough, set in `shopping_steps`.

**Q50.** When the club adds a diet such as pescatarian, is it enough for someone to edit the settings file and restart the service, or must organisers be able to do it within the app?

**A.** Editing the settings and restarting is fine. Diets live in config, with `diet_fallbacks`, so the club can add pescatarian without a programmer.

**Q51.** Is one club-wide lock time and set of pack steps enough, or will some trips, such as longer expeditions, need their own?

**A.** Club-wide is enough for me, with `meal_lock_hours` and `shopping_steps` set once for the club.
