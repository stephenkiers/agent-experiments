"""Built-in wording for the meal mails and the printed shopping sheet.

A text file in `templates/` with the same name as the kind replaces each of these, the same way it
does for the club's other mail.
"""

from __future__ import annotations

ALLERGY = "meal_allergy"
COOK_GONE = "meal_cook_gone"
TOP_UP = "meal_topup"
SHEET = "sheet"
COOK = "meal_cook"
MOVED = "meal_moved"
MENU = "menu"

MEAL_KINDS = (ALLERGY, COOK_GONE, TOP_UP, SHEET, COOK, MOVED, MENU)

BUILT_IN = {
    MENU: ("Menu for $trip_title", "$menu\n"),
    MOVED: ("$meal_name on $trip_title has moved",
            "Hello $name,\n\n$meal_name on $trip_title has moved. It is now on $new_date.\n$ask_again\n$signed\n"),
    COOK: ("Cooking $meal_name for $trip_title",
           "Hello $name,\n\nYou are cooking $meal_name on $trip_title.\n\n$summary\n\n$signed\n"),
    ALLERGY: ("Allergy to check on $meal_name for $trip_title",
              "Hello $name,\n\nSomeone going on $trip_title has an allergy to $allergen, and $meal_name "
              "has it in what they would eat. Please check the plan.\n\n$signed\n"),
    COOK_GONE: ("$meal_name on $trip_title has no $role",
                "Hello $name,\n\nThe $role for $meal_name on $trip_title is no longer going, so the meal "
                "has no $role now. Please name someone else.\n\n$signed\n"),
    TOP_UP: ("More to buy for $trip_title",
             "Hello $name,\n\nMore people are going on $trip_title since the shopping was done. "
             "Still to buy:\n\n$items\n\n$signed\n"),
    SHEET: ("Shopping for $trip_title", "$trip_title\nGoing: $going\n\n$lines\n"),
}
