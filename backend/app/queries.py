"""Read-side database queries used by the API."""

from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.clock import campus_today
from app.combos import Dish
from app.models import DiningHall, MenuOffering
from app.planner import MEAL_SOURCES, HallMenu
from app.preferences import Preferences

MEAL_ORDER = ["breakfast", "brunch", "lunch", "lunch_dinner", "dinner", "late_night", "all_day"]


def _meal_sort_key(meal: str) -> int:
    return MEAL_ORDER.index(meal) if meal in MEAL_ORDER else len(MEAL_ORDER)


def get_hall(session: Session, slug: str) -> DiningHall | None:
    return session.scalar(select(DiningHall).where(DiningHall.slug == slug))


def demo_menus(session: Session) -> set[tuple[int, date]]:
    """(hall id, day) pairs whose menu is sample data from `cli load-sample`."""
    rows = session.execute(
        select(MenuOffering.hall_id, MenuOffering.served_on)
        .where(MenuOffering.is_demo.is_(True))
        .distinct()
    )
    return {(hall_id, day) for hall_id, day in rows}


def latest_menu_dates(session: Session) -> dict[int, date]:
    rows = session.execute(
        select(MenuOffering.hall_id, func.max(MenuOffering.served_on)).group_by(
            MenuOffering.hall_id
        )
    )
    return {hall_id: latest for hall_id, latest in rows}


def menu_dates(session: Session, hall: DiningHall) -> list[date]:
    rows = session.scalars(
        select(MenuOffering.served_on)
        .where(MenuOffering.hall_id == hall.id)
        .distinct()
        .order_by(MenuOffering.served_on.desc())
    )
    return list(rows)


def resolve_date(session: Session, hall: DiningHall, requested: date | None) -> date | None:
    """Use the requested date, else today if it has a menu, else the most recent menu."""
    if requested is not None:
        return requested
    dates = menu_dates(session, hall)
    if not dates:
        return None
    today = campus_today()
    return today if today in dates else dates[0]


def offerings_for(session: Session, hall: DiningHall, served_on: date) -> list[MenuOffering]:
    return list(
        session.scalars(
            select(MenuOffering)
            .options(joinedload(MenuOffering.item))
            .where(MenuOffering.hall_id == hall.id, MenuOffering.served_on == served_on)
            .order_by(MenuOffering.station, MenuOffering.id)
        )
    )


def meals_in(offerings: list[MenuOffering]) -> list[str]:
    return sorted({o.meal_period for o in offerings}, key=_meal_sort_key)


def eligible_dishes(offerings: list[MenuOffering], meal: str, prefs: Preferences) -> list[Dish]:
    """Dishes for one meal that match the user's preferences and have protein data."""
    return [
        to_dish(o)
        for o in offerings
        if o.meal_period == meal and o.item.protein_g is not None and prefs.allows(o.item)
    ]


def to_dish(offering: MenuOffering) -> Dish:
    item = offering.item
    return Dish(
        name=item.name,
        station=offering.station,
        protein_g=item.protein_g,
        is_vegan=item.is_vegan,
        protein_source=item.protein_source,
        serving_size=item.serving_size,
        calories=item.calories,
        carbs_g=item.carbs_g,
        fat_g=item.fat_g,
        fiber_g=item.fiber_g,
        sugar_g=item.sugar_g,
        sodium_mg=item.sodium_mg,
    )


def latest_campus_date(session: Session, hall_slugs: list[str] | None = None) -> date | None:
    """Today if any of the halls has a menu for today, else their most recent menu day."""
    today = campus_today()
    scope = select(MenuOffering.id).join(MenuOffering.hall)
    if hall_slugs:
        scope = scope.where(DiningHall.slug.in_(hall_slugs))
    has_today = session.scalar(
        select(func.count()).select_from(scope.where(MenuOffering.served_on == today).subquery())
    )
    if has_today:
        return today
    latest = select(func.max(MenuOffering.served_on)).join(MenuOffering.hall)
    if hall_slugs:
        latest = latest.where(DiningHall.slug.in_(hall_slugs))
    return session.scalar(latest)


def planner_menus(
    session: Session, served_on: date, prefs: Preferences, hall_slugs: list[str] | None = None
) -> dict[str, list[HallMenu]]:
    """Eligible dishes for each planned meal (breakfast/lunch/dinner), grouped by hall."""
    query = (
        select(MenuOffering)
        .join(MenuOffering.hall)
        .options(joinedload(MenuOffering.item), joinedload(MenuOffering.hall))
        .where(MenuOffering.served_on == served_on)
        .order_by(MenuOffering.id)
    )
    if hall_slugs:
        query = query.where(DiningHall.slug.in_(hall_slugs))

    # (planned meal, hall slug) -> dishes, de-duplicated by name
    grouped: dict[tuple[str, str], dict[str, Dish]] = {}
    halls: dict[str, DiningHall] = {}
    for offering in session.scalars(query).unique():
        item = offering.item
        if item.protein_g is None or not prefs.allows(item):
            continue
        halls[offering.hall.slug] = offering.hall
        for meal, sources in MEAL_SOURCES.items():
            if offering.meal_period in sources:
                grouped.setdefault((meal, offering.hall.slug), {}).setdefault(
                    item.name, to_dish(offering)
                )

    menus: dict[str, list[HallMenu]] = {}
    for (meal, slug), dishes in grouped.items():
        hall = halls[slug]
        menus.setdefault(meal, []).append(HallMenu(slug, hall.name, tuple(dishes.values())))
    return menus
