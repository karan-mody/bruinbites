"""Food preferences: diet, allergens to avoid, and ingredients the user doesn't want.

Allergen data comes from two places: the icons on the menu ("Contains Soy") and the
allergen list on the dish's nutrition page. Both are normalized to the same keys.
"""

import re
from dataclasses import dataclass, field
from enum import StrEnum

from app.models import MenuItem


class Diet(StrEnum):
    VEGETARIAN = "vegetarian"
    VEGAN = "vegan"
    ANY = "any"


# Canonical allergen key -> words UCLA uses for it.
ALLERGENS: dict[str, tuple[str, ...]] = {
    "milk": ("milk", "dairy"),
    "eggs": ("eggs", "egg"),
    "soy": ("soy", "soybean", "soybeans"),
    "wheat": ("wheat",),
    "gluten": ("gluten",),
    "peanuts": ("peanuts", "peanut"),
    "tree_nuts": ("tree nuts", "tree nut"),
    "sesame": ("sesame",),
    "fish": ("fish",),
    "shellfish": ("shellfish", "crustacean shellfish", "crustacean"),
}
_ALLERGEN_LOOKUP = {word: key for key, words in ALLERGENS.items() for word in words}


def normalize_allergen(label: str) -> str | None:
    """'Contains Tree Nuts' / 'Tree Nuts' / 'tree_nuts' -> 'tree_nuts'."""
    text = label.lower().replace("_", " ").strip()
    text = re.sub(r"^(contains|prepared with)\s+", "", text)
    return _ALLERGEN_LOOKUP.get(text)


def item_allergens(item: MenuItem) -> set[str]:
    labels = [*item.tags.split(","), *item.allergens.split(",")]
    return {key for label in labels if label and (key := normalize_allergen(label))}


@dataclass(frozen=True)
class Preferences:
    diet: Diet = Diet.VEGETARIAN
    avoid: frozenset[str] = field(default_factory=frozenset)  # canonical allergen keys
    exclude: tuple[str, ...] = ()  # words to keep out of the dish name or ingredients

    def allows(self, item: MenuItem) -> bool:
        if self.diet is Diet.VEGAN and not item.is_vegan:
            return False
        if self.diet is Diet.VEGETARIAN and not item.is_vegetarian:
            return False
        if self.avoid & item_allergens(item):
            return False
        haystack = f"{item.name}\n{item.ingredients}".lower()
        return not any(word.lower() in haystack for word in self.exclude if word.strip())


def parse_preferences(diet: str, avoid: list[str], exclude: list[str]) -> Preferences:
    """Build Preferences from query parameters. Raises ValueError on unknown values."""
    try:
        diet_value = Diet(diet)
    except ValueError:
        raise ValueError(f"diet must be one of: {', '.join(d.value for d in Diet)}") from None

    # Accept both repeated params (?avoid=milk&avoid=soy) and comma lists (?avoid=milk,soy).
    raw_avoid = [part.strip() for value in avoid for part in value.split(",") if part.strip()]
    avoid_keys = set()
    for label in raw_avoid:
        key = normalize_allergen(label)
        if key is None:
            raise ValueError(f"Unknown allergen {label!r}. Known: {', '.join(ALLERGENS)}")
        avoid_keys.add(key)

    words = tuple(part.strip() for value in exclude for part in value.split(",") if part.strip())
    return Preferences(diet=diet_value, avoid=frozenset(avoid_keys), exclude=words)
