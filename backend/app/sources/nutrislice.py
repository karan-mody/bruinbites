"""Nutrislice menus (used by many universities and school districts).

Nutrislice exposes a JSON API per district:
``https://<district>.api.nutrislice.com/menu/api/weeks/school/<school>/menu-type/<type>/Y/M/D/``
returns a week of days, each with ``menu_items`` in display order. Station headers are
items with ``is_station_header``; dishes carry a ``food`` object with
``rounded_nutrition_info``, ``serving_size_info`` and ``icons.food_icons``.

A hall lists one menu type per meal, e.g. ``{"breakfast": "breakfast", "lunch": "lunch"}``.
"""

from __future__ import annotations

from datetime import date
from typing import TYPE_CHECKING, Any

from app.sources.base import NutritionFacts, ParsedItem, clean_text, http_get, to_number

if TYPE_CHECKING:
    from app.schools import HallConfig, SchoolConfig

_ICON_TAGS = {
    "vegetarian": "Vegetarian",
    "vegan": "Vegan",
    "milk": "Contains Milk",
    "dairy": "Contains Milk",
    "egg": "Contains Eggs",
    "eggs": "Contains Eggs",
    "soy": "Contains Soy",
    "wheat": "Contains Wheat",
    "gluten": "Contains Gluten",
    "peanut": "Contains Peanuts",
    "peanuts": "Contains Peanuts",
    "tree-nuts": "Contains Tree Nuts",
    "tree_nuts": "Contains Tree Nuts",
    "treenuts": "Contains Tree Nuts",
    "sesame": "Contains Sesame",
    "fish": "Contains Fish",
    "shellfish": "Contains Shellfish",
}


def _num(info: dict[str, Any], key: str) -> float | None:
    return to_number(info.get(key))


def parse_food(food: dict[str, Any]) -> NutritionFacts | None:
    info = food.get("rounded_nutrition_info") or {}
    if not info:
        return None
    serving = food.get("serving_size_info") or {}
    serving_text = clean_text(
        f"{serving.get('serving_size_amount') or ''} {serving.get('serving_size_unit') or ''}"
    )
    ingredients = clean_text(food.get("ingredients"))
    return NutritionFacts(
        serving_size=serving_text or None,
        calories=_num(info, "calories"),
        protein_g=_num(info, "g_protein"),
        carbs_g=_num(info, "g_carbs"),
        fat_g=_num(info, "g_fat"),
        saturated_fat_g=_num(info, "g_saturated_fat"),
        fiber_g=_num(info, "g_fiber"),
        sugar_g=_num(info, "g_sugar"),
        sodium_mg=_num(info, "mg_sodium"),
        ingredients=[i.strip() for i in ingredients.split(",") if i.strip()],
    )


def _tags(food: dict[str, Any]) -> list[str]:
    tags = []
    for icon in (food.get("icons") or {}).get("food_icons") or []:
        key = (icon.get("slug") or icon.get("name") or "").lower().strip()
        tag = _ICON_TAGS.get(key)
        if tag and tag not in tags:
            tags.append(tag)
    return tags


def parse_week(data: dict[str, Any], on: date, meal: str) -> list[ParsedItem]:
    """Dishes served on one day of a Nutrislice week, for one meal."""
    day = next((d for d in data.get("days") or [] if d.get("date") == on.isoformat()), None)
    if day is None:
        return []
    station = "Menu"
    parsed = []
    for entry in day.get("menu_items") or []:
        if entry.get("is_station_header") or entry.get("is_section_title"):
            station = clean_text(entry.get("text")) or station
            continue
        food = entry.get("food") or {}
        name = clean_text(food.get("name"))
        if not name:
            continue
        parsed.append(
            ParsedItem(
                name=name,
                station=station,
                meal_period=meal,
                tags=_tags(food),
                recipe_id=str(food["id"]) if food.get("id") is not None else None,
                nutrition=parse_food(food),
            )
        )
    return parsed


class NutrisliceSource:
    name = "nutrislice"

    def fetch_menu(self, school: SchoolConfig, hall: HallConfig, on: date) -> list[ParsedItem]:
        base = f"https://{school.params['district']}.api.nutrislice.com/menu/api/weeks"
        items: list[ParsedItem] = []
        for meal, menu_type in hall.params["menu_types"].items():
            url = (
                f"{base}/school/{hall.params['school']}/menu-type/{menu_type}/"
                f"{on.year}/{on.month:02d}/{on.day:02d}/"
            )
            items += parse_week(http_get(url).json(), on, meal)
        return items

    def fetch_nutrition(self, school: SchoolConfig, recipe_id: str) -> NutritionFacts | None:
        return None  # published inline with the menu
