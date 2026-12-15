"""UC Berkeley (Cal Dining) menus page, built by the site's "cal-dining" WordPress plugin.

One page lists today's menus for every location:

* ``li.location-name`` per location, titled by ``.cafe-title``
* ``li.period-name`` per meal (the plugin also spells it ``preiod-name``), whose first
  ``<span>`` reads like "Fall - Breakfast"
* stations as ``li.cat-name`` with a leading ``<span>`` (when present)
* ``li.recip`` per dish: a leading ``<span>`` with the name and icon images whose alt text
  gives diets and allergens ("Vegan Option", "Milk", "Soybeans")

The page doesn't publish nutrition numbers, so protein comes from the hand-entered
estimates.
"""

from __future__ import annotations

from datetime import date
from typing import TYPE_CHECKING

from bs4 import BeautifulSoup, Tag

from app.clock import campus_today
from app.sources.base import (
    NutritionFacts,
    ParsedItem,
    clean_text,
    http_get,
    meal_period_key,
    tags_from_labels,
)

if TYPE_CHECKING:
    from app.schools import HallConfig, SchoolConfig

MENU_URL = "https://dining.berkeley.edu/menus/"


def _lead_text(el: Tag) -> str:
    span = el.find("span", recursive=False)
    return clean_text(span.get_text(" ")) if span else ""


def _station(recipe: Tag, period: Tag) -> str:
    for parent in recipe.parents:
        if parent is period:
            break
        if parent.name == "li" and "cat-name" in (parent.get("class") or []):
            return _lead_text(parent) or "Menu"
    return "Menu"


def parse_menus(html: str, location: str) -> list[ParsedItem]:
    """Today's dishes at one location (matched by its title, case-insensitively)."""
    soup = BeautifulSoup(html, "html.parser")
    items: list[ParsedItem] = []
    for block in soup.select("li.location-name"):
        title = block.select_one(".cafe-title")
        if not title or clean_text(title.get_text(" ")).lower() != location.lower():
            continue
        for period in block.select("li.period-name, li.preiod-name"):
            meal = meal_period_key(_lead_text(period))
            if not meal:
                continue
            for recipe in period.select("li.recip"):
                name = _lead_text(recipe)
                if not name:
                    continue
                labels = [img.get("alt") or "" for img in recipe.find_all("img")]
                # Allergen icons are bare words ("Milk"); diet icons say "Option".
                labels = [a if "option" in a.lower() else f"contains {a}" for a in labels]
                items.append(
                    ParsedItem(name, _station(recipe, period), meal, tags_from_labels(labels))
                )
    return items


class BerkeleySource:
    name = "berkeley"

    def fetch_menu(self, school: SchoolConfig, hall: HallConfig, on: date) -> list[ParsedItem]:
        if on != campus_today():
            return []  # the page only shows today's menus
        return parse_menus(http_get(MENU_URL).text, hall.params["location"])

    def fetch_nutrition(self, school: SchoolConfig, recipe_id: str) -> NutritionFacts | None:
        return None  # not published
