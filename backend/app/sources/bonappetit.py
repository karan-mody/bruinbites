"""Bon Appétit café pages (Claremont Colleges, Santa Clara, Pepperdine, and others).

Each café publishes a day page at ``<site>/cafe/<cafe>/<YYYY-MM-DD>/`` whose script tags
contain two JavaScript assignments with JSON values:

* ``Bamco.menu_items = {id: {label, station, cor_icon, nutrition_details, ...}}``
* ``Bamco.dayparts['n'] = {label, stations: [{label, items: [id, ...]}]}``

Nutrition is published inline, so this source never needs a second request per dish.
"""

from __future__ import annotations

import json
import re
from datetime import date
from typing import TYPE_CHECKING, Any

from app.sources.base import (
    NutritionFacts,
    ParsedItem,
    clean_text,
    http_get,
    meal_period_key,
    to_number,
)

if TYPE_CHECKING:
    from app.schools import HallConfig, SchoolConfig

_MENU_ITEMS = re.compile(r"Bamco\.menu_items\s*=\s*")
_DAYPART = re.compile(r"Bamco\.dayparts\[['\"]?\w+['\"]?\]\s*=\s*")
_DECODER = json.JSONDecoder()

_ICON_TAGS = {
    "vegetarian": "Vegetarian",
    "vegan": "Vegan",
    "made without gluten-containing ingredients": "Gluten Free",
    "contains milk": "Contains Milk",
    "contains eggs": "Contains Eggs",
    "contains soy": "Contains Soy",
    "contains wheat": "Contains Wheat",
    "contains gluten": "Contains Gluten",
    "contains peanuts": "Contains Peanuts",
    "contains tree nuts": "Contains Tree Nuts",
    "contains sesame": "Contains Sesame",
    "contains fish": "Contains Fish",
    "contains shellfish": "Contains Shellfish",
}


def _json_after(pattern: re.Pattern[str], text: str) -> list[Any]:
    values = []
    for match in pattern.finditer(text):
        try:
            value, _ = _DECODER.raw_decode(text, match.end())
        except json.JSONDecodeError:
            continue
        values.append(value)
    return values


def _as_dict(value: Any) -> dict[str, Any]:
    # PHP serializes an empty object as [].
    return value if isinstance(value, dict) else {}


def _detail(details: dict[str, Any], key: str) -> float | None:
    entry = details.get(key)
    if isinstance(entry, dict):
        entry = entry.get("value")
    return to_number(entry) if entry not in (None, "") else None


def parse_nutrition(raw: Any) -> NutritionFacts | None:
    details = _as_dict(raw)
    if not details:
        return None
    serving = _as_dict(details.get("servingSize"))
    serving_text = clean_text(f"{serving.get('value', '')} {serving.get('unit', '')}") or None
    return NutritionFacts(
        serving_size=serving_text,
        calories=_detail(details, "calories"),
        protein_g=_detail(details, "proteinContent"),
        carbs_g=_detail(details, "carbohydrateContent"),
        fat_g=_detail(details, "fatContent"),
        saturated_fat_g=_detail(details, "saturatedFatContent"),
        fiber_g=_detail(details, "fiberContent"),
        sugar_g=_detail(details, "sugarContent"),
        sodium_mg=_detail(details, "sodiumContent"),
    )


def _tags(item: dict[str, Any]) -> list[str]:
    tags = []
    for label in _as_dict(item.get("cor_icon")).values():
        tag = _ICON_TAGS.get(clean_text(str(label)).lower())
        if tag and tag not in tags:
            tags.append(tag)
    return tags


def parse_day(html: str) -> list[ParsedItem]:
    """Dishes on a café day page, grouped by daypart (meal) and station."""
    found = _json_after(_MENU_ITEMS, html)
    items = _as_dict(found[0]) if found else {}
    parsed: list[ParsedItem] = []
    for daypart in _json_after(_DAYPART, html):
        daypart = _as_dict(daypart)
        meal = meal_period_key(daypart.get("label", "")) or "all_day"
        for station in daypart.get("stations") or []:
            station_name = clean_text(station.get("label", "")).lstrip("@").strip() or "Menu"
            for item_id in station.get("items") or []:
                item = _as_dict(items.get(str(item_id)))
                name = clean_text(item.get("label"))
                if not name:
                    continue
                parsed.append(
                    ParsedItem(
                        name=name.title() if name.islower() else name,
                        station=station_name.title() if station_name.islower() else station_name,
                        meal_period=meal,
                        tags=_tags(item),
                        recipe_id=str(item_id),
                        nutrition=parse_nutrition(item.get("nutrition_details")),
                    )
                )
    return parsed


class BonAppetitSource:
    name = "bonappetit"

    def fetch_menu(self, school: SchoolConfig, hall: HallConfig, on: date) -> list[ParsedItem]:
        url = f"{hall.params['cafe_url'].rstrip('/')}/{on.isoformat()}/"
        return parse_day(http_get(url).text)

    def fetch_nutrition(self, school: SchoolConfig, recipe_id: str) -> NutritionFacts | None:
        return None  # published inline with the menu
