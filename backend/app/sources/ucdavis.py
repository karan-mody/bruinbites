"""UC Davis dining commons: one page per commons with the whole week's menu.

The page is laid out with headings in order: ``<h1>`` weekday, ``<h2>`` meal,
``<h3>`` "<Color> Zone" (the station), ``<h4>`` dish, whose title links to a collapsed
panel (``href="#collapse..."``). The panel text holds the nutrition as
"Calories: 230", "Protein (g): 12", "Serving Size: 4 oz", an allergen line
"Contains: Milk, Soy." and diet icons (vegan / vegetarian / halal images).
"""

from __future__ import annotations

import re
from datetime import date
from typing import TYPE_CHECKING

from bs4 import BeautifulSoup, NavigableString, Tag

from app.sources.base import (
    NutritionFacts,
    ParsedItem,
    clean_text,
    http_get,
    meal_period_key,
    nutrition_from_text,
    tags_from_labels,
)

if TYPE_CHECKING:
    from app.schools import HallConfig, SchoolConfig

_HEADINGS = ("h1", "h2", "h3", "h4")
_WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]


def _panel(heading: Tag) -> tuple[str, list[str]]:
    """Text and icon labels between a dish heading and the next heading."""
    text: list[str] = []
    labels: list[str] = []
    for el in heading.next_elements:
        if isinstance(el, Tag) and el.name in _HEADINGS and el is not heading:
            break
        if isinstance(el, NavigableString) and heading not in el.parents:
            text.append(str(el))
        elif isinstance(el, Tag) and el.name == "img":
            src = (el.get("src") or "").rsplit("/", 1)[-1].rsplit(".", 1)[0]
            labels += [el.get("alt") or "", src]
    return clean_text(" ".join(text)), labels


def _dish(name: str, station: str, meal: str, text: str, labels: list[str]) -> ParsedItem:
    facts = nutrition_from_text(text)
    contains = re.search(r"Contains\s*:\s*(.+?)\.(?:\s|$)", text)
    if contains and not contains.group(1).lower().startswith("no major"):
        facts.allergens = [a.strip() for a in contains.group(1).split(",") if a.strip()]
    ingredients = re.search(r"Ingredients\s*:\s*(.+)$", text)
    if ingredients:
        facts.ingredients = [i.strip() for i in ingredients.group(1).split(",") if i.strip()]
    tags = tags_from_labels(labels + [f"contains {a}" for a in facts.allergens])
    return ParsedItem(name, station, meal, tags, None, facts if facts.has_macros else None)


def parse_week(html: str, on: date) -> list[ParsedItem]:
    """Dishes served on one day of the week page."""
    want = _WEEKDAYS[on.weekday()]
    soup = BeautifulSoup(html, "html.parser")
    day = meal = zone = None
    items = []
    for heading in soup.find_all(_HEADINGS):
        text = clean_text(heading.get_text())
        if heading.name == "h1":
            day = text.lower() if text.lower() in _WEEKDAYS else None
            meal = zone = None
        elif heading.name == "h2":
            meal = meal_period_key(text, strict=True)
            zone = None
        elif heading.name == "h3":
            zone = (
                re.sub(r"\s*zone$", "", text, flags=re.I) if text.lower().endswith("zone") else None
            )
        elif heading.name == "h4" and day == want and meal and zone:
            link = heading.find("a", href=re.compile(r"^#collapse"))
            if link is None:
                continue  # "Currently there are no dishes at this zone"
            panel_text, labels = _panel(heading)
            items.append(_dish(clean_text(link.get_text()), zone, meal, panel_text, labels))
    return items


class UCDavisSource:
    name = "ucdavis"

    def fetch_menu(self, school: SchoolConfig, hall: HallConfig, on: date) -> list[ParsedItem]:
        return parse_week(http_get(hall.url).text, on)

    def fetch_nutrition(self, school: SchoolConfig, recipe_id: str) -> NutritionFacts | None:
        return None  # published with the menu
