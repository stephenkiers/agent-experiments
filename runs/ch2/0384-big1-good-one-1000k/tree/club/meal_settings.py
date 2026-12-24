"""The meal planner's own settings, read from the same `config.json` as the club's.

All keys are optional. A bad value raises ValueError with one plain line; `settings.read_club_settings` turns that into
the club's usual refusal to start (it never falls back silently).
"""

from __future__ import annotations

from dataclasses import dataclass, field

UNITS = ("g", "ml", "each")
DEFAULT_KINDS = ("breakfast", "lunch", "dinner", "snack")
DEFAULT_STEPS = {"g": 50, "ml": 50, "each": 1}
DEFAULT_FALLBACKS = {"vegetarian": "vegan", "vegan": None}
NO_DIET = "none"


@dataclass(frozen=True)
class MealSettings:
    lock_hours: float = 48
    kinds: tuple = DEFAULT_KINDS
    steps: dict = field(default_factory=lambda: dict(DEFAULT_STEPS))
    diet_fallbacks: dict = field(default_factory=lambda: dict(DEFAULT_FALLBACKS))
    answers_close_day_before: bool = False

    def known_diets(self) -> set[str]:
        return set(self.diet_fallbacks) | {NO_DIET}


def read_meal_settings(given: dict) -> MealSettings:
    return MealSettings(
        lock_hours=_hours(given.get("meal_lock_hours", 48)),
        kinds=_kinds(given.get("meal_kinds", list(DEFAULT_KINDS))),
        steps=_steps(given.get("shopping_steps", {})),
        diet_fallbacks=_fallbacks(given.get("diet_fallbacks", DEFAULT_FALLBACKS)),
        answers_close_day_before=_yes_or_no(given.get("meal_answers_close_day_before", False),
                                            "meal answers close day before"),
    )


def _yes_or_no(value: object, name: str) -> bool:
    if not isinstance(value, bool):
        raise ValueError(f"The setting {name} must be true or false.")
    return value


def _hours(value: object) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value < 0:
        raise ValueError("The setting meal lock hours must be a number of hours.")
    return value


def _kinds(value: object) -> tuple:
    if (not isinstance(value, list) or not value
            or any(not isinstance(kind, str) or not kind.strip() for kind in value)):
        raise ValueError("The setting meal kinds must be a list of words.")
    return tuple(kind.strip().lower() for kind in value)


def _steps(value: object) -> dict:
    steps = dict(DEFAULT_STEPS)
    if not isinstance(value, dict):
        raise ValueError("The setting shopping steps must list a step for each unit.")
    for unit, step in value.items():
        if unit not in UNITS or isinstance(step, bool) or not isinstance(step, (int, float)) or step <= 0:
            raise ValueError(f"The shopping step for {unit} must be a number above zero, for g, ml or each.")
        steps[unit] = step
    return steps


def _fallbacks(value: object) -> dict:
    if not isinstance(value, dict) or any(
            not isinstance(name, str) or not (target is None or isinstance(target, str))
            for name, target in value.items()):
        raise ValueError("The setting diet fallbacks must name each diet and what it falls back to.")
    fallbacks = {name.strip().lower(): (target.strip().lower() if target else None)
                 for name, target in value.items()}
    for name, target in fallbacks.items():
        if target is not None and target not in fallbacks:
            raise ValueError(f"The diet {name} falls back to {target}, which is not a diet in the settings.")
    return fallbacks
