"""Rank vegetarian, high-protein meal combos.

A combo is a plate of up to ``size`` dishes from the same meal, each from a different
station (one entree, one side, and so on, the way people actually build a dining hall
plate). Combos are scored by total estimated protein.

To keep the results useful, the top combos are picked greedily with a diversity rule: a
combo is skipped if it shares more than ``max_shared`` dishes with one already picked.
Without this, the top 3 would usually be the same two dishes with a different third one.
"""

from dataclasses import dataclass
from itertools import combinations


@dataclass(frozen=True)
class Dish:
    name: str
    station: str
    protein_g: float
    is_vegan: bool = False


@dataclass(frozen=True)
class Combo:
    dishes: tuple[Dish, ...]

    @property
    def total_protein_g(self) -> float:
        return sum(d.protein_g for d in self.dishes)

    @property
    def is_vegan(self) -> bool:
        return all(d.is_vegan for d in self.dishes)


def _distinct_stations(dishes: tuple[Dish, ...]) -> bool:
    return len({d.station for d in dishes}) == len(dishes)


def top_combos(
    dishes: list[Dish], size: int = 3, limit: int = 3, max_shared: int = 1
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

    candidates = [
        Combo(tuple(sorted(group, key=lambda d: -d.protein_g)))
        for group in combinations(pool, size)
        if _distinct_stations(group)
    ]
    # Highest protein first; break ties by name so results are deterministic.
    candidates.sort(key=lambda c: (-c.total_protein_g, [d.name for d in c.dishes]))

    picked: list[Combo] = []
    for combo in candidates:
        names = {d.name for d in combo.dishes}
        if all(len(names & {d.name for d in p.dishes}) <= max_shared for p in picked):
            picked.append(combo)
            if len(picked) == limit:
                break
    return picked
