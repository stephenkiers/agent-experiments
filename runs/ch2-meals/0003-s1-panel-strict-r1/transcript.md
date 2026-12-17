# Questions put to the client, and the client's answers

**Q1.** When a meal contains something that clashes with the allergy or diet of someone going (an allergen, or food a vegetarian or vegan can't eat), should the app refuse to save it, or save it and warn, naming who is affected?

**A.** Save it and flag it, don't refuse. An allergy is a hard flag in `allergy_flags`, giving counts and never names, while a preference like vegetarian never flags at all. A new clash mails the cook and the trip contacts once with a `meal_allergy` mail that names the meal and the allergen but never the person.

**Q2.** Who may see members' names alongside their diets, allergies and notes: only organisers, or also a non-organiser who is cooking or leading (and if so, how are they chosen) or others on the same trip?

**A.** Only organisers see who has what, in a `people` list. A cook sees diet counts and allergy counts but no names, and other members see none of it. Notes never appear to anyone.

**Q3.** Are allergies chosen from a fixed list (such as the common food allergens) or typed freely, so that 'nuts', 'peanut' and 'Peanuts', or 'dairy' and 'milk', need matching? Should anything that doesn't match exactly be flagged for an organiser to check by eye?

**A.** I haven't thought about that. Your call.

**Q4.** How should we know an ingredient is unsuitable for vegetarians or vegans: should organisers mark each one (meat, fish, dairy, egg), or would they rather check by eye? If they mark them, should unmarked ingredients be assumed safe or flagged as unchecked?

**A.** Diets aren't marked ingredient by ingredient. A meal carries a variant of the dish for each diet in `variants`, and a vegetarian may eat the vegan variant via `diet_fallbacks` but never the other way round. Preferences never flag, so there's no 'unchecked' state to worry about.

**Q5.** If an ingredient has no allergens listed, should we also match the allergy word against the ingredient's name (for example 'peanut butter')?

**A.** I haven't thought about that. Your call.

**Q6.** For someone who can't eat a dish, is a warning enough (with the organiser sorting it out by hand), or should organisers be able to plan a separate alternative dish or substitute ingredients for them?

**A.** Organisers should be able to plan an alternative. A meal has `variants`, a list of ingredients per diet, and anyone whose diet has no variant and no fallback eats the main ingredients.

**Q7.** Should the shopping list leave affected people's portions out of the clashing dish or ingredient, or keep buying for everyone until the organiser changes the meal?

**A.** I haven't thought about that. Your call.

**Q8.** Who is a meal for by default: everyone with a confirmed place (not the waiting list, and organisers only if signed up), with numbers updating automatically as people join or drop out?

**A.** Yes. Headcount is the seats of going bookings, members plus their guests, never the waiting list, and it follows drop-outs and promotions automatically.

**Q9.** Do organisers or leaders without a place, or non-members such as guests, drivers or hired leaders, ever need to be counted and have dietary needs recorded? If so, how would we know they are coming?

**A.** Guests on a member's booking count as seats in the headcount. Beyond that I haven't thought about it. Your call.

**Q10.** When there is a clash, who should be told (organisers, the affected member, or both), should it be by email as well as on screen, and which organisers should receive it?

**A.** The cook and the trip contacts get one `meal_allergy` email naming the meal and the allergen. The affected person isn't named, and isn't the one mailed.

**Q11.** Should a clash that arises later (a late sign-up, a changed diet or allergy, or an edited meal) email the organisers straight away, and are the triggers likely to change?

**A.** Yes, any new clash mails straight away, once. It only mails again if the clash goes away and then comes back.

**Q12.** May emails name the person and their allergy, or should they only say there is a clash and leave organisers to log in for the details?

**A.** Never the person. The mail names the meal and the allergen only.

**Q13.** Do free-text diet notes need to reach organisers (for example in an email or trip summary) because they may describe things the app can't check, such as coeliac disease or an intolerance? Or, as they might hold medical details, should only the member who wrote them see them?

**A.** Notes stay with the member. They never appear in any view, mail or summary, and `GET /diet` only ever shows a member their own.

**Q14.** Are there food needs beyond none, vegetarian, vegan and allergies that organisers must act on (such as pescatarian, halal or gluten-free)? Are notes enough for these, or should organisers be able to add diet types?

**A.** Diets are data, not code, because we'll want pescatarian before long. The committee adds them through config, `diet_fallbacks`, without a programmer.

**Q15.** Who may create, change and delete meals and see the shopping list: only organisers, or also a cook, food helper or volunteer in charge of food, or any member going on the trip?

**A.** Only organisers create, change or delete meals. The shopping list is for an organiser or the shopper of a meal on that trip, and anyone else gets refused.

**Q16.** Should organisers see allergy details only for people with a place on a trip they are planning, or for every club member at any time?

**A.** I haven't thought about that. Your call.

**Q17.** Should organisers get a per-trip summary in the app of who is coming, with each person's diet, allergies and notes by name?

**A.** Yes, organisers see a `people` list with each person's name, diet and allergies. Notes never appear in it.

**Q18.** Should members who have never filled in their diet be shown to organisers as unknown, separately from those who answered 'none', rather than treated as eating anything?

**A.** I haven't thought about that. Your call.

**Q19.** When should members be asked to check or fill in their dietary needs: when they sign up for a trip with meals, in a reminder before the trip, or not at all?

**A.** I haven't thought about that. Your call.

**Q20.** Should organisers be able to enter or correct a member's diet and allergies for them, for example after a phone call or for members who don't use the website?

**A.** I haven't thought about that. Your call.

**Q21.** Should members be told, when entering their details, who will be able to see them? Is there anything you have already promised members about this?

**A.** I haven't thought about that. Your call.

**Q22.** Should diet and allergy details be kept after a trip and after someone leaves the club, or deleted when they leave or are removed?

**A.** I haven't thought about that. Your call.

**Q23.** Which trips need meals: should organisers be able to add them to any trip, with trips that have none showing nothing about food?

**A.** I haven't thought about that. Your call.

**Q24.** Do people miss particular meals (arriving late, leaving early, joining for only some days, bringing their own)? If so, should members opt out themselves or should organisers set who eats each meal?

**A.** Yes, people miss a lunch for the pub or a hill, so members opt themselves out of one meal with `POST /trips/{id}/meals/{mid}/attendance {"eating": false}`. Their guest follows them, and they can repeat it or undo it. Someone who isn't going is refused.

**Q25.** May members see a trip's menu, including what each meal contains, and the shopping list? If so, is that any logged-in member or only those going, and does it include the waiting list?

**A.** Any logged-in member can read the menu: name, kind, cook, headcount, ingredients and their own `eating` flag, with no diet detail. The shopping list is only for organisers and shoppers.

**Q26.** Is there a point before a trip when the food is bought, after which organisers should be emailed about changes in numbers, diets or meals because their shopping list is out of date? How long before the trip is that?

**A.** The point is when the shopper, or an organiser, marks shopping done with `POST /trips/{id}/shopping/done`. After that the bought record never shrinks. A rise in numbers shows a `top_up` and mails the shopper once with `meal_topup`, or the trip contacts if there's no shopper, because you can't unbuy rice.

**Q27.** Should organisers be emailed the shopping list and food and allergy summary automatically before a trip, and if so how many days ahead?

**A.** I haven't thought about that. Your call.

**Q28.** Should allergy information stay until the member changes it, or be cleared or re-confirmed after a time (such as yearly) or before each trip?

**A.** I haven't thought about that. Your call.

**Q29.** Do organisers want to reuse meals or whole menus from earlier trips by copying them, rather than typing them in again?

**A.** I haven't thought about that. Your call.

**Q30.** Should the shopping list show exact totals in g, ml and each, or use larger or other units (kg, packs, tins), round up to pack sizes, or add a spare margin?

**A.** Add each line up first, then round up once to the pack step set in `shopping_steps`, which defaults to 50 g, 50 ml and 1 each. Packs change, so it's config.

**Q31.** Will longer trips need meals tied to particular days or times, or is a name and a kind enough?

**A.** I haven't thought about that. Your call.

**Q32.** What kinds of meal do you expect (breakfast, lunch, dinner, snack), and should organisers be able to add new ones freely?

**A.** Breakfast, lunch, dinner and snack by default. The committee changes them in config, `meal_kinds`, not organisers on the fly, and a bad value should stop the server with a plain message.

**Q33.** Does the shopping list need to be shared between several shoppers, ticked off as items are bought, or adjusted for what is already in the club cupboard?

**A.** I haven't thought about that. Your call.

**Q34.** Do you already have food or diet information (a spreadsheet or old sign-up forms) that needs importing?

**A.** I haven't thought about that. Your call.

**Q35.** Might food costs need to be estimated or split between the people going?

**A.** I haven't thought about that. Your call.

**Q36.** How should an organiser plan a safe alternative for someone with an allergy when variants are per diet, for example a nut-free dish for a person whose diet is "none"?

**A.** I haven't thought about that. Your call.

**Q37.** How are a meal's cook and shopper chosen (named by an organiser or volunteering), who may change them, can they be any club member or only someone with a going place on the trip, is it one shopper per meal, and what field names or endpoints do you expect?

**A.** An organiser names them on the meal in `cook` and `shopper`, which hold member ids, and only organisers change them. That means one cook and one shopper per meal. Each must have a going place on the trip, and anyone waiting or unknown gets refused, because nobody should be waiting for a cook who isn't coming.

**Q38.** Who are a trip's "contacts" for allergy and top-up mails, how and by whom are they set (and with what field names or endpoints), must they be going on the trip, and who gets the mail if there are none (all organisers, for instance)?

**A.** I haven't thought about that. Your call.

**Q39.** How should a member add a guest to a booking, does each guest take up a trip place, and can the member or an organiser record the guest's diet and allergies so they are counted and flagged (if not, should we assume the member's diet and no allergies)?

**A.** I haven't thought about that. Your call.

**Q40.** Is ignoring capitals and plurals enough when matching allergy words, or should the committee be able to add synonyms in config (e.g. "milk" also meaning "dairy")?

**A.** I haven't thought about that. Your call.

**Q41.** After shopping is marked done, should a change that needs new or different food without more people (a new or edited meal, or a changed variant or diet) also show a `top_up` and mail the shopper, or only a rise in numbers?

**A.** I haven't thought about that. Your call.

**Q42.** Can the shopper or an organiser undo "shopping done" if it was pressed by mistake, or mark it done again once a top-up is bought, and should a further rise in need (before or after that purchase) send another `meal_topup` mail?

**A.** I haven't thought about undoing it or marking it done again, so that's your call. On further rises: each increase gets its own single `meal_topup` mail.

**Q43.** If a cook or shopper drops out, is replaced or removed from the club, or the trip is over or cancelled, should their job and access to diet counts and shopping lists end (with mails going to the trip contacts instead), and should organisers' named list of diets and allergies also disappear after a set time?

**A.** When a cook or shopper stops going, their role is cleared. The trip contacts then get exactly one `meal_cook_gone` mail naming the meal, even if that person held both jobs, and the leaver isn't mailed. I haven't thought about the other cases. Your call.

**Q44.** On a small trip, a count such as "1 peanut allergy" can identify the person; is it still fine for the cook to see counts and get the allergen email however few people are going?

**A.** Yes. The cook sees counts in `allergy_flags`, never names, and gets the allergen mail however small the trip. Not making someone ill comes first.

**Q45.** May ordinary members see each ingredient's listed allergens in the menu, as food labelling they can check for themselves, while still seeing nothing about anyone else's allergies?

**A.** I haven't thought about that. Your call.

**Q46.** Should an organiser be able to opt someone out of a single meal for them, for example a member who phones rather than logs in?

**A.** I haven't thought about that. Your call.

**Q47.** Once a trip has started or been cancelled, should food mails stop and meals, attendance and shopping be locked against changes?

**A.** The meal plan is already locked from `meal_lock_hours` before the start, so nobody can add, change or remove meals or ingredients after that. Beyond that I haven't thought about it. Your call.

**Q48.** If the committee removes or renames a diet or meal kind that members or saved meals still use, should the server refuse to start with a plain message, or start and treat those entries in some safe default way (e.g. as eating the main ingredients)?

**A.** I haven't thought about that. Your call.

**Q49.** What exact shape should `diet_fallbacks`, `meal_kinds` and `shopping_steps` take in `config.json`? An example of each would help, including how a new diet such as pescatarian and its fallbacks are written.

**A.** `diet_fallbacks` maps a diet to the diet whose variant it may eat, or null for none. The default is {"vegetarian": "vegan", "vegan": null}, so pescatarian would just be another entry, such as "pescatarian": "vegetarian". `meal_kinds` is a list, by default ["breakfast", "lunch", "dinner", "snack"]. `shopping_steps` maps unit to step, by default {"g": 50, "ml": 50, "each": 1}, and you can override just some of them, like {"g": 100}.

**Q50.** Are units other than `g`, `ml` and `each`, or item-specific pack sizes (e.g. rice in 500 g bags), likely to be needed, or is one rounding step per unit enough?

**A.** One rounding step per unit, set in `shopping_steps`, is what I've asked for. I haven't thought about other units or item-specific packs. Your call.
