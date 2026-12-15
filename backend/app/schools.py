"""Registry of supported schools and their dining locations.

Each school names the menu source (plug-in) that reads its menus. Halls are owned by one
school; schools that let students eat across campuses (like the Claremont Colleges) list
the other schools' halls in ``shared_halls``.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

HallKind = Literal["residential", "takeout"]


@dataclass(frozen=True)
class HallConfig:
    slug: str  # unique across all schools
    name: str
    url: str  # public menu page, linked from the UI
    kind: HallKind = "residential"
    params: dict[str, Any] = field(default_factory=dict, compare=False, hash=False)
    school: str = ""  # filled in by the registry


@dataclass(frozen=True)
class SchoolConfig:
    slug: str
    name: str
    short_name: str
    source: str  # key in app.sources.SOURCES
    email_domains: tuple[str, ...]  # students verify with an address at one of these
    halls: tuple[HallConfig, ...] = ()
    shared_halls: tuple[str, ...] = ()  # slugs of other schools' halls students can use
    params: dict[str, Any] = field(default_factory=dict, compare=False, hash=False)
    color: str = "#2774ae"  # accent color for the UI


def _ucla() -> SchoolConfig:
    def hall(slug: str, name: str, path: str, kind: HallKind = "residential") -> HallConfig:
        return HallConfig(slug, name, f"https://dining.ucla.edu/{path}/", kind)

    return SchoolConfig(
        slug="ucla",
        name="University of California, Los Angeles",
        short_name="UCLA",
        source="ucla",
        email_domains=("ucla.edu", "g.ucla.edu"),
        color="#2774ae",
        halls=(
            hall("bruin-plate", "Bruin Plate", "bruin-plate"),
            hall("de-neve", "De Neve", "de-neve-dining"),
            hall("epicuria-covel", "Epicuria at Covel", "epicuria-at-covel"),
            hall("spice-kitchen", "Spice Kitchen at Feast", "spice-kitchen"),
            hall("bruin-bowl", "Bruin Bowl", "bruin-bowl", "takeout"),
            hall("bruin-cafe", "Bruin Café", "bruin-cafe", "takeout"),
            hall("cafe-1919", "Café 1919", "cafe-1919", "takeout"),
            hall("epicuria-ackerman", "Epicuria at Ackerman", "epicuria-at-ackerman", "takeout"),
            hall("rendezvous", "Rendezvous", "rendezvous", "takeout"),
            hall("the-drey", "The Drey", "the-drey", "takeout"),
            hall("the-study", "The Study at Hedrick", "the-study-at-hedrick", "takeout"),
        ),
    )


def _build(schools: list[SchoolConfig]) -> tuple[dict[str, SchoolConfig], dict[str, HallConfig]]:
    by_slug: dict[str, SchoolConfig] = {}
    halls: dict[str, HallConfig] = {}
    for school in schools:
        owned = tuple(
            HallConfig(h.slug, h.name, h.url, h.kind, h.params, school.slug) for h in school.halls
        )
        school = SchoolConfig(**{**vars(school), "halls": owned})
        by_slug[school.slug] = school
        for hall in owned:
            if hall.slug in halls:
                raise ValueError(f"Duplicate hall slug {hall.slug!r}")
            halls[hall.slug] = hall
    for school in by_slug.values():
        for slug in school.shared_halls:
            if slug not in halls:
                raise ValueError(f"{school.slug} shares unknown hall {slug!r}")
    return by_slug, halls


SCHOOLS, HALLS = _build([_ucla()])
DEFAULT_SCHOOL = "ucla"


def get_school(slug: str) -> SchoolConfig:
    try:
        return SCHOOLS[slug]
    except KeyError:
        raise ValueError(f"Unknown school {slug!r}. Known: {', '.join(SCHOOLS)}") from None


def get_hall(slug: str) -> HallConfig:
    try:
        return HALLS[slug]
    except KeyError:
        raise ValueError(f"Unknown dining hall {slug!r}. Known halls: {', '.join(HALLS)}") from None


def hall_slugs_for(school_slug: str) -> list[str]:
    """Halls a school's students can eat at: their own first, then shared ones."""
    school = get_school(school_slug)
    return [h.slug for h in school.halls] + list(school.shared_halls)
