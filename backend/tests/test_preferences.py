import pytest

from app.models import MenuItem
from app.preferences import Diet, Preferences, item_allergens, normalize_allergen, parse_preferences


def dish(name="Tofu Bowl", vegetarian=True, vegan=True, tags="", allergens="", ingredients=""):
    return MenuItem(
        name=name,
        is_vegetarian=vegetarian,
        is_vegan=vegan,
        tags=tags,
        allergens=allergens,
        ingredients=ingredients,
    )


@pytest.mark.parametrize(
    ("label", "key"),
    [
        ("Contains Milk", "milk"),
        ("Dairy", "milk"),
        ("Tree Nuts", "tree_nuts"),
        ("tree_nuts", "tree_nuts"),
        ("Crustacean Shellfish", "shellfish"),
        ("Vegan", None),
    ],
)
def test_normalize_allergen(label, key):
    assert normalize_allergen(label) == key


def test_allergens_come_from_menu_icons_and_nutrition_page():
    item = dish(tags="Vegan,Contains Soy", allergens="Wheat,Gluten")
    assert item_allergens(item) == {"soy", "wheat", "gluten"}


def test_diet_filter():
    pizza = dish("Cheese Pizza", vegan=False)
    chicken = dish("Chicken Bowl", vegetarian=False, vegan=False)
    assert Preferences(Diet.VEGETARIAN).allows(pizza)
    assert not Preferences(Diet.VEGETARIAN).allows(chicken)
    assert not Preferences(Diet.VEGAN).allows(pizza)
    assert Preferences(Diet.ANY).allows(chicken)


def test_avoids_allergens():
    item = dish(tags="Contains Soy")
    assert not Preferences(avoid=frozenset({"soy"})).allows(item)
    assert Preferences(avoid=frozenset({"milk"})).allows(item)


def test_excludes_words_in_name_or_ingredients():
    item = dish("Lemongrass Tofu Bowl", ingredients="Tofu\nShiitake Mushrooms")
    assert not Preferences(exclude=("mushroom",)).allows(item)
    assert not Preferences(exclude=("LEMONGRASS",)).allows(item)
    assert Preferences(exclude=("olive",)).allows(item)


def test_parse_preferences_accepts_repeated_and_comma_separated_values():
    prefs = parse_preferences("vegan", ["milk,Tree Nuts", "soy"], ["mushroom, olive"])
    assert prefs.diet is Diet.VEGAN
    assert prefs.avoid == {"milk", "tree_nuts", "soy"}
    assert prefs.exclude == ("mushroom", "olive")


@pytest.mark.parametrize(("diet", "avoid"), [("keto", []), ("any", ["kryptonite"])])
def test_parse_preferences_rejects_unknown_values(diet, avoid):
    with pytest.raises(ValueError):
        parse_preferences(diet, avoid, [])
