"""Menu source plug-ins, tested against synthetic pages shaped like each system's real ones."""

import json
from datetime import date
from pathlib import Path

import pytest
from sqlalchemy import select

from app.ingest import save_menu, sync_halls
from app.models import MenuItem
from app.schools import get_hall, get_school
from app.sources import bonappetit, foodpro, nutrislice
from app.sources.bonappetit import BonAppetitSource
from app.sources.foodpro import FoodProSource
from app.sources.nutrislice import NutrisliceSource

FIXTURES = Path(__file__).parent / "fixtures" / "sources"
DAY = date(2026, 12, 16)


def fixture(name: str) -> str:
    return (FIXTURES / name).read_text()


class FakeResponse:
    def __init__(self, text: str, url: str = "https://menus.example.edu/shortmenu.aspx"):
        self.text = text
        self.url = url

    def json(self):
        return json.loads(self.text)


# --- FoodPro -----------------------------------------------------------------------------


def test_foodpro_linked_short_menu():
    items = foodpro.parse_menu_page(fixture("foodpro_linked_shortmenu.html"))
    assert [(i.name, i.meal_period, i.station) for i in items] == [
        ("Tofu Scramble", "breakfast", "Hot Line"),
        ("Turkey Sausage", "breakfast", "Hot Line"),
        ("Paneer Tikka Masala", "dinner", "Global"),
        ("Black Bean Burger", "dinner", "Grill"),
    ]
    tofu, sausage, paneer, burger = items
    assert tofu.recipe_id == "100101*3"
    assert tofu.tags == ["Vegan", "Contains Soy"] and tofu.is_vegan
    assert sausage.tags == [] and not sausage.is_vegetarian
    assert paneer.is_vegetarian and not paneer.is_vegan
    assert "Contains Milk" in paneer.tags
    assert burger.tags == ["Vegan", "Contains Wheat"]


def test_foodpro_unlinked_short_menu_reads_icon_file_names():
    items = foodpro.parse_menu_page(fixture("foodpro_unlinked_shortmenu.html"))
    assert [(i.name, i.meal_period, i.station, i.recipe_id) for i in items] == [
        ("Oatmeal Bar", "breakfast", "Breakfast", None),
        ("Lentil Shepherd's Pie", "dinner", "Entrees", None),
    ]
    assert items[0].is_vegan
    assert items[1].tags == ["Vegetarian", "Contains Milk"]


def test_foodpro_long_menu_links():
    links = foodpro.long_menu_links(
        fixture("foodpro_unlinked_shortmenu.html"), "https://menus.example.edu/shortmenu.aspx"
    )
    assert [meal for meal, _ in links] == ["breakfast", "dinner"]
    assert links[1][1].startswith("https://menus.example.edu/longmenu.aspx?")


def test_foodpro_label():
    facts = foodpro.parse_label(fixture("foodpro_label.html"))
    assert facts.serving_size == "1 cup"
    assert (facts.calories, facts.protein_g, facts.carbs_g, facts.fat_g) == (410, 21, 28, 22)
    assert (facts.saturated_fat_g, facts.fiber_g, facts.sugar_g, facts.sodium_mg) == (
        11,
        4,
        9,
        780,
    )
    assert facts.ingredients[0] == "Paneer (Milk)"
    assert facts.allergens == ["Milk"]


def test_foodpro_source_uses_short_menu_links(monkeypatch):
    calls = []

    def fake_get(url, params=None):
        calls.append((url, params))
        return FakeResponse(fixture("foodpro_linked_shortmenu.html"))

    monkeypatch.setattr(foodpro, "http_get", fake_get)
    items = FoodProSource().fetch_menu(get_school("ucr"), get_hall("ucr-lothian"), DAY)
    assert len(items) == 4
    url, params = calls[0]
    assert url == "https://foodpro.ucr.edu/foodpro/shortmenu.aspx"
    assert params["locationNum"] == "02" and params["dtdate"] == "12/16/2026"
    assert len(calls) == 1  # no long menu needed


def test_foodpro_source_falls_back_to_long_menus(monkeypatch):
    pages = {
        "shortmenu.aspx": "foodpro_unlinked_shortmenu.html",
        "mealName=Breakfast": "foodpro_longmenu_breakfast.html",
        "mealName=Dinner": "foodpro_longmenu_dinner.html",
    }

    def fake_get(url, params=None):
        page = next(name for key, name in pages.items() if key in url)
        return FakeResponse(fixture(page), url="https://nutrition.sa.ucsc.edu/shortmenu.aspx")

    monkeypatch.setattr(foodpro, "http_get", fake_get)
    items = FoodProSource().fetch_menu(get_school("ucsc"), get_hall("ucsc-nine-lewis"), DAY)
    assert [(i.name, i.meal_period, i.recipe_id) for i in items] == [
        ("Oatmeal Bar", "breakfast", "300101*1"),
        ("Lentil Shepherd's Pie", "dinner", "300301*1"),
        ("Split Pea Soup", "dinner", "300302*1"),
    ]


def test_foodpro_source_fetches_labels(monkeypatch):
    seen = {}

    def fake_get(url, params=None):
        seen.update(url=url, params=params)
        return FakeResponse(fixture("foodpro_label.html"))

    monkeypatch.setattr(foodpro, "http_get", fake_get)
    facts = FoodProSource().fetch_nutrition(get_school("ucsc"), "200201*1")
    assert facts.protein_g == 21
    assert seen == {
        "url": "https://nutrition.sa.ucsc.edu/label.aspx",
        "params": {"RecNumAndPort": "200201*1"},
    }


# --- Bon Appétit ---------------------------------------------------------------------------


def test_bon_appetit_day_page():
    items = bonappetit.parse_day(fixture("bonappetit_day.html"))
    assert [(i.name, i.meal_period, i.station) for i in items] == [
        ("Greek Yogurt Parfait", "breakfast", "Breakfast"),
        ("Tofu Banh Mi Bowl", "dinner", "Grill"),
        ("Carved Turkey", "dinner", "Carvery"),
    ]
    parfait, bowl, turkey = items
    assert bowl.recipe_id == "501" and bowl.is_vegan and "Contains Soy" in bowl.tags
    assert bowl.nutrition.serving_size == "12.5 oz"
    assert (bowl.nutrition.calories, bowl.nutrition.protein_g, bowl.nutrition.sodium_mg) == (
        480,
        24,
        910,
    )
    assert bowl.nutrition.sugar_g == 0.5  # "< 1"
    assert parfait.is_vegetarian and parfait.nutrition.protein_g == 15
    assert turkey.nutrition is None and turkey.tags == []


def test_bon_appetit_page_without_menu():
    assert bonappetit.parse_day("<html><body>Closed today</body></html>") == []


def test_bon_appetit_source_builds_day_url(monkeypatch):
    seen = []
    monkeypatch.setattr(
        bonappetit,
        "http_get",
        lambda url, params=None: seen.append(url) or FakeResponse(fixture("bonappetit_day.html")),
    )
    items = BonAppetitSource().fetch_menu(get_school("scripps"), get_hall("scripps-malott"), DAY)
    assert len(items) == 3
    assert seen == ["https://scripps.cafebonappetit.com/cafe/malott-dining-commons/2026-12-16/"]
    assert BonAppetitSource().fetch_nutrition(get_school("scripps"), "501") is None


# --- Nutrislice ----------------------------------------------------------------------------


def test_nutrislice_week():
    data = json.loads(fixture("nutrislice_week.json"))
    items = nutrislice.parse_week(data, DAY, "lunch")
    assert [(i.name, i.station, i.meal_period) for i in items] == [
        ("Chickpea Curry", "Entrees", "lunch"),
        ("Cheese Quesadilla", "Grill", "lunch"),
    ]
    curry, quesadilla = items
    assert curry.recipe_id == "7001" and curry.is_vegan
    assert curry.nutrition.serving_size == "1 cup"
    assert curry.nutrition.ingredients == ["Chickpeas", "Coconut Milk", "Tomato"]
    assert (curry.nutrition.protein_g, curry.nutrition.fiber_g) == (16, 11)
    assert quesadilla.tags == ["Vegetarian", "Contains Milk"]
    assert quesadilla.nutrition.serving_size is None
    assert nutrislice.parse_week(data, date(2026, 12, 20), "lunch") == []


def test_nutrislice_source_reads_each_meal(monkeypatch):
    from app.schools import HallConfig, SchoolConfig

    school = SchoolConfig(
        "demo", "Demo U", "Demo", "nutrislice", ("demo.edu",), params={"district": "demou"}
    )
    hall = HallConfig(
        "demo-commons",
        "Commons",
        "https://demou.nutrislice.com/",
        params={"school": "commons", "menu_types": {"lunch": "lunch", "dinner": "dinner"}},
    )
    urls = []

    def fake_get(url, params=None):
        urls.append(url)
        return FakeResponse(fixture("nutrislice_week.json"))

    monkeypatch.setattr(nutrislice, "http_get", fake_get)
    items = NutrisliceSource().fetch_menu(school, hall, DAY)
    assert [i.meal_period for i in items] == ["lunch", "lunch", "dinner", "dinner"]
    assert urls[0] == (
        "https://demou.api.nutrislice.com/menu/api/weeks/school/commons/menu-type/lunch/2026/12/16/"
    )


# --- Saving inline nutrition ---------------------------------------------------------------


def test_inline_nutrition_is_saved_with_the_menu(session):
    sync_halls(session)
    items = bonappetit.parse_day(fixture("bonappetit_day.html"))
    save_menu(session, get_hall("cmc-collins"), DAY, items)
    bowl = session.scalars(select(MenuItem).where(MenuItem.recipe_id == "501")).one()
    assert bowl.school_slug == "cmc"
    assert bowl.protein_g == 24 and bowl.protein_source == "nutrition"
    assert bowl.is_vegan


@pytest.mark.parametrize("slug", ["cmc", "scripps", "pitzer"])
def test_claremont_students_share_all_three_halls(slug):
    from app.schools import hall_slugs_for

    assert set(hall_slugs_for(slug)) == {"cmc-collins", "scripps-malott", "pitzer-mcconnell"}
    assert hall_slugs_for(slug)[0] == get_school(slug).halls[0].slug
