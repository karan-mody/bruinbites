"""UC San Diego (HDH) dining hall pages.

``Restaurants/Venue_V3?locId=..&subLocNum=00&locDetID=..&dayNum=N`` shows a hall's menu
N days from today (0 to 6). Walking the page in order: meal headings read like
"Breakfast Menu", station headings are ``<h3>``/``<h4>`` elements, and each dish links to
its nutrition page (``nutritionfacts2/<id>``) with its name as the link text, sometimes
followed by a price.

Nutrition pages are plain labels ("Calories 230", "Protein 12g", "Serving Size 1 cup")
plus an allergen section ("Contains Milk", "Vegetarian").
"""

from __future__ import annotations

import re
from datetime import date
from typing import TYPE_CHECKING
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup

from app.clock import campus_today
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

BASE = "https://hdh-web.ucsd.edu"
VENUE_URL = BASE + "/dining/apps/diningservices/Restaurants/Venue_V3"
_MEAL_HEADING = re.compile(r"^(.+?)\s+menu$", re.I)
_PRICE = re.compile(r"\s*\$\d+(\.\d\d)?\s*$")


def parse_venue(html: str) -> list[ParsedItem]:
    soup = BeautifulSoup(html, "html.parser")
    meal = "all_day"
    station = "Menu"
    items: list[ParsedItem] = []
    seen: set[tuple[str, str]] = set()
    for el in soup.find_all(["h1", "h2", "h3", "h4", "h5", "a"]):
        text = clean_text(el.get_text(" "))
        if el.name == "a":
            href = el.get("href") or ""
            if "nutritionfacts2" not in href.lower():
                continue
            name = _PRICE.sub("", text)
            path = urlparse(urljoin(BASE, href))
            recipe_id = path.path + (f"?{path.query}" if path.query else "")
            if name and (meal, recipe_id) not in seen:
                seen.add((meal, recipe_id))
                icons = el.parent.find_all("img") if el.parent else []
                tags = tags_from_labels([img.get("alt") or "" for img in icons])
                items.append(ParsedItem(name, station, meal, tags, recipe_id))
        elif (match := _MEAL_HEADING.match(text)) and (key := meal_period_key(match.group(1))):
            meal, station = key, "Menu"
        elif el.name in ("h3", "h4", "h5") and text and len(text) <= 50:
            station = text
    return items


def parse_nutrition(html: str) -> NutritionFacts:
    soup = BeautifulSoup(html, "html.parser")
    for junk in soup(["script", "style"]):
        junk.decompose()
    text = soup.get_text("\n")
    facts = nutrition_from_text(text)
    allergens = re.search(r"Allergens(.*?)(?:Disclaimer|$)", clean_text(text), re.I)
    if allergens:
        section = allergens.group(1)
        facts.allergens = re.findall(r"Contains ([A-Z][a-z]+(?: [A-Z][a-z]+)?)", section)
        facts.diet_tags = [t for t in ("Vegan", "Vegetarian") if re.search(rf"\b{t}\b", section)]
    return facts


class UCSDSource:
    name = "ucsd"

    def fetch_menu(self, school: SchoolConfig, hall: HallConfig, on: date) -> list[ParsedItem]:
        days_ahead = (on - campus_today()).days
        if not 0 <= days_ahead <= 6:
            return []
        params = {
            "locId": hall.params["loc_id"],
            "subLocNum": "00",
            "locDetID": hall.params["loc_det_id"],
            "dayNum": str(days_ahead),
        }
        return parse_venue(http_get(VENUE_URL, params).text)

    def fetch_nutrition(self, school: SchoolConfig, recipe_id: str) -> NutritionFacts | None:
        return parse_nutrition(http_get(urljoin(BASE, recipe_id)).text)
