"""Persist scraped menus and protein estimates to the database."""

from datetime import UTC, date, datetime

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models import DiningHall, MenuItem, MenuOffering, ProteinEstimate
from app.protein import Estimate, load_estimates, match_estimate
from app.schools import HALLS, HallConfig
from app.sources.base import NutritionFacts, ParsedItem


def sync_estimates(session: Session, estimates: list[Estimate] | None = None) -> int:
    """Load the hand-entered estimates file into the database (idempotent)."""
    estimates = estimates if estimates is not None else load_estimates()
    existing = {row.keyword: row for row in session.scalars(select(ProteinEstimate))}
    for est in estimates:
        row = existing.get(est.keyword) or ProteinEstimate(keyword=est.keyword)
        row.protein_g = est.protein_g
        row.serving = est.serving
        session.add(row)
    session.flush()
    return len(estimates)


def _db_estimates(session: Session) -> list[Estimate]:
    return [
        Estimate(row.keyword, row.protein_g, row.serving)
        for row in session.scalars(select(ProteinEstimate))
    ]


def apply_estimates(session: Session) -> int:
    """(Re)compute estimated protein for every item that has no better data source."""
    estimates = _db_estimates(session)
    updated = 0
    for item in session.scalars(select(MenuItem)):
        if item.protein_source not in (None, "estimate"):
            continue  # never overwrite real nutrition data with a guess
        match = match_estimate(item.name, estimates)
        item.protein_g = match.protein_g if match else None
        item.protein_source = "estimate" if match else None
        updated += bool(match)
    session.flush()
    return updated


def get_or_create_hall(session: Session, config: HallConfig) -> DiningHall:
    hall = session.scalar(select(DiningHall).where(DiningHall.slug == config.slug))
    if hall is None:
        hall = DiningHall(slug=config.slug)
        session.add(hall)
    hall.name, hall.url, hall.kind = config.name, config.url, config.kind
    hall.school_slug = config.school
    session.flush()
    return hall


def sync_halls(session: Session) -> None:
    """Make sure every hall in the registry exists in the database."""
    for config in HALLS.values():
        get_or_create_hall(session, config)


def _find_item(session: Session, school: str, parsed: ParsedItem) -> MenuItem | None:
    at_school = select(MenuItem).where(MenuItem.school_slug == school)
    if parsed.recipe_id:
        item = session.scalar(at_school.where(MenuItem.recipe_id == parsed.recipe_id))
        if item:
            return item
    # Fall back to a dish with the same name that has no recipe id yet.
    return session.scalar(
        at_school.where(MenuItem.name == parsed.name, MenuItem.recipe_id.is_(None))
    )


def _get_or_create_item(session: Session, school: str, parsed: ParsedItem) -> MenuItem:
    item = _find_item(session, school, parsed)
    if item is None:
        item = MenuItem(name=parsed.name, school_slug=school)
        session.add(item)
    # Menu tags are the source of truth for diet info, so refresh them on every scrape.
    item.name = parsed.name
    item.recipe_id = parsed.recipe_id or item.recipe_id
    item.is_vegetarian = parsed.is_vegetarian
    item.is_vegan = parsed.is_vegan
    item.tags = ",".join(parsed.tags)
    session.flush()
    return item


def save_menu(
    session: Session,
    config: HallConfig,
    served_on: date,
    items: list[ParsedItem],
    demo: bool = False,
) -> int:
    """Replace one hall's menu for one day with freshly scraped items.

    Re-running a scrape for the same day is safe: that day's offerings are replaced (so a
    real menu also replaces demo data). `demo` marks sample menus from `cli load-sample`.
    """
    hall = get_or_create_hall(session, config)
    session.execute(
        delete(MenuOffering).where(
            MenuOffering.hall_id == hall.id, MenuOffering.served_on == served_on
        )
    )
    seen: set[tuple[str, str, str]] = set()
    for parsed in items:
        key = (parsed.recipe_id or parsed.name, parsed.meal_period, parsed.station)
        if key in seen:
            continue
        seen.add(key)
        item = _get_or_create_item(session, config.school, parsed)
        if parsed.nutrition is not None:
            save_nutrition(session, item, parsed.nutrition)
        session.add(
            MenuOffering(
                hall=hall,
                item=item,
                served_on=served_on,
                meal_period=parsed.meal_period,
                station=parsed.station,
                is_demo=demo,
            )
        )
    session.flush()
    apply_estimates(session)
    return len(seen)


def items_missing_nutrition(session: Session, school: str | None = None) -> list[MenuItem]:
    """Dishes with a nutrition page we have not fetched yet."""
    query = select(MenuItem).where(
        MenuItem.recipe_id.is_not(None), MenuItem.nutrition_fetched_at.is_(None)
    )
    if school:
        query = query.where(MenuItem.school_slug == school)
    return list(session.scalars(query))


def mark_nutrition_unavailable(item: MenuItem) -> None:
    """Record that a dish has no nutrition page, so it isn't requested again."""
    item.nutrition_fetched_at = datetime.now(UTC).replace(tzinfo=None)


def save_nutrition(session: Session, item: MenuItem, facts: NutritionFacts) -> None:
    """Store a dish's nutrition facts. Real protein data replaces any estimate."""
    # Trim to the column sizes: Postgres rejects longer values (SQLite doesn't check).
    item.serving_size = facts.serving_size[:64] if facts.serving_size else None
    item.calories = facts.calories
    item.carbs_g = facts.carbs_g
    item.fat_g = facts.fat_g
    item.saturated_fat_g = facts.saturated_fat_g
    item.fiber_g = facts.fiber_g
    item.sugar_g = facts.sugar_g
    item.sodium_mg = facts.sodium_mg
    item.ingredients = "\n".join(facts.ingredients)
    item.allergens = ",".join(facts.allergens)[:256]
    item.nutrition_fetched_at = datetime.now(UTC).replace(tzinfo=None)
    if "Vegan" in facts.diet_tags:
        item.is_vegan = item.is_vegetarian = True
    elif "Vegetarian" in facts.diet_tags:
        item.is_vegetarian = True
    if facts.protein_g is not None:
        item.protein_g = facts.protein_g
        item.protein_source = "nutrition"
    session.flush()
