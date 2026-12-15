"""UCLA Dining (dining.ucla.edu).

Hall page layout (one page per hall per day, ``?date=YYYY-MM-DD``):

    <h2>Lunch</h2>                              <- meal period heading
    <div class="meal-station">
      <h2>Harvest</h2>                          <- station name
      <section class="recipe-card">
        <h3><a href="/menu-item/?recipe=1234">Tofu Stir Fry</a></h3>
        <img class="nutrition-icon" alt="Vegan Menu Option">
        <img class="nutrition-icon" alt="Contains Soy Allergen Icon">
      </section>
    </div>

Each dish links to a nutrition page (``/menu-item/?recipe=<id>``):

    <div id="nutrition">
      <p><strong>Serving Size</strong> 1 cup</p>
      <p class="single-calories">Calories 250</p>
      <table class="nutritive-table">
        <tr><td><span>Total Fat</span> 8g</td><td>10%</td></tr> ...
        <tr><td><span>Protein</span> 14g</td><td></td></tr>
      </table>
    </div>
    <div id="ingredient_list"><li>Tofu</li>...</div>
    <p><strong>Allergens*:</strong> Soy, Wheat</p>

The parsers are pure (HTML in, data out) so they are tested against saved pages.
"""

from __future__ import annotations

import re
from datetime import date
from typing import TYPE_CHECKING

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

NUTRITION_URL = "https://dining.ucla.edu/menu-item/"

_ICON_SELECTOR = "img.nutrition-icon, .menu-item-meta-data img[alt]"
_RECIPE_ID = re.compile(r"recipe=(\d+)")
_ALT_SUFFIXES = re.compile(r"\s*(Allergen Icon|Menu Option|food item)$", re.IGNORECASE)

# Nutrition label (lowercased) -> field name on NutritionFacts.
_LABELS = {
    "total fat": "fat_g",
    "saturated fat": "saturated_fat_g",
    "sodium": "sodium_mg",
    "total carbohydrate": "carbs_g",
    "dietary fiber": "fiber_g",
    "sugars": "sugar_g",
    "total sugars": "sugar_g",
    "protein": "protein_g",
}


def _clean_tag(alt: str) -> str:
    return clean_text(_ALT_SUFFIXES.sub("", alt))


def _parse_card(card: Tag, station: str, meal_period: str) -> ParsedItem | None:
    title = card.find("h3")
    name = clean_text(title.get_text()) if title else ""
    if not name:
        return None
    tags = [_clean_tag(img["alt"]) for img in card.select(_ICON_SELECTOR) if img.get("alt")]
    link = card.find("a", href=_RECIPE_ID)
    recipe_id = _RECIPE_ID.search(link["href"]).group(1) if link else None
    return ParsedItem(name, station, meal_period, tags=tags, recipe_id=recipe_id)


def parse_menu(html: str) -> list[ParsedItem]:
    """Every dish on a hall page, tagged with its meal period and station.

    Walks headings and stations in document order: a top-level <h2> that names a meal
    period sets the current period, and each following .meal-station belongs to it.
    """
    soup = BeautifulSoup(html, "html.parser")
    root = soup.select_one("article.entry-content") or soup.find("main") or soup

    items: list[ParsedItem] = []
    current_period: str | None = None
    for el in root.find_all(["h2", "div"]):
        if el.name == "div" and "meal-station" in (el.get("class") or []):
            if current_period is None:
                continue
            heading = el.find("h2")
            station = clean_text(heading.get_text()) if heading else "Other"
            for card in el.select("section.recipe-card"):
                if item := _parse_card(card, station, current_period):
                    items.append(item)
        elif el.name == "h2" and el.find_parent("div", class_="meal-station") is None:
            current_period = meal_period_key(el.get_text(), strict=True) or current_period
    return items


def _labelled_value(strong: Tag) -> str:
    """Text that follows a <strong>Label</strong> inside the same element."""
    parts = [s.get_text() if isinstance(s, Tag) else str(s) for s in strong.next_siblings]
    return clean_text(" ".join(parts)).lstrip(":").strip()


def _find_strong(root: Tag, label: str) -> Tag | None:
    return root.find("strong", string=re.compile(rf"^\s*{label}", re.IGNORECASE))


def parse_nutrition(html: str) -> NutritionFacts:
    soup = BeautifulSoup(html, "html.parser")
    panel = soup.find(id="nutrition") or soup
    facts = NutritionFacts()

    if serving := _find_strong(panel, "Serving Size"):
        # On the live site the rest of the label (Calories, % Daily Value, ...) can follow
        # the serving size in the same element, so keep only the part before it.
        text = re.split(r"\s*Calories", _labelled_value(serving), maxsplit=1)[0]
        facts.serving_size = text.strip() or None
    if calories := panel.select_one(".single-calories"):
        facts.calories = to_number(calories.get_text())

    for cell in panel.select(".nutritive-table td"):
        label_el = cell.find("span")
        if label_el is None:
            continue
        label = clean_text(label_el.get_text()).lower()
        attr = _LABELS.get(label)
        if attr is None or getattr(facts, attr) is not None:
            continue
        setattr(facts, attr, to_number(clean_text(cell.get_text()).lower().removeprefix(label)))

    if ingredient_list := soup.find(id="ingredient_list"):
        facts.ingredients = [clean_text(li.get_text()) for li in ingredient_list.find_all("li")]
    if allergens := _find_strong(soup, "Allergens"):
        # Drop the "* If you have food allergies..." disclaimer that follows the list.
        listed = _labelled_value(allergens).split("*", 1)[0]
        facts.allergens = [a.strip() for a in listed.split(",") if a.strip()]
    return facts


class UclaSource:
    name = "ucla"

    def fetch_menu(self, school: SchoolConfig, hall: HallConfig, on: date) -> list[ParsedItem]:
        return parse_menu(http_get(hall.url, {"date": on.isoformat()}).text)

    def fetch_nutrition(self, school: SchoolConfig, recipe_id: str) -> NutritionFacts | None:
        return parse_nutrition(http_get(NUTRITION_URL, {"recipe": recipe_id}).text)
