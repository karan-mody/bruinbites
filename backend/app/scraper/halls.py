"""Registry of supported dining halls.

Adding a hall is one entry here: every hall page on dining.ucla.edu shares the same layout.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class HallConfig:
    slug: str
    name: str
    url: str


HALLS: dict[str, HallConfig] = {
    hall.slug: hall
    for hall in [
        HallConfig("bruin-plate", "Bruin Plate", "https://dining.ucla.edu/bruin-plate/"),
        # Next up (same page layout, so they should work as-is once enabled):
        # HallConfig("de-neve", "De Neve", "https://dining.ucla.edu/de-neve-dining/"),
        # HallConfig("epicuria", "Epicuria at Covel", "https://dining.ucla.edu/epicuria-at-covel/"),
    ]
}


def get_hall(slug: str) -> HallConfig:
    try:
        return HALLS[slug]
    except KeyError:
        known = ", ".join(sorted(HALLS))
        raise ValueError(f"Unknown dining hall {slug!r}. Known halls: {known}") from None
