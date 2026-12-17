"""Matching what someone is allergic to against what is in a dish.

Capitals, spaces and plurals are ignored. An allergy word is looked for both in an ingredient's
listed allergens and in its name, so unlabelled "peanut butter" is still caught. The committee's
`allergy_synonyms` add other words for the same thing. When in doubt, flag it.
"""

from __future__ import annotations


def _singular(word: str) -> str:
    if len(word) > 3 and word.endswith("ies"):
        return word[:-3] + "y"
    if len(word) > 2 and word.endswith("ie"):
        return word[:-2] + "y"
    if len(word) > 3 and word.endswith(("oes", "ches", "shes")):
        return word[:-2]
    if len(word) > 2 and word.endswith("s") and not word.endswith("ss"):
        return word[:-1]
    return word


def normalise(text: str) -> str:
    """'  Tree   NUTS ' and 'tree nut' both become 'tree nut'."""
    return " ".join(_singular(word) for word in text.casefold().replace("-", " ").replace(",", " ").split())


def _words_for(allergy: str, synonyms: dict[str, list[str]]) -> set[str]:
    """The allergy and its synonyms. A synonym pair works in both directions."""
    wanted = normalise(allergy)
    words = {wanted}
    for key, others in synonyms.items():
        key, others = normalise(key), [normalise(other) for other in others]
        if wanted == key:
            words.update(others)
        elif wanted in others:
            words.add(key)
    return words


def dish_contains(ingredients: list[dict], allergy: str, synonyms: dict[str, list[str]]) -> bool:
    words = _words_for(allergy, synonyms)
    for ingredient in ingredients:
        if words & {normalise(listed) for listed in ingredient.get("allergens", [])}:
            return True
        name = f" {normalise(ingredient['item'])} "
        if any(word and f" {word} " in name for word in words):
            return True
    return False
