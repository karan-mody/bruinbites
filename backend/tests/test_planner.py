import random
import time

import pytest

from app.combos import Dish
from app.planner import HallMenu, Targets, Totals, day_penalty, plan_day


def d(name, station, protein, calories, carbs=20.0, fat=10.0):
    return Dish(name, station, protein, calories=calories, carbs_g=carbs, fat_g=fat)


BREAKFAST = HallMenu(
    "bruin-plate",
    "Bruin Plate",
    (
        d("Tofu Scramble", "Harvest", 17, 210),
        d("Greek Yogurt", "Bowls", 16, 240),
        d("Pancakes", "Sweets", 7, 230),
    ),
)
LUNCH_BP = HallMenu(
    "bruin-plate",
    "Bruin Plate",
    (d("Tofu Bowl", "Harvest", 22, 410), d("Lentil Soup", "Soup", 12, 190)),
)
LUNCH_DN = HallMenu(
    "de-neve",
    "De Neve",
    (
        d("Tempeh Wrap", "Grill", 28, 480),
        d("Fries", "Grill2", 3, 380),
        d("Salad", "Greens", 4, 120),
    ),
)
DINNER = HallMenu(
    "de-neve",
    "De Neve",
    (d("Paneer", "Curry", 18, 330), d("Rice", "Sides", 4, 165), d("Pizza", "Pizza", 12, 290)),
)
MENUS = {"breakfast": [BREAKFAST], "lunch": [LUNCH_BP, LUNCH_DN], "dinner": [DINNER]}


def test_plans_one_plate_per_meal_across_halls():
    plan = plan_day(MENUS, Targets(protein_g=120, calories=2200), tune_portions=False)
    assert [m.meal for m in plan.meals] == ["breakfast", "lunch", "dinner"]
    assert plan.missing_meals == []
    assert {m.hall_slug for m in plan.meals} <= {"bruin-plate", "de-neve"}


def test_prefers_high_protein_options():
    plan = plan_day(MENUS, Targets(protein_g=120, calories=2200), tune_portions=False)
    names = {d.name for m in plan.meals for d, _ in m.portions}
    assert {"Tofu Scramble", "Greek Yogurt", "Paneer"} <= names
    assert "Fries" not in names  # 3g protein for 380 calories
    assert plan.totals.protein_g >= 100


def test_respects_a_low_calorie_target():
    loose = plan_day(MENUS, Targets(protein_g=80, calories=2500), tune_portions=False)
    tight = plan_day(MENUS, Targets(protein_g=80, calories=1200), tune_portions=False)
    assert tight.totals.calories < loose.totals.calories
    assert tight.totals.calories <= 1300


def test_never_repeats_a_dish():
    same = HallMenu("x", "X", (d("Tofu", "A", 30, 300), d("Rice", "B", 4, 160)))
    menus = {"lunch": [same], "dinner": [same]}
    plan = plan_day(menus, Targets(100, 1500), meals=["lunch", "dinner"], tune_portions=False)
    names = [d.name for m in plan.meals for d, _ in m.portions]
    assert len(names) == len(set(names))


def _day_penalty(plan, targets):
    return day_penalty([(m.meal, Totals.of(m.portions)) for m in plan.meals], targets)


def test_portion_tuning_improves_the_plan():
    targets = Targets(protein_g=150, calories=2400)
    untuned = plan_day(MENUS, targets, tune_portions=False)
    tuned = plan_day(MENUS, targets)
    assert _day_penalty(tuned, targets) <= _day_penalty(untuned, targets)
    assert abs(tuned.totals.protein_g - 150) <= 5
    assert abs(tuned.totals.calories - 2400) <= 2400 * 0.05
    servings = [s for m in tuned.meals for _, s in m.portions]
    assert all(0.5 <= s <= 2 and (s * 2).is_integer() for s in servings)


def test_extra_servings_of_a_lean_dish_beat_low_protein_sides():
    hall = HallMenu(
        "x",
        "X",
        (d("Seitan Bowl", "A", 38, 420), d("Fries", "B", 3, 380), d("Cookie", "C", 2, 300)),
    )
    plan = plan_day({"lunch": [hall]}, Targets(75, 850), meals=["lunch"])
    assert plan.meals[0].portions == [(hall.dishes[0], 2.0)]


def test_balances_calories_across_meals():
    plan = plan_day(MENUS, Targets(protein_g=120, calories=2100))
    calories = [m.totals.calories for m in plan.meals]
    assert max(calories) < 2.5 * min(calories)


def test_meal_with_nothing_served_is_reported():
    plan = plan_day({"lunch": [LUNCH_BP]}, Targets(60, 800))
    assert [m.meal for m in plan.meals] == ["lunch"]
    assert plan.missing_meals == ["breakfast", "dinner"]


def test_dishes_without_calories_are_skipped():
    hall = HallMenu("x", "X", (Dish("Mystery", "A", 40), d("Rice", "B", 4, 160)))
    plan = plan_day({"lunch": [hall]}, Targets(60, 800), meals=["lunch"])
    assert [d.name for d, _ in plan.meals[0].portions] == ["Rice"]


def test_totals_add_up_servings():
    totals = Totals.of([(d("A", "s", 10, 100), 2.0), (d("B", "t", 5, 50), 0.5)])
    assert (totals.protein_g, totals.calories) == (22.5, 225)


def test_invalid_targets():
    with pytest.raises(ValueError):
        Targets(protein_g=0, calories=2000)


def test_fast_enough_for_a_full_campus():
    """11 halls x 3 meals x 25 dishes should still plan in well under a few seconds."""
    rng = random.Random(42)

    def hall(i, meal):
        dishes = tuple(
            d(f"{meal}-{i}-{j}", f"station-{j % 6}", rng.uniform(2, 30), rng.uniform(100, 600))
            for j in range(25)
        )
        return HallMenu(f"hall-{i}", f"Hall {i}", dishes)

    menus = {meal: [hall(i, meal) for i in range(11)] for meal in ("breakfast", "lunch", "dinner")}
    start = time.perf_counter()
    plan = plan_day(menus, Targets(150, 2200))
    assert len(plan.meals) == 3
    assert time.perf_counter() - start < 5
