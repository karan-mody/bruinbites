"""Shared types for menu sources.

A *menu source* is a plug-in that knows how to read one menu system (UCLA's website,
FoodPro, Bon Appétit, Nutrislice, ...). Every source turns a hall's menu for a day into
the same `ParsedItem` list, so the rest of the app never needs to know where data came from.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from typing import TYPE_CHECKING, Any, Protocol

import requests

if TYPE_CHECKING:
    from app.schools import HallConfig, SchoolConfig

USER_AGENT = "BruinBites/0.1 (student project; dining menu reader)"
TIMEOUT_SECONDS = 15

# Normalized meal period keys used across the app.
MEAL_PERIODS = {
    "breakfast": "breakfast",
    "brunch": "brunch",
    "lunch": "lunch",
    "lunch / dinner": "lunch_dinner",
    "lunch/dinner": "lunch_dinner",
    "dinner": "dinner",
    "extended dinner": "late_night",
    "late night": "late_night",
    "late-night": "late_night",
    "all day": "all_day",
}


def meal_period_key(label: str, strict: bool = False) -> str | None:
    """'Breakfast' -> 'breakfast', 'Lunch / Dinner' -> 'lunch_dinner', unknown -> None.

    Non-strict mode also understands labels like 'Weekday Breakfast' or 'Dinner Menu'.
    """
    text = clean_text(label).lower()
    if text in MEAL_PERIODS or strict:
        return MEAL_PERIODS.get(text)
    for word, key in (("breakfast", "breakfast"), ("brunch", "brunch"), ("late", "late_night")):
        if word in text:
            return key
    if "lunch" in text and "dinner" in text:
        return "lunch_dinner"
    for word in ("lunch", "dinner"):
        if word in text:
            return word
    return None


def clean_text(text: str | None) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def to_number(text: Any) -> float | None:
    """First number in a value: '12.5g' -> 12.5, '< 1' -> 0.5, None/'' -> None."""
    if isinstance(text, int | float):
        return float(text)
    raw = clean_text(str(text)) if text is not None else ""
    if raw.startswith("<"):
        value = to_number(raw[1:])
        return value / 2 if value is not None else None
    match = re.search(r"(\d+(?:\.\d+)?)", raw)
    return float(match.group(1)) if match else None


@dataclass
class NutritionFacts:
    serving_size: str | None = None
    calories: float | None = None
    protein_g: float | None = None
    carbs_g: float | None = None
    fat_g: float | None = None
    saturated_fat_g: float | None = None
    fiber_g: float | None = None
    sugar_g: float | None = None
    sodium_mg: float | None = None
    ingredients: list[str] = field(default_factory=list)
    allergens: list[str] = field(default_factory=list)
    # "Vegan" / "Vegetarian" when the nutrition page (not the menu) says so.
    diet_tags: list[str] = field(default_factory=list)

    @property
    def has_macros(self) -> bool:
        return self.protein_g is not None and self.calories is not None


@dataclass
class ParsedItem:
    name: str
    station: str
    meal_period: str
    tags: list[str] = field(default_factory=list)
    # The dish's id in its source system, used to fetch nutrition and to recognize the
    # same dish on later days.
    recipe_id: str | None = None
    # Set by sources that publish nutrition inline with the menu.
    nutrition: NutritionFacts | None = None

    @property
    def is_vegan(self) -> bool:
        return any(t.lower() == "vegan" for t in self.tags)

    @property
    def is_vegetarian(self) -> bool:
        return any(t.lower() in {"vegetarian", "vegan"} for t in self.tags)


class MenuSource(Protocol):
    """What every menu system plug-in implements."""

    name: str

    def fetch_menu(self, school: SchoolConfig, hall: HallConfig, on: date) -> list[ParsedItem]:
        """Every dish the hall serves that day, across all meals."""
        ...

    def fetch_nutrition(self, school: SchoolConfig, recipe_id: str) -> NutritionFacts | None:
        """Nutrition for one dish, for sources that publish it on a separate page."""
        ...


def http_get(url: str, params: dict[str, Any] | None = None) -> requests.Response:
    response = requests.get(
        url, params=params, headers={"User-Agent": USER_AGENT}, timeout=TIMEOUT_SECONDS
    )
    response.raise_for_status()
    return response


# Nutrition label lines as they appear in page text ("Protein (g): 12", "Total Fat 8g").
_LABELS = [
    ("calories", r"Calories(?!\s*from)"),
    ("saturated_fat_g", r"Sat(?:urated|\.)?\s*Fat"),
    ("fat_g", r"(?<!Sat\.\s)(?<!Saturated\s)(?<!Trans\s)(?<!from\s)(?:Total\s+)?Fat"),
    ("sodium_mg", r"Sodium"),
    ("carbs_g", r"(?:Total\s+)?Carb(?:ohydrates?|s|\.)?"),
    ("fiber_g", r"(?:Dietary\s+)?Fiber"),
    ("sugar_g", r"(?:Total\s+)?Sugars?"),
    ("protein_g", r"Protein"),
]
_AMOUNT = r"(?:\s*\((?:g|mg)\))?\s*[:\s]\s*(<\s*)?(\d+(?:\.\d+)?)"


def nutrition_from_text(text: str) -> NutritionFacts:
    """Read a nutrition label written out as text. Missing values stay None."""
    text = clean_text(text.replace("\xa0", " "))
    facts = NutritionFacts()
    for attr, label in _LABELS:
        match = re.search(rf"\b{label}{_AMOUNT}", text, re.I)
        if match:
            value = float(match.group(2))
            setattr(facts, attr, value / 2 if match.group(1) else value)
    serving = re.search(r"Serving\s+Size\s*:?\s*([\d./]+\s*[A-Za-z]+(?:\s*\([^)]*\))?)", text, re.I)
    if serving:
        facts.serving_size = clean_text(serving.group(1))
    return facts


_TAG_WORDS = [
    (r"\bvegan\b|\bvgn\b", "Vegan"),
    (r"\bvegetarian\b|\bveggie\b|^v$", "Vegetarian"),
    (r"\bmilk\b|\bdairy\b", "Contains Milk"),
    (r"\beggs?\b", "Contains Eggs"),
    (r"\bsoy(beans?)?\b", "Contains Soy"),
    (r"\bwheat\b", "Contains Wheat"),
    (r"\bgluten\b(?!.free)", "Contains Gluten"),
    (r"\bpeanuts?\b", "Contains Peanuts"),
    (r"\btree\s*nuts?\b|\bw/\s*nuts\b", "Contains Tree Nuts"),
    (r"\bsesame\b", "Contains Sesame"),
    (r"\bshellfish\b", "Contains Shellfish"),
    (r"\bfish\b", "Contains Fish"),
]


def tags_from_labels(labels: list[str]) -> list[str]:
    """Diet and allergen tags from icon alt texts or labels ('Vegan Option', 'Soybeans').

    Labels that say a dish is free of something ('Gluten Free', 'Dairy-Free') are ignored.
    """
    tags: list[str] = []
    for label in labels:
        text = clean_text(label).lower()
        if not text or re.search(r"free\b", text):
            continue
        for pattern, tag in _TAG_WORDS:
            if re.search(pattern, text) and tag not in tags:
                tags.append(tag)
    return tags
