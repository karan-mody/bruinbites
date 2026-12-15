"""Scrape jobs shared by the CLI and the daily scheduled run.

Each hall's page lists every meal it serves that day (breakfast, lunch, dinner, late
night), so one request per hall per day captures all meals.
"""

import logging
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, timedelta

import requests
from sqlalchemy.orm import Session, sessionmaker

from app.clock import campus_today
from app.ingest import (
    items_missing_nutrition,
    mark_nutrition_unavailable,
    save_menu,
    save_nutrition,
    sync_estimates,
    sync_halls,
)
from app.schools import HALLS, HallConfig, get_hall, get_school
from app.sources import get_source
from app.sources.base import NutritionFacts, ParsedItem

log = logging.getLogger(__name__)

# Pause between requests, to be polite to UCLA's server.
REQUEST_DELAY_SECONDS = 0.5
NUTRITION_BATCH_SIZE = 25

Scraper = Callable[[HallConfig, date], list[ParsedItem]]
NutritionFetcher = Callable[[str, str], NutritionFacts | None]  # (school slug, dish id)


def scrape_hall(hall: HallConfig, on: date) -> list[ParsedItem]:
    """Read a hall's menu with its school's menu source plug-in."""
    school = get_school(hall.school)
    return get_source(school.source).fetch_menu(school, hall, on)


def fetch_nutrition(school_slug: str, recipe_id: str) -> NutritionFacts | None:
    school = get_school(school_slug)
    return get_source(school.source).fetch_nutrition(school, recipe_id)


@dataclass
class HallResult:
    slug: str
    served_on: date
    items: int = 0
    error: str | None = None


@dataclass
class DailyReport:
    halls: list[HallResult] = field(default_factory=list)
    nutrition_fetched: int = 0
    nutrition_failed: int = 0

    @property
    def total_items(self) -> int:
        return sum(r.items for r in self.halls)

    @property
    def all_failed(self) -> bool:
        """True when every request errored, which points at a network or site problem."""
        return bool(self.halls) and all(r.error for r in self.halls)


def save_parsed(
    session_factory: sessionmaker[Session],
    slug: str,
    served_on: date,
    items: list[ParsedItem],
    demo: bool = False,
) -> int:
    with session_factory.begin() as session:
        sync_estimates(session)
        return save_menu(session, get_hall(slug), served_on, items, demo)


def scrape_halls(
    session_factory: sessionmaker[Session],
    slugs: list[str],
    served_on: date,
    scraper: Scraper = scrape_hall,
    delay: float = REQUEST_DELAY_SECONDS,
) -> list[HallResult]:
    results = []
    for i, slug in enumerate(slugs):
        result = HallResult(slug, served_on)
        try:
            items = scraper(get_hall(slug), served_on)
            if items:
                result.items = save_parsed(session_factory, slug, served_on, items)
        except requests.RequestException as exc:
            result.error = str(exc)
        log.info("%s %s: %s", slug, served_on, result.error or f"{result.items} items")
        results.append(result)
        if delay and i < len(slugs) - 1:
            time.sleep(delay)
    return results


def fetch_missing_nutrition(
    session_factory: sessionmaker[Session],
    fetcher: NutritionFetcher = fetch_nutrition,
    delay: float = REQUEST_DELAY_SECONDS,
) -> tuple[int, int]:
    """Fetch nutrition pages for dishes that don't have them yet. Returns (fetched, failed)."""
    fetched = failed = 0
    # Commit in small batches so progress is saved even if the job is stopped partway
    # (the first run can have 1,000+ dishes to fetch).
    with session_factory() as session:
        pending = items_missing_nutrition(session)
        log.info("Fetching nutrition for %d dishes", len(pending))
        for i, item in enumerate(pending):
            if i and i % NUTRITION_BATCH_SIZE == 0:
                session.commit()
                log.info("Saved nutrition for %d of %d dishes", i, len(pending))
            try:
                facts = fetcher(item.school_slug, item.recipe_id)
                if facts is None:
                    mark_nutrition_unavailable(item)
                else:
                    save_nutrition(session, item, facts)
                    fetched += 1
            except requests.RequestException as exc:
                failed += 1
                log.warning("Nutrition for %s failed: %s", item.name, exc)
            if delay and i < len(pending) - 1:
                time.sleep(delay)
        session.commit()
    return fetched, failed


def run_daily(
    session_factory: sessionmaker[Session],
    days_ahead: int = 1,
    with_nutrition: bool = True,
    scraper: Scraper = scrape_hall,
    fetcher: NutritionFetcher = fetch_nutrition,
    delay: float = REQUEST_DELAY_SECONDS,
    today: date | None = None,
    schools: list[str] | None = None,
) -> DailyReport:
    """Scrape every hall (optionally only some schools') for today and the next
    `days_ahead` days, then fill in nutrition."""
    start = today or campus_today()
    with session_factory.begin() as session:
        sync_halls(session)

    slugs = [slug for slug, hall in HALLS.items() if not schools or hall.school in schools]
    report = DailyReport()
    for offset in range(days_ahead + 1):
        report.halls += scrape_halls(
            session_factory, slugs, start + timedelta(days=offset), scraper, delay
        )
    if with_nutrition and not report.all_failed:
        report.nutrition_fetched, report.nutrition_failed = fetch_missing_nutrition(
            session_factory, fetcher, delay
        )
    return report
