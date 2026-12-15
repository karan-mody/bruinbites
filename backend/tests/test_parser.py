import pytest

from app.schools import HALLS, get_hall
from app.sources.ucla import parse_menu


def test_parses_all_meals_and_items(sample_html):
    items = parse_menu(sample_html)
    assert {i.meal_period for i in items} == {"breakfast", "lunch", "dinner"}
    assert len(items) == 27


def test_item_has_station_meal_and_recipe_id(sample_html):
    items = {i.name: i for i in parse_menu(sample_html)}
    tofu = items["Lemongrass Tofu Bowl"]
    assert tofu.station == "Harvest"
    assert tofu.meal_period == "lunch"
    assert tofu.recipe_id is not None


def test_dietary_tags_are_cleaned(sample_html):
    items = {i.name: i for i in parse_menu(sample_html)}
    assert items["Lemongrass Tofu Bowl"].tags == ["Vegan", "Contains Soy"]


def test_vegetarian_and_vegan_flags(sample_html):
    items = {i.name: i for i in parse_menu(sample_html)}
    assert items["Lemongrass Tofu Bowl"].is_vegan
    assert items["Lemongrass Tofu Bowl"].is_vegetarian  # vegan implies vegetarian
    assert items["Cheese Pizza"].is_vegetarian
    assert not items["Cheese Pizza"].is_vegan
    assert not items["Grass-Fed Bison Burger"].is_vegetarian


def test_ignores_non_menu_headings():
    html = """
    <main>
      <h2>Icon Legend</h2>
      <div class="meal-station"><h2>Harvest</h2>
        <section class="recipe-card"><h3>Orphan Dish</h3></section>
      </div>
      <h2>Lunch</h2>
      <div class="meal-station"><h2>Harvest</h2>
        <section class="recipe-card"><h3>Real Dish</h3></section>
      </div>
    </main>
    """
    assert [i.name for i in parse_menu(html)] == ["Real Dish"]


def test_empty_page_returns_no_items():
    assert parse_menu("<html><body><p>Closed today</p></body></html>") == []


def test_unknown_hall_raises():
    with pytest.raises(ValueError, match="Unknown dining hall"):
        get_hall("not-a-hall")


def test_takeout_meal_periods():
    html = """
    <main>
      <h2>All Day</h2>
      <div class="meal-station"><h2>Bowls</h2>
        <section class="recipe-card"><h3>Tofu Bowl</h3></section></div>
      <h2>Lunch / Dinner</h2>
      <div class="meal-station"><h2>Grill</h2>
        <section class="recipe-card"><h3>Veggie Burger</h3></section></div>
    </main>
    """
    assert [(i.name, i.meal_period) for i in parse_menu(html)] == [
        ("Tofu Bowl", "all_day"),
        ("Veggie Burger", "lunch_dinner"),
    ]


def test_every_ucla_hall_has_a_dining_ucla_url():
    for hall in (h for h in HALLS.values() if h.school == "ucla"):
        assert hall.url.startswith("https://dining.ucla.edu/")
        assert hall.kind in {"residential", "takeout"}
