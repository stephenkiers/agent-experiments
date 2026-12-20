"""Matching what members type about allergies against what is in the food.

Members and organisers type free words, so words are compared loosely: case, spacing and plurals
are ignored, and words that mean the same food group match ('milk' and 'dairy', 'nuts' and
'peanut'). Where in doubt it matches: a needless warning is better than a missed one.

An ingredient's name is checked too, so 'peanut butter' is caught with no allergen listed.
"""

from __future__ import annotations

import re

# Each group of words means the same danger. A word may belong to several groups.
GROUPS = {
    "peanut": ["peanut", "groundnut", "monkey nut", "satay", "nut"],
    "tree nut": ["tree nut", "nut", "almond", "walnut", "cashew", "hazelnut", "pecan", "pistachio",
                 "macadamia", "brazil nut", "pine nut", "chestnut", "praline", "marzipan"],
    "dairy": ["dairy", "milk", "lactose", "cheese", "butter", "cream", "yoghurt", "yogurt", "whey",
              "casein", "ghee", "parmesan", "cheddar", "mozzarella"],
    "egg": ["egg", "mayonnaise", "mayo", "meringue"],
    "gluten": ["gluten", "wheat", "barley", "rye", "spelt", "coeliac", "celiac"],
    "fish": ["fish", "salmon", "tuna", "cod", "haddock", "mackerel", "anchovy", "sardine", "trout"],
    "shellfish": ["shellfish", "crustacean", "prawn", "shrimp", "crab", "lobster", "mollusc", "mussel",
                  "oyster", "scallop", "squid"],
    "soy": ["soy", "soya", "soybean", "tofu", "edamame", "tempeh"],
    "sesame": ["sesame", "tahini", "hummus", "houmous"],
}
DAIRY_LOOKALIKES = ("milk", "butter", "cream", "cheese", "yoghurt", "yogurt")
NOT_FROM_A_COW = ("oat", "soy", "soya", "coconut", "almond", "rice", "peanut", "cashew", "nut", "cocoa")


def tidy(word: str) -> str:
    """The form a word or phrase is compared and shown in: lower case, single spaces, singular."""
    return " ".join(_singular(part) for part in re.findall(r"[^\W_]+", word.casefold()))


def _singular(word: str) -> str:
    if len(word) > 4 and word.endswith("ies"):
        return word[:-3] + ("ie" if word == "brownies" else "y")
    if len(word) > 3 and word.endswith("oes"):
        return word[:-2]
    if len(word) > 2 and word.endswith("s") and not word.endswith(("ss", "us")):
        return word[:-1]
    return word


class Allergens:
    def __init__(self, extra_words: dict[str, list[str]]):
        """`extra_words` come from the club's settings: more words for a group, or new groups."""
        self.groups: dict[str, set[str]] = {}
        for source in (GROUPS, extra_words):
            for group, words in source.items():
                self.groups.setdefault(tidy(group), set()).update(tidy(w) for w in [group, *words])

    def _groups_of(self, phrase: str) -> set[str]:
        """The groups a typed phrase belongs to; a word we don't know is a group of its own."""
        phrase = tidy(phrase)
        for candidates in ([phrase], phrase.split()):
            found = {group for group, words in self.groups.items() if any(c in words for c in candidates)}
            if found:
                return found
        return {phrase} if phrase else set()

    def clashes(self, allergies: list[str], item: str, listed: list[str]) -> set[str]:
        """The allergens in one ingredient that someone with these allergies must not eat."""
        theirs = {phrase: self._groups_of(phrase) for phrase in allergies}
        name = tidy(item)
        found = set()
        for phrase, groups in theirs.items():
            matched = {tidy(allergen) for allergen in listed if self._groups_of(allergen) & groups}
            if not matched:  # nothing listed for this allergy, so see what the name gives away
                words = {tidy(phrase)}.union(*(self.groups.get(group, set()) for group in groups))
                matched = {word for word in words if word and _named_in(word, name, words)}
            found |= matched
        return found


def _named_in(word: str, name: str, related: set[str]) -> bool:
    """Whether an ingredient's name says it holds `word`, allowing for 'gluten free' and 'oat milk'."""
    if any(f" {other} free " in f" {name} " for other in related):
        return False
    found = re.search(rf"(?<!\S){re.escape(word)}(?!\S)", name)
    if not found:
        return False
    if word in DAIRY_LOOKALIKES:
        before = name[:found.start()].split()
        after = name[found.end():].split()
        if "vegan" in before or (before and before[-1] in NOT_FROM_A_COW):
            return False
        if word == "butter" and after[:1] in (["bean"], ["lettuce"], ["nut"]):
            return False
    return True
