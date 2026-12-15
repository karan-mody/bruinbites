"""Registry of supported dining halls.

Every hall page on dining.ucla.edu shares the same layout, so adding a hall is one entry
here. Residential halls are all-you-can-eat dining halls; takeout spots are the
grab-and-go "boutique" restaurants that also accept meal swipes.
"""

from dataclasses import dataclass
from typing import Literal

BASE_URL = "https://dining.ucla.edu"


@dataclass(frozen=True)
class HallConfig:
    slug: str
    name: str
    path: str
    kind: Literal["residential", "takeout"] = "residential"

    @property
    def url(self) -> str:
        return f"{BASE_URL}/{self.path}/"


_ALL = [
    HallConfig("bruin-plate", "Bruin Plate", "bruin-plate"),
    HallConfig("de-neve", "De Neve", "de-neve-dining"),
    HallConfig("epicuria-covel", "Epicuria at Covel", "epicuria-at-covel"),
    HallConfig("spice-kitchen", "Spice Kitchen at Feast", "spice-kitchen"),
    HallConfig("bruin-bowl", "Bruin Bowl", "bruin-bowl", "takeout"),
    HallConfig("bruin-cafe", "Bruin Café", "bruin-cafe", "takeout"),
    HallConfig("cafe-1919", "Café 1919", "cafe-1919", "takeout"),
    HallConfig("epicuria-ackerman", "Epicuria at Ackerman", "epicuria-at-ackerman", "takeout"),
    HallConfig("rendezvous", "Rendezvous", "rendezvous", "takeout"),
    HallConfig("the-drey", "The Drey", "the-drey", "takeout"),
    HallConfig("the-study", "The Study at Hedrick", "the-study-at-hedrick", "takeout"),
]

HALLS: dict[str, HallConfig] = {hall.slug: hall for hall in _ALL}


def get_hall(slug: str) -> HallConfig:
    try:
        return HALLS[slug]
    except KeyError:
        known = ", ".join(sorted(HALLS))
        raise ValueError(f"Unknown dining hall {slug!r}. Known halls: {known}") from None
