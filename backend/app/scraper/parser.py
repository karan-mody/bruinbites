"""Parse a dining.ucla.edu hall page into structured menu data.

This module is pure (HTML in, dataclasses out) so it can be tested against saved pages
without touching the network.

Page layout, as of the 2024+ dining.ucla.edu site:

    <h2>Lunch</h2>                              <- meal period heading
    <div class="meal-station">
      <h2>Harvest</h2>                          <- station name
      <section class="recipe-card">
        <h3><a href="/menu-item/?recipe=1234">Tofu Stir Fry</a></h3>
        <img class="nutrition-icon" alt="Vegan Menu Option">
        <img class="nutrition-icon" alt="Contains Soy Allergen Icon">
      </section>
    </div>
"""

import re
from dataclasses import dataclass, field

from bs4 import BeautifulSoup, Tag

MEAL_PERIODS = {
    "breakfast": "breakfast",
    "brunch": "brunch",
    "lunch": "lunch",
    "lunch / dinner": "lunch_dinner",
    "lunch/dinner": "lunch_dinner",
    "dinner": "dinner",
    "extended dinner": "late_night",
    "late night": "late_night",
    "all day": "all_day",
}

_ICON_SELECTOR = "img.nutrition-icon, .menu-item-meta-data img[alt]"
_RECIPE_ID = re.compile(r"recipe=(\d+)")
_ALT_SUFFIXES = re.compile(r"\s*(Allergen Icon|Menu Option|food item)$", re.IGNORECASE)


@dataclass
class ParsedItem:
    name: str
    station: str
    meal_period: str
    tags: list[str] = field(default_factory=list)
    recipe_id: str | None = None

    @property
    def is_vegan(self) -> bool:
        return "vegan" in {t.lower() for t in self.tags}

    @property
    def is_vegetarian(self) -> bool:
        lowered = {t.lower() for t in self.tags}
        return "vegetarian" in lowered or "vegan" in lowered


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def _clean_tag(alt: str) -> str:
    return _clean(_ALT_SUFFIXES.sub("", alt))


def _meal_period_key(heading: str) -> str | None:
    return MEAL_PERIODS.get(_clean(heading).lower())


def _parse_card(card: Tag, station: str, meal_period: str) -> ParsedItem | None:
    title = card.find("h3")
    if title is None:
        return None
    name = _clean(title.get_text())
    if not name:
        return None

    tags = [_clean_tag(img["alt"]) for img in card.select(_ICON_SELECTOR) if img.get("alt")]
    link = card.find("a", href=_RECIPE_ID)
    recipe_id = _RECIPE_ID.search(link["href"]).group(1) if link else None
    return ParsedItem(name, station, meal_period, tags=tags, recipe_id=recipe_id)


def parse_menu(html: str) -> list[ParsedItem]:
    """Return every menu item on the page, tagged with its meal period and station.

    Walks headings and stations in document order: a top-level <h2> that names a meal
    period sets the current period, and each following .meal-station belongs to it.
    """
    soup = BeautifulSoup(html, "html.parser")
    root = soup.select_one("article.entry-content") or soup.find("main") or soup

    items: list[ParsedItem] = []
    current_period: str | None = None

    for el in root.find_all(["h2", "div"]):
        classes = el.get("class") or []
        if el.name == "div" and "meal-station" in classes:
            if current_period is None:
                continue
            station_heading = el.find("h2")
            station = _clean(station_heading.get_text()) if station_heading else "Other"
            for card in el.select("section.recipe-card"):
                item = _parse_card(card, station, current_period)
                if item:
                    items.append(item)
        elif el.name == "h2" and el.find_parent("div", class_="meal-station") is None:
            period = _meal_period_key(el.get_text())
            if period:
                current_period = period

    return items
