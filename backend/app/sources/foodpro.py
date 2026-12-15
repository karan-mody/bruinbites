"""FoodPro nutrition portals (UC Santa Cruz, UC Riverside, and many schools nationally).

A hall's day menu lives at ``shortmenu.aspx?locationNum=..&dtdate=MM/DD/YYYY``. Two layouts
are in use and both are handled by walking the page in document order:

* Meal headings have a class containing ``shortmenumeals`` (or ``longmenu`` meal links).
* Station headings have ``shortmenucats`` / ``longmenucolmenucat`` ("-- Grill --").
* Dish names have ``shortmenurecipes`` / ``longmenucoldispname``. When the dish links to
  ``label.aspx?RecNumAndPort=..`` that id is used to fetch its nutrition label.
* Diet and allergen icons are ``<img>`` tags next to the dish (``alt`` text, or the image
  file name such as ``LegendImages/vegan.gif``).

Some portals (UCSC) don't link dishes from the short menu; there, each meal's
``longmenu.aspx`` page is read instead, which does link every dish.

The nutrition label page (``label.aspx``) uses ``nutfactsservsize``,
``nutfactscaloriesval``, ``nutfactstopnutrient`` ("Protein 12g"), ``labelingredientsvalue``
and ``labelallergensvalue``.
"""

from __future__ import annotations

import re
from datetime import date
from pathlib import PurePosixPath
from typing import TYPE_CHECKING
from urllib.parse import parse_qs, urljoin, urlparse

from bs4 import BeautifulSoup, Tag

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

# Icon file names / alt texts -> the tags the rest of the app understands.
_ICON_TAGS = {
    "veggie": "Vegetarian",
    "vegetarian": "Vegetarian",
    "vegan": "Vegan",
    "eggs": "Contains Eggs",
    "egg": "Contains Eggs",
    "milk": "Contains Milk",
    "dairy": "Contains Milk",
    "soy": "Contains Soy",
    "wheat": "Contains Wheat",
    "gluten": "Contains Gluten",
    "fish": "Contains Fish",
    "shellfish": "Contains Shellfish",
    "treenut": "Contains Tree Nuts",
    "treenuts": "Contains Tree Nuts",
    "tree nuts": "Contains Tree Nuts",
    "nuts": "Contains Tree Nuts",
    "peanut": "Contains Peanuts",
    "peanuts": "Contains Peanuts",
    "sesame": "Contains Sesame",
}

_NUTRIENT_LINES = [
    (re.compile(r"^(total fat|fat)\b", re.I), "fat_g"),
    (re.compile(r"^saturated fat\b", re.I), "saturated_fat_g"),
    (re.compile(r"^sodium\b", re.I), "sodium_mg"),
    (re.compile(r"^(total carbohydrate|carbohydrates?)\b", re.I), "carbs_g"),
    (re.compile(r"^dietary fiber\b", re.I), "fiber_g"),
    (re.compile(r"^(total )?sugars\b", re.I), "sugar_g"),
    (re.compile(r"^protein\b", re.I), "protein_g"),
]


def _classes(el: Tag) -> str:
    return " ".join(el.get("class") or []).lower()


def icon_tag(img: Tag) -> str | None:
    """Tag for a FoodPro icon, from its alt text or its file name."""
    alt = clean_text(img.get("alt")).lower().removeprefix("contains ").strip()
    if alt in _ICON_TAGS:
        return _ICON_TAGS[alt]
    stem = PurePosixPath(urlparse(img.get("src") or "").path).stem.lower()
    return _ICON_TAGS.get(stem)


def _recipe_id(link: Tag | None) -> str | None:
    if link is None:
        return None
    query = parse_qs(urlparse(link.get("href", "")).query)
    return (query.get("RecNumAndPort") or [None])[0]


def _icons_near(name_el: Tag) -> list[str]:
    """Icons in the dish's own wrapper or table row."""
    container = (
        name_el.find_parent(class_=re.compile("menuItemWrapper", re.I))
        or name_el.find_parent("table")
        or name_el.find_parent("tr")
    )
    tags: list[str] = []
    for img in container.find_all("img") if container else []:
        if (tag := icon_tag(img)) and tag not in tags:
            tags.append(tag)
    return tags


def parse_menu_page(html: str, default_meal: str | None = None) -> list[ParsedItem]:
    """Dishes on a short or long menu page, in document order."""
    soup = BeautifulSoup(html, "html.parser")
    meal = default_meal
    station = "Menu"
    items: list[ParsedItem] = []
    for el in soup.find_all(["div", "h3", "td", "span"]):
        cls = _classes(el)
        if "shortmenumeals" in cls:
            meal = meal_period_key(el.get_text()) or "all_day"
        elif "shortmenucats" in cls or "longmenucolmenucat" in cls:
            station = clean_text(el.get_text()).strip("- ").strip() or "Menu"
        elif "shortmenurecipes" in cls or "longmenucoldispname" in cls:
            name = clean_text(el.get_text())
            if not name or meal is None:
                continue
            link = el.find("a", href=re.compile(r"label\.aspx?", re.I))
            items.append(
                ParsedItem(name, station, meal, tags=_icons_near(el), recipe_id=_recipe_id(link))
            )
    return items


def long_menu_links(html: str, page_url: str) -> list[tuple[str, str]]:
    """(meal, absolute URL) for each meal's long menu linked from a short menu page."""
    soup = BeautifulSoup(html, "html.parser")
    links = []
    for a in soup.find_all("a", href=re.compile(r"longmenu\.aspx?", re.I)):
        url = urljoin(page_url, a["href"])
        meal_name = (parse_qs(urlparse(url).query).get("mealName") or [""])[0]
        if meal := meal_period_key(meal_name):
            links.append((meal, url))
    return links


def parse_label(html: str) -> NutritionFacts:
    soup = BeautifulSoup(html, "html.parser")
    facts = NutritionFacts()
    servings = soup.select(".nutfactsservsize")
    if servings:
        text = clean_text(servings[-1].get_text())
        facts.serving_size = re.sub(r"^serving size\s*", "", text, flags=re.I) or None
    if calories := soup.select_one(".nutfactscaloriesval"):
        facts.calories = to_number(calories.get_text())
    for line in soup.select(".nutfactstopnutrient"):
        text = clean_text(line.get_text())
        for pattern, attr in _NUTRIENT_LINES:
            if pattern.match(text) and getattr(facts, attr) is None:
                setattr(facts, attr, to_number(pattern.sub("", text)))
                break
    if ingredients := soup.select_one(".labelingredientsvalue"):
        facts.ingredients = [
            clean_text(i) for i in ingredients.get_text().split(",") if clean_text(i)
        ]
    if allergens := soup.select_one(".labelallergensvalue"):
        facts.allergens = [clean_text(a) for a in allergens.get_text().split(",") if clean_text(a)]
    return facts


class FoodProSource:
    name = "foodpro"

    def _short_menu_url(self, school: SchoolConfig) -> str:
        return urljoin(school.params["base_url"], school.params.get("short_menu", "shortmenu.aspx"))

    def fetch_menu(self, school: SchoolConfig, hall: HallConfig, on: date) -> list[ParsedItem]:
        url = self._short_menu_url(school)
        params = {
            "locationNum": hall.params["location_num"],
            "locationName": hall.name,
            "naFlag": "1",
            "dtdate": on.strftime("%m/%d/%Y"),
        }
        response = http_get(url, params)
        items = parse_menu_page(response.text)
        if items and all(i.recipe_id for i in items):
            return items
        # This portal doesn't link dishes on the short menu: read each meal's long menu.
        long_items: list[ParsedItem] = []
        for meal, long_url in long_menu_links(response.text, response.url):
            long_items += parse_menu_page(http_get(long_url).text, default_meal=meal)
        return long_items or items

    def fetch_nutrition(self, school: SchoolConfig, recipe_id: str) -> NutritionFacts | None:
        url = urljoin(school.params["base_url"], school.params.get("label", "label.aspx"))
        return parse_label(http_get(url, {"RecNumAndPort": recipe_id}).text)
