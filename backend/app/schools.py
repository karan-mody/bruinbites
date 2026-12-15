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


def _berkeley() -> SchoolConfig:
    def hall(slug: str, name: str) -> HallConfig:
        return HallConfig(
            f"ucb-{slug}", name, "https://dining.berkeley.edu/menus/", params={"location": name}
        )

    return SchoolConfig(
        slug="ucb",
        name="University of California, Berkeley",
        short_name="UC Berkeley",
        source="berkeley",
        email_domains=("berkeley.edu",),
        color="#003262",
        halls=(
            hall("cafe-3", "Café 3"),
            hall("clark-kerr", "Clark Kerr"),
            hall("crossroads", "Crossroads"),
            hall("foothill", "Foothill"),
        ),
    )


def _davis() -> SchoolConfig:
    def hall(slug: str, name: str, path: str) -> HallConfig:
        return HallConfig(f"ucd-{slug}", name, f"https://housing.ucdavis.edu/dining/{path}/")

    return SchoolConfig(
        slug="ucd",
        name="University of California, Davis",
        short_name="UC Davis",
        source="ucdavis",
        email_domains=("ucdavis.edu",),
        color="#022851",
        halls=(
            hall("segundo", "Segundo", "dining-commons/segundo"),
            hall("tercero", "Tercero", "dining-commons/tercero"),
            hall("cuarto", "Cuarto", "dining-commons/cuarto"),
            hall("latitude", "Latitude", "latitude"),
        ),
    )


def _ucsd() -> SchoolConfig:
    def hall(
        slug: str, name: str, loc_id: str, loc_det_id: str, kind: HallKind = "residential"
    ) -> HallConfig:
        return HallConfig(
            f"ucsd-{slug}",
            name,
            "https://hdh-web.ucsd.edu/dining/apps/diningservices/Restaurants/Venue_V3"
            f"?locId={loc_id}&subLocNum=00&locDetID={loc_det_id}&dayNum=0",
            kind,
            params={"loc_id": loc_id, "loc_det_id": loc_det_id},
        )

    return SchoolConfig(
        slug="ucsd",
        name="University of California, San Diego",
        short_name="UC San Diego",
        source="ucsd",
        email_domains=("ucsd.edu",),
        color="#182b49",
        halls=(
            hall("64-degrees", "64 Degrees", "2", "37"),
            hall("canyon-vista", "Canyon Vista", "10", "22"),
            hall("club-med", "Club Med", "12", "14"),
            hall("foodworx", "Foodworx", "14", "13"),
            hall("oceanview", "OceanView", "8", "8"),
            hall("pines", "Pines", "3", "6"),
            hall("sixth", "Restaurants at Sixth College", "4", "30"),
            hall("ventanas", "Café Ventanas", "9", "52"),
            hall("bistro", "The Bistro", "13", "27", "takeout"),
        ),
    )


def _ucsb() -> SchoolConfig:
    def hall(code: str, name: str, kind: HallKind = "residential") -> HallConfig:
        return HallConfig(
            f"ucsb-{code}",
            name,
            f"https://apps.dining.ucsb.edu/menu/week?dc={code}",
            kind,
            params={"code": code},
        )

    return SchoolConfig(
        slug="ucsb",
        name="University of California, Santa Barbara",
        short_name="UCSB",
        source="ucsb",
        email_domains=("ucsb.edu",),
        color="#003660",
        halls=(
            hall("carrillo", "Carrillo"),
            hall("de-la-guerra", "De La Guerra"),
            hall("portola", "Portola"),
            hall("ortega", "Ortega", "takeout"),
        ),
    )


def _uci() -> SchoolConfig:
    def hall(key: str, name: str) -> HallConfig:
        return HallConfig(
            f"uci-{key.removeprefix('the-')}",
            name,
            f"https://uci.mydininghub.com/en/location/{key}",
            params={"location": key},
        )

    return SchoolConfig(
        slug="uci",
        name="University of California, Irvine",
        short_name="UC Irvine",
        source="mydininghub",
        email_domains=("uci.edu",),
        color="#0064a4",
        params={
            "endpoint": "https://api.elevate-dxp.com/api/mesh/"
            "c087f756-cc72-4649-a36f-3a41b700c519/graphql",
            "origin": "https://uci.mydininghub.com",
            "api_key": "ElevateAPIProd",  # the public key the dining site itself sends
            "store": "ch_uci",
            "store_view": "ch_uci_en",
        },
        halls=(hall("brandywine", "Brandywine"), hall("the-anteatery", "The Anteatery")),
    )


def _ucsc() -> SchoolConfig:
    portal = "https://nutrition.sa.ucsc.edu/"

    def hall(slug: str, name: str, location_num: str) -> HallConfig:
        return HallConfig(
            slug,
            name,
            f"{portal}shortmenu.aspx?locationNum={location_num}&naFlag=1",
            params={"location_num": location_num},
        )

    return SchoolConfig(
        slug="ucsc",
        name="University of California, Santa Cruz",
        short_name="UCSC",
        source="foodpro",
        email_domains=("ucsc.edu",),
        color="#003c6c",
        params={"base_url": portal},
        halls=(
            hall("ucsc-cowell-stevenson", "Cowell/Stevenson", "05"),
            hall("ucsc-crown-merrill", "Crown/Merrill", "20"),
            hall("ucsc-porter-kresge", "Porter/Kresge", "25"),
            hall("ucsc-carson-oakes", "Rachel Carson/Oakes", "30"),
            hall("ucsc-nine-lewis", "College Nine/John R. Lewis", "40"),
        ),
    )


def _ucr() -> SchoolConfig:
    portal = "https://foodpro.ucr.edu/foodpro/"

    def hall(slug: str, name: str, location_num: str) -> HallConfig:
        return HallConfig(
            slug,
            name,
            f"{portal}shortmenu.aspx?locationNum={location_num}&naFlag=1",
            params={"location_num": location_num},
        )

    return SchoolConfig(
        slug="ucr",
        name="University of California, Riverside",
        short_name="UCR",
        source="foodpro",
        email_domains=("ucr.edu",),
        color="#2d6cc0",
        params={"base_url": portal},
        halls=(hall("ucr-lothian", "Lothian", "02"), hall("ucr-glasgow", "Glasgow", "03")),
    )


def _bon_appetit_hall(slug: str, name: str, cafe_url: str) -> HallConfig:
    return HallConfig(slug, name, cafe_url, params={"cafe_url": cafe_url})


# The Claremont Colleges let students eat at each other's dining halls.
_CLAREMONT_HALLS = {
    "cmc": _bon_appetit_hall(
        "cmc-collins", "Collins (CMC)", "https://collins-cmc.cafebonappetit.com/cafe/collins/"
    ),
    "scripps": _bon_appetit_hall(
        "scripps-malott",
        "Malott Commons (Scripps)",
        "https://scripps.cafebonappetit.com/cafe/malott-dining-commons/",
    ),
    "pitzer": _bon_appetit_hall(
        "pitzer-mcconnell",
        "McConnell (Pitzer)",
        "https://pitzer.cafebonappetit.com/cafe/mcconnell-bistro/",
    ),
}


def _claremont(slug: str, name: str, short_name: str, domain: str, color: str) -> SchoolConfig:
    return SchoolConfig(
        slug=slug,
        name=name,
        short_name=short_name,
        source="bonappetit",
        email_domains=(domain,),
        color=color,
        halls=(_CLAREMONT_HALLS[slug],),
        shared_halls=tuple(h.slug for key, h in _CLAREMONT_HALLS.items() if key != slug),
    )


def _bon_appetit_schools() -> list[SchoolConfig]:
    return [
        _claremont("cmc", "Claremont McKenna College", "CMC", "cmc.edu", "#981a31"),
        _claremont("scripps", "Scripps College", "Scripps", "scrippscollege.edu", "#34715b"),
        _claremont("pitzer", "Pitzer College", "Pitzer", "pitzer.edu", "#f7941d"),
        SchoolConfig(
            slug="scu",
            name="Santa Clara University",
            short_name="Santa Clara",
            source="bonappetit",
            email_domains=("scu.edu",),
            color="#862633",
            halls=(
                _bon_appetit_hall(
                    "scu-marketplace",
                    "The Marketplace",
                    "https://scudining.cafebonappetit.com/cafe/marketplace-2/",
                ),
            ),
        ),
        SchoolConfig(
            slug="pepperdine",
            name="Pepperdine University",
            short_name="Pepperdine",
            source="bonappetit",
            email_domains=("pepperdine.edu",),
            color="#00205c",
            halls=(
                _bon_appetit_hall(
                    "pepperdine-waves",
                    "Waves Café",
                    "https://dining.pepperdine.edu/cafe/waves-cafe/",
                ),
            ),
        ),
    ]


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


SCHOOLS, HALLS = _build(
    [
        _ucla(),
        _berkeley(),
        _davis(),
        _uci(),
        _ucsd(),
        _ucsb(),
        _ucsc(),
        _ucr(),
        *_bon_appetit_schools(),
    ]
)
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
