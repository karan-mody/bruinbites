"""Plan a full day of dining hall meals that comes close to a user's nutrition targets.

How it works:

1. **Candidates per meal.** For each meal (breakfast, lunch, dinner) and each hall serving
   it, build plates of 1 to 3 dishes from different stations, trying 1x, 1.5x and 2x of
   the plate's main dish. Keep the most promising
   plates per meal: the best fits for that meal's share of the day's targets, plus the
   leanest (most protein per calorie).
2. **Pick the day.** Try every combination of one plate per meal (a few tens of thousands
   at most) and keep the one with the lowest penalty against the targets. The same dish
   is never used twice in a day.
3. **Tune portions.** Starting from the chosen plates, repeatedly apply the
   single half-serving change (up or down, between 0.5x and 2x) that lowers the penalty
   most, until no change helps.

The penalty weighs falling short on protein most heavily, then going over on calories,
plus a small term that keeps meals reasonably balanced (so lunch isn't 1,200 calories
while dinner is 500).
Only dishes with known calories are used, since a plan has to add up.
"""

from collections.abc import Iterable
from dataclasses import dataclass, field
from itertools import combinations, product

from app.combos import Dish

# Which menu periods can serve each planned meal. Takeout spots often list "all day" or
# "lunch / dinner" menus instead of separate meals.
MEAL_SOURCES: dict[str, tuple[str, ...]] = {
    "breakfast": ("breakfast", "brunch", "all_day"),
    "lunch": ("lunch", "brunch", "lunch_dinner", "all_day"),
    "dinner": ("dinner", "lunch_dinner", "late_night", "all_day"),
}
DEFAULT_MEALS = ("breakfast", "lunch", "dinner")

# Share of the day's targets each meal should roughly cover (used to rank candidates).
MEAL_SHARE = {"breakfast": 0.25, "lunch": 0.35, "dinner": 0.40}

MAX_DISHES_PER_PLATE = 3
CANDIDATES_PER_MEAL = 30
LEAN_CANDIDATES_PER_MEAL = 10
SERVING_STEP = 0.5
MIN_SERVINGS = 0.5
MAX_SERVINGS = 2.0


@dataclass(frozen=True)
class Targets:
    protein_g: float
    calories: float
    carbs_g: float | None = None
    fat_g: float | None = None

    def __post_init__(self):
        if self.protein_g <= 0 or self.calories <= 0:
            raise ValueError("protein and calorie targets must be positive")


@dataclass(frozen=True)
class HallMenu:
    """The dishes one hall serves for one planned meal."""

    hall_slug: str
    hall_name: str
    dishes: tuple[Dish, ...]


@dataclass
class Totals:
    calories: float = 0
    protein_g: float = 0
    carbs_g: float = 0
    fat_g: float = 0
    fiber_g: float = 0

    @classmethod
    def of(cls, portions: Iterable[tuple[Dish, float]]) -> "Totals":
        totals = cls()
        for dish, servings in portions:
            totals.calories += (dish.calories or 0) * servings
            totals.protein_g += dish.protein_g * servings
            totals.carbs_g += (dish.carbs_g or 0) * servings
            totals.fat_g += (dish.fat_g or 0) * servings
            totals.fiber_g += (dish.fiber_g or 0) * servings
        return totals

    def rounded(self) -> "Totals":
        return Totals(*(round(v, 1) for v in vars(self).values()))


@dataclass
class PlannedMeal:
    meal: str
    hall_slug: str
    hall_name: str
    portions: list[tuple[Dish, float]]  # (dish, servings)

    @property
    def totals(self) -> Totals:
        return Totals.of(self.portions).rounded()


@dataclass
class Plan:
    targets: Targets
    meals: list[PlannedMeal] = field(default_factory=list)
    missing_meals: list[str] = field(default_factory=list)  # nothing eligible was served

    @property
    def totals(self) -> Totals:
        return Totals.of(p for m in self.meals for p in m.portions).rounded()


def penalty(totals: Totals, targets: Targets) -> float:
    """Lower is better. 0 means every target is hit exactly."""
    protein_gap = (targets.protein_g - totals.protein_g) / targets.protein_g
    calorie_gap = (totals.calories - targets.calories) / targets.calories
    score = 4 * max(protein_gap, 0) + 0.3 * max(-protein_gap, 0)
    score += 1.5 * max(calorie_gap, 0) + 1.0 * max(-calorie_gap, 0)
    if targets.carbs_g:
        score += 0.5 * abs(totals.carbs_g - targets.carbs_g) / targets.carbs_g
    if targets.fat_g:
        score += 0.5 * abs(totals.fat_g - targets.fat_g) / targets.fat_g
    return score


BALANCE_WEIGHT = 0.5


def day_penalty(meal_totals: list[tuple[str, Totals]], targets: Targets) -> float:
    """Penalty for a whole day: closeness to targets plus how balanced the meals are."""
    day = Totals()
    for _, t in meal_totals:
        day.calories += t.calories
        day.protein_g += t.protein_g
        day.carbs_g += t.carbs_g
        day.fat_g += t.fat_g
    shares = {meal: MEAL_SHARE.get(meal, 1 / len(meal_totals)) for meal, _ in meal_totals}
    total_share = sum(shares.values())
    imbalance = sum(
        abs(
            t.calories / targets.calories
            - shares[meal] / total_share * day.calories / targets.calories
        )
        for meal, t in meal_totals
    )
    return penalty(day, targets) + BALANCE_WEIGHT * imbalance


@dataclass(frozen=True)
class _Plate:
    hall: HallMenu
    portions: tuple[tuple[Dish, float], ...]

    @property
    def dishes(self) -> tuple[Dish, ...]:
        return tuple(d for d, _ in self.portions)

    @property
    def totals(self) -> Totals:
        return Totals.of(self.portions)


# Extra servings tried for a plate's main (highest-protein) dish while choosing plates, so
# that "two servings of the seitan bowl" can compete with three different dishes.
MAIN_DISH_SERVINGS = (1.0, 1.5, 2.0)


def _plates_for(hall: HallMenu) -> list[_Plate]:
    usable = [d for d in hall.dishes if d.calories is not None]
    plates = []
    for size in range(1, MAX_DISHES_PER_PLATE + 1):
        for group in combinations(usable, size):
            if len({d.station for d in group}) != size:
                continue
            main, *sides = sorted(group, key=lambda d: -d.protein_g)
            for servings in MAIN_DISH_SERVINGS:
                plates.append(_Plate(hall, ((main, servings), *((d, 1.0) for d in sides))))
    return plates


def _shortlist(plates: list[_Plate], targets: Targets, share: float) -> list[_Plate]:
    """Keep the plates that best fit this meal's share of the targets, plus the leanest."""
    meal_targets = Targets(
        targets.protein_g * share,
        targets.calories * share,
        targets.carbs_g * share if targets.carbs_g else None,
        targets.fat_g * share if targets.fat_g else None,
    )
    by_fit = sorted(plates, key=lambda p: penalty(p.totals, meal_targets))
    by_lean = sorted(plates, key=lambda p: -p.totals.protein_g / max(p.totals.calories, 1))
    shortlist = by_fit[:CANDIDATES_PER_MEAL]
    shortlist += [p for p in by_lean[:LEAN_CANDIDATES_PER_MEAL] if p not in shortlist]
    return shortlist


def _tune_portions(meals: list[PlannedMeal], targets: Targets) -> None:
    """Greedy local search over half-serving changes, applied in place."""

    def current_penalty() -> float:
        return day_penalty([(m.meal, Totals.of(m.portions)) for m in meals], targets)

    best = current_penalty()
    while True:
        best_move = None
        for meal in meals:
            for i, (dish, servings) in enumerate(meal.portions):
                for step in (SERVING_STEP, -SERVING_STEP):
                    new = servings + step
                    if not MIN_SERVINGS <= new <= MAX_SERVINGS:
                        continue
                    meal.portions[i] = (dish, new)
                    score = current_penalty()
                    meal.portions[i] = (dish, servings)
                    if score < best - 1e-9:
                        best, best_move = score, (meal, i, dish, new)
        if best_move is None:
            return
        meal, i, dish, new = best_move
        meal.portions[i] = (dish, new)


def plan_day(
    menus: dict[str, list[HallMenu]],
    targets: Targets,
    meals: Iterable[str] = DEFAULT_MEALS,
    tune_portions: bool = True,
) -> Plan:
    """Build the best plan for the given meals from each meal's hall menus."""
    meals = list(meals)
    plan = Plan(targets)
    shares = {m: MEAL_SHARE.get(m, 1 / len(meals)) for m in meals}
    total_share = sum(shares.values())

    shortlists: dict[str, list[_Plate]] = {}
    for meal in meals:
        plates = [plate for hall in menus.get(meal, []) for plate in _plates_for(hall)]
        if plates:
            shortlists[meal] = _shortlist(plates, targets, shares[meal] / total_share)
        else:
            plan.missing_meals.append(meal)

    planned = [m for m in meals if m in shortlists]
    plate_totals = {id(p): p.totals for m in planned for p in shortlists[m]}
    best_choice, best_score = None, float("inf")
    for choice in product(*(shortlists[m] for m in planned)):
        names = [d.name for plate in choice for d in plate.dishes]
        if len(names) != len(set(names)):
            continue  # don't eat the same dish twice in one day
        score = day_penalty(
            [(meal, plate_totals[id(plate)]) for meal, plate in zip(planned, choice, strict=True)],
            targets,
        )
        if score < best_score:
            best_choice, best_score = choice, score

    if best_choice is None:
        plan.missing_meals = meals
        return plan

    plan.meals = [
        PlannedMeal(meal, plate.hall.hall_slug, plate.hall.hall_name, list(plate.portions))
        for meal, plate in zip(planned, best_choice, strict=True)
    ]
    if tune_portions:
        _tune_portions(plan.meals, targets)
    return plan
