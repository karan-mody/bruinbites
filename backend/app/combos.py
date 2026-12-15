"""Rank high-protein meal combos and compute their macro breakdown.

A combo is a plate of up to ``size`` dishes from the same meal, each from a different
station (one entree, one side, and so on, the way people actually build a dining hall
plate). Combos are ranked by total protein, or by protein per calorie ("lean").

To keep the results useful, the top combos are picked greedily with a diversity rule: a
combo is skipped if it shares more than ``max_shared`` dishes with one already picked.
Without this, the top 3 would usually be the same two dishes with a different third one.

All nutrition values are for one serving of each dish, as listed on UCLA's nutrition page.
"""

from dataclasses import dataclass
from enum import StrEnum
from itertools import combinations

# Calories per gram of each macronutrient (Atwater factors).
KCAL_PER_G = {"protein": 4, "carbs": 4, "fat": 9}


class RankBy(StrEnum):
    PROTEIN = "protein"  # most total protein
    LEAN = "lean"  # most protein per calorie


@dataclass(frozen=True)
class Dish:
    name: str
    station: str
    protein_g: float
    is_vegan: bool = False
    protein_source: str | None = None
    serving_size: str | None = None
    calories: float | None = None
    carbs_g: float | None = None
    fat_g: float | None = None
    fiber_g: float | None = None
    sugar_g: float | None = None
    sodium_mg: float | None = None

    @property
    def has_full_macros(self) -> bool:
        return None not in (self.calories, self.carbs_g, self.fat_g)


@dataclass(frozen=True)
class Macros:
    calories: float
    protein_g: float
    carbs_g: float
    fat_g: float
    fiber_g: float
    sugar_g: float
    sodium_mg: float
    complete: bool  # False if any dish is missing nutrition data (totals are then partial)

    def calorie_split(self) -> dict[str, float] | None:
        """Share of calories from protein, carbs and fat, in percent (sums to ~100)."""
        kcal = {
            "protein": self.protein_g * KCAL_PER_G["protein"],
            "carbs": self.carbs_g * KCAL_PER_G["carbs"],
            "fat": self.fat_g * KCAL_PER_G["fat"],
        }
        total = sum(kcal.values())
        if not self.complete or total == 0:
            return None
        return {name: round(100 * value / total, 1) for name, value in kcal.items()}


@dataclass(frozen=True)
class Combo:
    dishes: tuple[Dish, ...]

    @property
    def total_protein_g(self) -> float:
        return sum(d.protein_g for d in self.dishes)

    @property
    def is_vegan(self) -> bool:
        return all(d.is_vegan for d in self.dishes)

    @property
    def macros(self) -> Macros:
        def total(attr: str) -> float:
            return round(sum(getattr(d, attr) or 0 for d in self.dishes), 1)

        return Macros(
            calories=total("calories"),
            protein_g=total("protein_g"),
            carbs_g=total("carbs_g"),
            fat_g=total("fat_g"),
            fiber_g=total("fiber_g"),
            sugar_g=total("sugar_g"),
            sodium_mg=total("sodium_mg"),
            complete=all(d.has_full_macros for d in self.dishes),
        )

    @property
    def protein_per_100_kcal(self) -> float | None:
        if any(d.calories is None for d in self.dishes):
            return None
        calories = sum(d.calories for d in self.dishes)
        return round(100 * self.total_protein_g / calories, 2) if calories else None


def _distinct_stations(dishes: tuple[Dish, ...]) -> bool:
    return len({d.station for d in dishes}) == len(dishes)


def _within_calories(combo: Combo, max_calories: float | None) -> bool:
    if max_calories is None:
        return True
    if any(d.calories is None for d in combo.dishes):
        return False  # can't promise a calorie limit without calorie data
    return combo.macros.calories <= max_calories


def top_combos(
    dishes: list[Dish],
    size: int = 3,
    limit: int = 3,
    max_shared: int = 1,
    rank_by: RankBy = RankBy.PROTEIN,
    max_calories: float | None = None,
) -> list[Combo]:
    if size < 1 or limit < 1:
        raise ValueError("size and limit must be positive")

    # Deduplicate by name and keep the best-known protein value.
    unique: dict[str, Dish] = {}
    for dish in dishes:
        if dish.name not in unique or dish.protein_g > unique[dish.name].protein_g:
            unique[dish.name] = dish
    pool = list(unique.values())

    size = min(size, len({d.station for d in pool}))
    if size == 0:
        return []

    candidates = []
    for group in combinations(pool, size):
        if not _distinct_stations(group):
            continue
        combo = Combo(tuple(sorted(group, key=lambda d: -d.protein_g)))
        if _within_calories(combo, max_calories):
            candidates.append(combo)

    def score(combo: Combo) -> float:
        if rank_by is RankBy.LEAN:
            return combo.protein_per_100_kcal or 0.0
        return combo.total_protein_g

    # Best first; break ties by name so results are deterministic.
    candidates.sort(key=lambda c: (-score(c), -c.total_protein_g, [d.name for d in c.dishes]))

    picked: list[Combo] = []
    for combo in candidates:
        names = {d.name for d in combo.dishes}
        if all(len(names & {d.name for d in p.dishes}) <= max_shared for p in picked):
            picked.append(combo)
            if len(picked) == limit:
                break
    return picked
