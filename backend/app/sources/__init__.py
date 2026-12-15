"""Menu source plug-ins, one per menu system."""

from app.sources.base import MenuSource
from app.sources.berkeley import BerkeleySource
from app.sources.bonappetit import BonAppetitSource
from app.sources.foodpro import FoodProSource
from app.sources.mydininghub import MyDiningHubSource
from app.sources.nutrislice import NutrisliceSource
from app.sources.ucdavis import UCDavisSource
from app.sources.ucla import UclaSource
from app.sources.ucsb import UCSBSource
from app.sources.ucsd import UCSDSource

SOURCES: dict[str, MenuSource] = {
    source.name: source
    for source in [
        UclaSource(),
        FoodProSource(),
        BonAppetitSource(),
        NutrisliceSource(),
        BerkeleySource(),
        UCDavisSource(),
        UCSDSource(),
        UCSBSource(),
        MyDiningHubSource(),
    ]
}


def get_source(name: str) -> MenuSource:
    try:
        return SOURCES[name]
    except KeyError:
        raise ValueError(f"Unknown menu source {name!r}") from None
