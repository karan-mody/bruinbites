"""Menu source plug-ins, one per menu system."""

from app.sources.base import MenuSource
from app.sources.bonappetit import BonAppetitSource
from app.sources.foodpro import FoodProSource
from app.sources.nutrislice import NutrisliceSource
from app.sources.ucla import UclaSource

SOURCES: dict[str, MenuSource] = {
    source.name: source
    for source in [
        UclaSource(),
        FoodProSource(),
        BonAppetitSource(),
        NutrisliceSource(),
    ]
}


def get_source(name: str) -> MenuSource:
    try:
        return SOURCES[name]
    except KeyError:
        raise ValueError(f"Unknown menu source {name!r}") from None
