"""MyDiningHub (Compass Group's Adobe Commerce GraphQL menus), used by UC Irvine.

Two queries per hall and day:

* ``getLocation`` lists the hall's stations (``commerceAttributes.children``), the meal
  periods (``Commerce_mealPeriods``) and every attribute's options
  (``Commerce_attributesList``), which turn coded values (allergens, diets) into labels.
* ``getLocationRecipes`` (``viewType: DAILY``) per meal period maps stations to product
  SKUs (``locationRecipesMap.stationSkuMap``) and lists the products. Each product has
  ``attributes``: name/value pairs holding nutrition, serving size and diet codes.
"""

from __future__ import annotations

import re
from datetime import date
from typing import TYPE_CHECKING, Any

import requests

from app.sources.base import (
    USER_AGENT,
    NutritionFacts,
    ParsedItem,
    clean_text,
    meal_period_key,
    tags_from_labels,
    to_number,
)

if TYPE_CHECKING:
    from app.schools import HallConfig, SchoolConfig

LOCATION_QUERY = """
query getLocation($locationUrlKey: String!, $sortOrder: Commerce_SortOrderEnum) {
  getLocation(campusUrlKey: "campus", locationUrlKey: $locationUrlKey) {
    commerceAttributes { children { id uid name position } }
  }
  Commerce_mealPeriods(sort_order: $sortOrder) { name id position }
  Commerce_attributesList(entityType: CATALOG_PRODUCT) {
    items { code options { value label } }
  }
}
"""

RECIPES_QUERY = """
query getLocationRecipes(
  $locationUrlKey: String!, $date: String!, $mealPeriod: Int, $viewType: Commerce_MenuViewType!
) {
  getLocationRecipes(
    campusUrlKey: "campus", locationUrlKey: $locationUrlKey, date: $date,
    mealPeriod: $mealPeriod, viewType: $viewType
  ) {
    locationRecipesMap { stationSkuMap { id skus } }
    products { items { sku name attributes { name value } } }
  }
}
"""

# Attribute name patterns -> NutritionFacts fields. Names are matched loosely because the
# platform's attribute codes differ slightly between campuses.
_NUTRIENTS = [
    ("serving_size", r"serving.?size"),
    ("calories", r"^calories$|calorie(?!s.?from)"),
    ("protein_g", r"protein"),
    ("saturated_fat_g", r"sat(urated)?.?fat"),
    ("fat_g", r"^(total.?)?fat"),
    ("carbs_g", r"carb"),
    ("fiber_g", r"fiber|fibre"),
    ("sugar_g", r"sugar"),
    ("sodium_mg", r"sodium"),
]


def _values(value: Any) -> list[str]:
    if isinstance(value, list):
        return [str(v) for v in value]
    return [v.strip() for v in str(value).split(",")] if value is not None else []


def option_labels(location: dict[str, Any]) -> dict[str, dict[str, str]]:
    """attribute code -> {option value -> label}"""
    items = (location.get("Commerce_attributesList") or {}).get("items") or []
    return {
        item["code"]: {o["value"]: o["label"] for o in item.get("options") or []} for item in items
    }


def stations(location: dict[str, Any]) -> dict[int, str]:
    children = (location.get("getLocation") or {}).get("commerceAttributes", {}).get("children")
    return {c["id"]: clean_text(c["name"]) for c in children or []}


def meal_periods(location: dict[str, Any]) -> list[tuple[int, str]]:
    """(id, our meal key) for each meal period the platform knows."""
    periods = []
    for p in sorted(location.get("Commerce_mealPeriods") or [], key=lambda p: p.get("position", 0)):
        if key := meal_period_key(p.get("name", "")):
            periods.append((p["id"], key))
    return periods


def _product(
    product: dict[str, Any], labels: dict[str, dict[str, str]]
) -> tuple[NutritionFacts | None, list[str]]:
    facts = NutritionFacts()
    found = False
    tag_labels: list[str] = []
    for attribute in product.get("attributes") or []:
        name = str(attribute.get("name", "")).lower()
        value = attribute.get("value")
        options = labels.get(attribute.get("name", ""))
        if options:  # coded values such as allergens or diets
            tag_labels += [options.get(v, "") for v in _values(value)]
            if re.search(r"allergen|intoleran", name):
                tag_labels += [f"contains {options.get(v, '')}" for v in _values(value)]
            continue
        for attr, pattern in _NUTRIENTS:
            if re.search(pattern, name) and getattr(facts, attr) is None:
                if attr == "serving_size":
                    facts.serving_size = clean_text(str(value)) or None
                else:
                    setattr(facts, attr, to_number(value))
                    found = found or attr in {"calories", "protein_g"}
                break
    return (facts if found else None), tags_from_labels(tag_labels)


def parse_recipes(
    data: dict[str, Any],
    meal: str,
    station_names: dict[int, str],
    labels: dict[str, dict[str, str]],
) -> list[ParsedItem]:
    recipes = data.get("getLocationRecipes") or {}
    products = {p["sku"]: p for p in ((recipes.get("products") or {}).get("items") or [])}
    station_map = (recipes.get("locationRecipesMap") or {}).get("stationSkuMap") or []
    items = []
    for station in station_map:
        station_name = station_names.get(station["id"], "Menu")
        for sku in station.get("skus") or []:
            product = products.get(sku)
            if not product or not clean_text(product.get("name")):
                continue
            nutrition, tags = _product(product, labels)
            items.append(
                ParsedItem(clean_text(product["name"]), station_name, meal, tags, sku, nutrition)
            )
    return items


class MyDiningHubSource:
    name = "mydininghub"

    def _query(self, school: SchoolConfig, query: str, variables: dict[str, Any]) -> dict:
        params = school.params
        response = requests.post(
            params["endpoint"],
            json={"query": query, "variables": variables},
            headers={
                "User-Agent": USER_AGENT,
                "Origin": params["origin"],
                "Referer": params["origin"] + "/",
                "x-api-key": params["api_key"],
                "store": params["store_view"],
                "magento-store-code": params["store"],
                "magento-website-code": params["store"],
                "magento-store-view-code": params["store_view"],
            },
            timeout=20,
        )
        response.raise_for_status()
        body = response.json()
        if body.get("errors") and not body.get("data"):
            raise RuntimeError(f"MyDiningHub error: {body['errors'][0].get('message')}")
        return body["data"]

    def fetch_menu(self, school: SchoolConfig, hall: HallConfig, on: date) -> list[ParsedItem]:
        key = hall.params["location"]
        location = self._query(school, LOCATION_QUERY, {"locationUrlKey": key, "sortOrder": "ASC"})
        station_names, labels = stations(location), option_labels(location)
        items: list[ParsedItem] = []
        for period_id, meal in meal_periods(location):
            data = self._query(
                school,
                RECIPES_QUERY,
                {
                    "locationUrlKey": key,
                    "date": on.isoformat(),
                    "mealPeriod": period_id,
                    "viewType": "DAILY",
                },
            )
            items += parse_recipes(data, meal, station_names, labels)
        return items

    def fetch_nutrition(self, school: SchoolConfig, recipe_id: str) -> NutritionFacts | None:
        return None  # published with the menu
