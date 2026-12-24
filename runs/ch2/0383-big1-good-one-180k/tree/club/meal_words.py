"""Built-in wording for the meal mails and the printed shopping sheet.

A text file in `templates/` with the same name as the kind replaces each of these, the same way it
does for the club's other mail.
"""

from __future__ import annotations

ALLERGY = "meal_allergy"
COOK_GONE = "meal_cook_gone"
TOP_UP = "meal_topup"
SHEET = "sheet"
COOK_BRIEF = "meal_cook"
MOVED = "meal_moved"

MEAL_KINDS = (ALLERGY, COOK_GONE, TOP_UP, SHEET, COOK_BRIEF, MOVED)

BUILT_IN = {
    ALLERGY: ("Allergy to check on $meal_name for $trip_title",
              "Hello $name,\n\nSomeone going on $trip_title has an allergy to $allergen, and $meal_name "
              "has it in what they would eat. Please check the plan.\n\n$signed\n"),
    COOK_GONE: ("$meal_name on $trip_title has no $role",
                "Hello $name,\n\nThe $role for $meal_name on $trip_title is no longer going, so the meal "
                "has no $role now. Please name someone else.\n\n$signed\n"),
    TOP_UP: ("More to buy for $trip_title",
             "Hello $name,\n\nMore people are going on $trip_title since the shopping was done. "
             "Still to buy:\n\n$items\n\n$signed\n"),
    COOK_BRIEF: ("$meal_name on $trip_title: what to cook for",
                 "Hello $name,\n\nYou are cooking $meal_name on $trip_title.\n\nEating: $eating\n$diets\n"
                 "Allergies: $allergies\n\n$signed\n"),
    MOVED: ("$meal_name on $trip_title has moved to $new_date",
            "Hello $name,\n\n$meal_name on $trip_title has moved to $new_date.\n$again\n$signed\n"),
    SHEET: ("Shopping for $trip_title", "$trip_title\nGoing: $going\n\n$lines\n"),
}
