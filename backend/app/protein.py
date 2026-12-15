"""Match dishes to hand-entered protein estimates."""

import json
import re
from dataclasses import dataclass
from pathlib import Path

from app.config import PROTEIN_ESTIMATES_PATH


@dataclass(frozen=True)
class Estimate:
    keyword: str
    protein_g: float
    serving: str


def load_estimates(path: Path = PROTEIN_ESTIMATES_PATH) -> list[Estimate]:
    raw = json.loads(path.read_text())
    return [
        Estimate(e["keyword"].lower(), float(e["protein_g"]), e["serving"])
        for e in raw["estimates"]
    ]


def _keyword_pattern(keyword: str) -> re.Pattern[str]:
    # Whole-word match that tolerates a plural "s"/"es" ("lentils", "eggs", "potatoes").
    return re.compile(rf"\b{re.escape(keyword)}(e?s)?\b")


def match_estimate(dish_name: str, estimates: list[Estimate]) -> Estimate | None:
    """Return the most specific estimate whose keyword appears in the dish name.

    "Most specific" means the longest keyword, so "Tofu Scramble" matches "tofu scramble"
    rather than "tofu". Returns None when nothing matches.
    """
    name = dish_name.lower().replace("&", "and")
    matches = [e for e in estimates if _keyword_pattern(e.keyword).search(name)]
    return max(matches, key=lambda e: len(e.keyword), default=None)
