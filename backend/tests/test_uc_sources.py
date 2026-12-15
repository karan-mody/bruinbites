"""Menu readers for the remaining UC campuses, tested against synthetic sample pages shaped
like each campus's real ones."""

import json
from datetime import date, timedelta
from pathlib import Path

import pytest

from app.schools import get_hall, get_school, hall_slugs_for
from app.sources import berkeley, mydininghub, ucdavis, ucsb, ucsd
from app.sources.base import nutrition_from_text, tags_from_labels

FIXTURES = Path(__file__).parent / "fixtures" / "sources"


def fixture(name: str) -> str:
    return (FIXTURES / name).read_text()


class FakeResponse:
    def __init__(self, text: str):
        self.text = text


def summary(items):
    return [(i.name, i.meal_period, i.station) for i in items]


# --- Shared helpers ------------------------------------------------------------------------


def test_tags_from_labels():
    assert tags_from_labels(["Vegan Option", "contains Soybeans", "Halal", "Gluten-Free"]) == [
        "Vegan",
        "Contains Soy",
    ]
    assert tags_from_labels(["vegetarian", "contains Tree Nuts", "w/ nuts"]) == [
        "Vegetarian",
        "Contains Tree Nuts",
    ]


def test_nutrition_from_text_ignores_calories_from_fat():
    facts = nutrition_from_text("Calories 410 Calories from Fat 90 Total Fat 22g Protein 21g")
    assert (facts.calories, facts.fat_g, facts.protein_g) == (410, 22, 21)


# --- UC Berkeley ---------------------------------------------------------------------------


def test_berkeley_menus():
    items = berkeley.parse_menus(fixture("berkeley_menus.html"), "Crossroads")
    assert summary(items) == [
        ("Tofu Teriyaki Bowl", "lunch", "Center Plate"),
        ("Halal Jerk Baked Chicken Thigh", "lunch", "Center Plate"),
        ("Baked Ziti", "lunch", "Pasta"),
        ("Black Bean Burger", "dinner", "Menu"),
    ]
    tofu, chicken, ziti, _ = items
    assert tofu.tags == ["Vegan", "Contains Soy"]
    assert chicken.tags == [] and not chicken.is_vegetarian
    assert ziti.is_vegetarian and "Contains Milk" in ziti.tags
    assert summary(berkeley.parse_menus(fixture("berkeley_menus.html"), "foothill")) == [
        ("Lentil Soup", "lunch", "Menu")
    ]


def test_berkeley_only_has_today(monkeypatch):
    monkeypatch.setattr(berkeley, "campus_today", lambda: date(2026, 12, 15))
    monkeypatch.setattr(
        berkeley, "http_get", lambda url: FakeResponse(fixture("berkeley_menus.html"))
    )
    source, school, hall = berkeley.BerkeleySource(), get_school("ucb"), get_hall("ucb-crossroads")
    assert len(source.fetch_menu(school, hall, date(2026, 12, 15))) == 4
    assert source.fetch_menu(school, hall, date(2026, 12, 16)) == []


# --- UC Davis ------------------------------------------------------------------------------


def test_davis_week_page_picks_the_day():
    monday = ucdavis.parse_week(fixture("ucdavis_week.html"), date(2026, 12, 14))
    assert summary(monday) == [
        ("Tofu Scramble", "lunch", "Yellow"),
        ("Turkey Meatballs", "lunch", "Yellow"),
        ("Paneer Curry", "dinner", "Red"),
    ]
    tofu, meatballs, paneer = monday
    assert tofu.is_vegan and "Contains Soy" in tofu.tags
    assert tofu.nutrition.serving_size == "6 oz"
    assert (tofu.nutrition.calories, tofu.nutrition.protein_g, tofu.nutrition.fat_g) == (
        210.5,
        18.2,
        11,
    )
    assert tofu.nutrition.ingredients == ["Tofu", "Bell Pepper", "Onion", "Turmeric"]
    assert meatballs.nutrition.allergens == ["Eggs", "Wheat"] and not meatballs.is_vegetarian
    assert paneer.is_vegetarian and not paneer.is_vegan

    tuesday = ucdavis.parse_week(fixture("ucdavis_week.html"), date(2026, 12, 15))
    assert summary(tuesday) == [("Lentil Stew", "lunch", "Yellow")]
    assert tuesday[0].nutrition.allergens == []
    assert ucdavis.parse_week(fixture("ucdavis_week.html"), date(2026, 12, 16)) == []


# --- UC Santa Barbara ----------------------------------------------------------------------


def test_ucsb_week_page_reads_one_day_column():
    items = ucsb.parse_week(fixture("ucsb_week.html"), date(2026, 12, 15))
    assert summary(items) == [
        ("Tofu Scramble", "breakfast", "Greens & Grains"),
        ("Pesto Pizza", "dinner", "The Brick"),
        ("Pepperoni Pizza", "dinner", "The Brick"),
        ("Chicken Tikka", "dinner", "International"),
    ]
    assert items[0].is_vegan
    assert items[1].tags == ["Vegetarian", "Contains Tree Nuts"]
    assert items[2].tags == []
    monday = ucsb.parse_week(fixture("ucsb_week.html"), date(2026, 12, 14))
    assert [i.name for i in monday][:2] == ["Oatmeal", "Yogurt Parfait"]
    assert ucsb.parse_week(fixture("ucsb_week.html"), date(2026, 12, 20)) == []


# --- UC San Diego --------------------------------------------------------------------------


def test_ucsd_venue_page():
    items = ucsd.parse_venue(fixture("ucsd_venue.html"))
    assert summary(items) == [
        ("Breakfast Burrito", "breakfast", "Grill"),
        ("Tofu Banh Mi", "lunch", "Plant Based"),
        ("Seitan Wrap", "lunch", "Plant Based"),
        ("Breakfast Burrito", "lunch", "Grill"),
    ]
    assert (
        items[1].recipe_id
        == "/dining/apps/diningservices/Restaurants/nutritionfacts2/2001?recId=2001"
    )
    assert items[1].is_vegan


def test_ucsd_nutrition_page():
    facts = ucsd.parse_nutrition(fixture("ucsd_nutrition.html"))
    assert facts.serving_size == "1 sandwich"
    assert (facts.calories, facts.protein_g, facts.fat_g, facts.carbs_g) == (480, 24, 17, 55)
    assert (facts.sodium_mg, facts.fiber_g, facts.sugar_g) == (910, 6, 8)
    assert facts.allergens == ["Soy", "Wheat"]
    assert facts.diet_tags == ["Vegan"]


def test_ucsd_asks_for_days_ahead(monkeypatch):
    today = date(2026, 12, 15)
    seen = []
    monkeypatch.setattr(ucsd, "campus_today", lambda: today)
    monkeypatch.setattr(
        ucsd,
        "http_get",
        lambda url, params=None: seen.append(params) or FakeResponse(fixture("ucsd_venue.html")),
    )
    source, school, hall = ucsd.UCSDSource(), get_school("ucsd"), get_hall("ucsd-64-degrees")
    assert len(source.fetch_menu(school, hall, today + timedelta(days=2))) == 4
    assert seen[0] == {"locId": "2", "subLocNum": "00", "locDetID": "37", "dayNum": "2"}
    assert source.fetch_menu(school, hall, today + timedelta(days=8)) == []


# --- UC Irvine (MyDiningHub) ---------------------------------------------------------------


def test_mydininghub_location_and_recipes():
    location = json.loads(fixture("mydininghub_location.json"))
    assert mydininghub.meal_periods(location) == [(1, "breakfast"), (3, "dinner")]
    items = mydininghub.parse_recipes(
        json.loads(fixture("mydininghub_recipes.json")),
        "dinner",
        mydininghub.stations(location),
        mydininghub.option_labels(location),
    )
    assert summary(items) == [
        ("Cheese Omelet", "dinner", "Grill"),
        ("Tofu Power Bowl", "dinner", "Vegan Station"),
    ]
    omelet, bowl = items
    assert bowl.recipe_id == "SKU-TOFU"
    assert bowl.tags == ["Contains Soy", "Vegan"]
    n = bowl.nutrition
    assert (n.serving_size, n.calories, n.protein_g, n.carbs_g, n.fat_g) == (
        "1 bowl",
        450,
        27,
        48,
        16,
    )
    assert (n.saturated_fat_g, n.fiber_g, n.sodium_mg) == (2, 9, 620)
    assert omelet.is_vegetarian and {"Contains Eggs", "Contains Milk"} <= set(omelet.tags)


def test_mydininghub_source_queries_each_meal(monkeypatch):
    calls = []

    def fake_query(self, school, query, variables):
        calls.append(variables)
        name = "location" if "getLocation(" in query else "recipes"
        return json.loads(fixture(f"mydininghub_{name}.json"))

    monkeypatch.setattr(mydininghub.MyDiningHubSource, "_query", fake_query)
    items = mydininghub.MyDiningHubSource().fetch_menu(
        get_school("uci"), get_hall("uci-anteatery"), date(2026, 12, 15)
    )
    assert [i.meal_period for i in items] == ["breakfast", "breakfast", "dinner", "dinner"]
    assert calls[1] == {
        "locationUrlKey": "the-anteatery",
        "date": "2026-12-15",
        "mealPeriod": 1,
        "viewType": "DAILY",
    }


# --- Registry ------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("school", "domain", "halls"),
    [
        ("ucb", "berkeley.edu", 4),
        ("ucd", "ucdavis.edu", 4),
        ("uci", "uci.edu", 2),
        ("ucsd", "ucsd.edu", 9),
        ("ucsb", "ucsb.edu", 4),
    ],
)
def test_every_uc_is_registered(school, domain, halls):
    config = get_school(school)
    assert domain in config.email_domains
    assert len(hall_slugs_for(school)) == halls


def test_diet_from_a_nutrition_page_marks_the_dish(session):
    from sqlalchemy import select

    from app.ingest import save_menu, save_nutrition, sync_halls
    from app.models import MenuItem

    sync_halls(session)
    items = [i for i in ucsd.parse_venue(fixture("ucsd_venue.html")) if i.name == "Seitan Wrap"]
    save_menu(session, get_hall("ucsd-64-degrees"), date(2026, 12, 15), items)
    wrap = session.scalars(select(MenuItem).where(MenuItem.name == "Seitan Wrap")).one()
    assert not wrap.is_vegetarian
    save_nutrition(session, wrap, ucsd.parse_nutrition(fixture("ucsd_nutrition.html")))
    assert wrap.is_vegan and wrap.is_vegetarian and wrap.protein_source == "nutrition"
