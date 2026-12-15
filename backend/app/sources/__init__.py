"""Menu source plug-ins, one per menu system."""

from app.sources.base import MenuSource
from app.sources.ucla import UclaSource

SOURCES: dict[str, MenuSource] = {source.name: source for source in [UclaSource()]}


def get_source(name: str) -> MenuSource:
    try:
        return SOURCES[name]
    except KeyError:
        raise ValueError(f"Unknown menu source {name!r}") from None
