import pytest

from app.combos import Combo, Dish, RankBy, top_combos

DISHES = [
    Dish("Tempeh Skewers", "Grill", 17, is_vegan=True),
    Dish("Paneer Salad", "Farmstand", 14),
    Dish("Chana Masala", "Harvest", 10, is_vegan=True),
    Dish("Lentil Soup", "Soup", 12, is_vegan=True),
    Dish("Brown Rice", "Harvest", 4, is_vegan=True),
    Dish("Margherita Pizza", "Pizza", 11),
]


def test_best_combo_is_highest_protein_with_distinct_stations():
    best = top_combos(DISHES, size=3, limit=1)[0]
    assert {d.name for d in best.dishes} == {"Tempeh Skewers", "Paneer Salad", "Lentil Soup"}
    assert best.total_protein_g == 43


def test_dishes_in_a_combo_come_from_different_stations():
    for combo in top_combos(DISHES, size=3, limit=3):
        stations = [d.station for d in combo.dishes]
        assert len(stations) == len(set(stations))


def test_combos_are_sorted_and_diverse():
    combos = top_combos(DISHES, size=3, limit=3, max_shared=1)
    totals = [c.total_protein_g for c in combos]
    assert totals == sorted(totals, reverse=True)
    for i, a in enumerate(combos):
        for b in combos[i + 1 :]:
            shared = {d.name for d in a.dishes} & {d.name for d in b.dishes}
            assert len(shared) <= 1


def test_combo_is_vegan_only_if_every_dish_is():
    combos = top_combos(DISHES, size=2, limit=10, max_shared=2)
    for combo in combos:
        assert combo.is_vegan == all(d.is_vegan for d in combo.dishes)


def test_size_shrinks_when_there_are_too_few_stations():
    combos = top_combos([Dish("A", "Grill", 5), Dish("B", "Grill", 3)], size=3, limit=3)
    assert [len(c.dishes) for c in combos] == [1, 1]


def test_duplicate_dish_names_are_counted_once():
    dishes = [Dish("Tofu", "Grill", 14), Dish("Tofu", "Harvest", 14), Dish("Rice", "Sides", 3)]
    best = top_combos(dishes, size=2, limit=1)[0]
    assert [d.name for d in best.dishes] == ["Tofu", "Rice"]


def test_empty_menu_returns_no_combos():
    assert top_combos([], size=3, limit=3) == []


def test_invalid_arguments_raise():
    with pytest.raises(ValueError):
        top_combos(DISHES, size=0)


def _full(name, station, protein, calories, carbs, fat, **kw):
    return Dish(name, station, protein, calories=calories, carbs_g=carbs, fat_g=fat, **kw)


MACRO_DISHES = [
    _full("Tempeh", "Grill", 22, 310, 18, 16, fiber_g=6, sodium_mg=450),
    _full("Lentil Soup", "Soup", 12, 190, 30, 3, fiber_g=10, sodium_mg=560),
    _full("Paneer Salad", "Farmstand", 18, 330, 14, 22, fiber_g=4, sodium_mg=610),
    _full("Tofu Scramble", "Harvest", 17, 210, 9, 12, fiber_g=3, sodium_mg=420),
    _full("Mac and Cheese", "Pasta", 16, 520, 60, 24, fiber_g=2, sodium_mg=900),
]


def test_macro_totals_and_calorie_split():
    combo = Combo((MACRO_DISHES[0], MACRO_DISHES[1]))
    macros = combo.macros
    assert (macros.calories, macros.protein_g, macros.carbs_g, macros.fat_g) == (500, 34, 48, 19)
    assert (macros.fiber_g, macros.sodium_mg) == (16, 1010)
    assert macros.complete
    split = macros.calorie_split()
    # protein 136 kcal, carbs 192 kcal, fat 171 kcal -> 499 kcal from macros
    assert split == {"protein": 27.3, "carbs": 38.5, "fat": 34.3}


def test_missing_nutrition_marks_totals_incomplete():
    combo = Combo((MACRO_DISHES[0], Dish("Estimated Dish", "Other", 10)))
    assert not combo.macros.complete
    assert combo.macros.calorie_split() is None
    assert combo.protein_per_100_kcal is None


def test_rank_by_lean_prefers_protein_per_calorie():
    best = top_combos(MACRO_DISHES, size=2, limit=1, rank_by=RankBy.LEAN)[0]
    assert {d.name for d in best.dishes} == {"Tofu Scramble", "Tempeh"}
    assert "Mac and Cheese" not in {d.name for d in best.dishes}


def test_max_calories_limits_combos():
    combos = top_combos(MACRO_DISHES, size=3, limit=5, max_shared=2, max_calories=750)
    assert combos
    assert all(c.macros.calories <= 750 for c in combos)


def test_max_calories_skips_dishes_without_calorie_data():
    dishes = [*MACRO_DISHES[:2], Dish("Mystery Bowl", "Other", 30)]
    combos = top_combos(dishes, size=2, limit=5, max_shared=2, max_calories=2000)
    assert all("Mystery Bowl" not in {d.name for d in c.dishes} for c in combos)
