"""Parse a dish's nutrition page (dining.ucla.edu/menu-item/?recipe=<id>).

Like the menu parser, this is pure: HTML in, a dataclass out.

Page layout:

    <div id="nutrition">
      <p><strong>Serving Size</strong> 1 cup</p>
      <p class="single-calories">Calories 250</p>
      <table class="nutritive-table">
        <tr class="nutritive-table-section"><td><span>Total Fat</span> 8g</td><td>10%</td></tr>
        <tr class="nutritive-table-detail"><td><span>Saturated Fat</span> 1g</td>...</tr>
        ...
        <tr class="nutritive-table-section"><td><span>Protein</span> 14g</td>...</tr>
      </table>
    </div>
    <div id="ingredient_list"><li>Tofu</li>...</div>
    <p><strong>Allergens*:</strong> Soy, Wheat</p>
"""

import re
from dataclasses import dataclass, field

from bs4 import BeautifulSoup, Tag

_NUMBER = re.compile(r"(\d+(?:\.\d+)?)")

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

    @property
    def has_macros(self) -> bool:
        return self.protein_g is not None and self.calories is not None


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def _number(text: str) -> float | None:
    match = _NUMBER.search(text)
    return float(match.group(1)) if match else None


def _labelled_value(strong: Tag) -> str:
    """Text that follows a <strong>Label</strong> inside the same element."""
    parts = []
    for sibling in strong.next_siblings:
        parts.append(sibling.get_text() if isinstance(sibling, Tag) else str(sibling))
    return _clean(" ".join(parts)).lstrip(":").strip()


def _find_strong(root: Tag, label: str) -> Tag | None:
    pattern = re.compile(rf"^\s*{label}", re.IGNORECASE)
    return root.find("strong", string=pattern)


def parse_nutrition(html: str) -> NutritionFacts:
    soup = BeautifulSoup(html, "html.parser")
    panel = soup.find(id="nutrition") or soup
    facts = NutritionFacts()

    serving = _find_strong(panel, "Serving Size")
    if serving:
        facts.serving_size = _labelled_value(serving) or None

    calories = panel.select_one(".single-calories")
    if calories:
        facts.calories = _number(calories.get_text())

    for cell in panel.select(".nutritive-table td"):
        label_el = cell.find("span")
        if label_el is None:
            continue
        label = _clean(label_el.get_text()).lower()
        attr = _LABELS.get(label)
        if attr is None or getattr(facts, attr) is not None:
            continue
        amount_text = _clean(cell.get_text()).lower().removeprefix(label)
        setattr(facts, attr, _number(amount_text))

    ingredient_list = soup.find(id="ingredient_list")
    if ingredient_list:
        facts.ingredients = [_clean(li.get_text()) for li in ingredient_list.find_all("li")]

    allergens = _find_strong(soup, "Allergens")
    if allergens:
        facts.allergens = [a.strip() for a in _labelled_value(allergens).split(",") if a.strip()]

    return facts
