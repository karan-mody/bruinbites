import pytest

from app.combos import Dish, top_combos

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
