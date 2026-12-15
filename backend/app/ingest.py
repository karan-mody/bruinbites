"""Persist scraped menus and protein estimates to the database."""

from datetime import date

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models import DiningHall, MenuItem, MenuOffering, ProteinEstimate
from app.protein import Estimate, load_estimates, match_estimate
from app.scraper.halls import HallConfig
from app.scraper.parser import ParsedItem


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
        hall = DiningHall(slug=config.slug, name=config.name, url=config.url)
        session.add(hall)
        session.flush()
    return hall


def _get_or_create_item(session: Session, parsed: ParsedItem) -> MenuItem:
    item = session.scalar(select(MenuItem).where(MenuItem.name == parsed.name))
    if item is None:
        item = MenuItem(name=parsed.name)
        session.add(item)
    # Menu tags are the source of truth for diet info, so refresh them on every scrape.
    item.recipe_id = parsed.recipe_id or item.recipe_id
    item.is_vegetarian = parsed.is_vegetarian
    item.is_vegan = parsed.is_vegan
    item.tags = ",".join(parsed.tags)
    session.flush()
    return item


def save_menu(
    session: Session, config: HallConfig, served_on: date, items: list[ParsedItem]
) -> int:
    """Replace one hall's menu for one day with freshly scraped items.

    Re-running a scrape for the same day is safe: that day's offerings are replaced.
    """
    hall = get_or_create_hall(session, config)
    session.execute(
        delete(MenuOffering).where(
            MenuOffering.hall_id == hall.id, MenuOffering.served_on == served_on
        )
    )
    seen: set[tuple[str, str, str]] = set()
    for parsed in items:
        key = (parsed.name, parsed.meal_period, parsed.station)
        if key in seen:
            continue
        seen.add(key)
        item = _get_or_create_item(session, parsed)
        session.add(
            MenuOffering(
                hall=hall,
                item=item,
                served_on=served_on,
                meal_period=parsed.meal_period,
                station=parsed.station,
            )
        )
    session.flush()
    apply_estimates(session)
    return len(seen)
