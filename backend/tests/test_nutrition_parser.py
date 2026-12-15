from pathlib import Path

from app.sources.ucla import parse_nutrition

FIXTURE = Path(__file__).parent / "fixtures" / "nutrition_tofu_bowl.html"


def test_parses_serving_size_and_calories():
    facts = parse_nutrition(FIXTURE.read_text())
    assert facts.serving_size == "1 1/2 cup"
    assert facts.calories == 412


def test_parses_macros():
    facts = parse_nutrition(FIXTURE.read_text())
    assert facts.protein_g == 21.6
    assert facts.carbs_g == 49.5
    assert facts.fat_g == 14.2
    assert facts.saturated_fat_g == 1.9
    assert facts.fiber_g == 5.1
    assert facts.sugar_g == 7.3
    assert facts.sodium_mg == 688
    assert facts.has_macros


def test_parses_ingredients_and_allergens():
    facts = parse_nutrition(FIXTURE.read_text())
    assert "Shiitake Mushrooms" in facts.ingredients
    assert facts.allergens == ["Soy", "Wheat", "Gluten"]


def test_missing_values_stay_none():
    facts = parse_nutrition("<div id='nutrition'><p class='single-calories'>Calories 90</p></div>")
    assert facts.calories == 90
    assert facts.protein_g is None
    assert not facts.has_macros
    assert facts.ingredients == []


def test_live_layout_keeps_serving_size_and_allergens_short():
    # The live page puts the whole label in one element after "Serving Size", and a
    # disclaimer after the allergen list. Both overflowed their Postgres columns.
    html = (
        "<div id='nutrition'><p><strong>Serving Size</strong> 10oz Calories138 "
        "% Daily Value*Total Fat1.11g1%</p></div>"
        "<p><strong>Allergens:</strong> Dairy, Soy * If you have food allergies, it is best "
        "to avoid foods cooked in our deep fryers.</p>"
    )
    facts = parse_nutrition(html)
    assert facts.serving_size == "10oz"
    assert facts.allergens == ["Dairy", "Soy"]
