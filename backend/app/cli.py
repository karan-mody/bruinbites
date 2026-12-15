"""Command-line entry points.

python -m app.cli scrape                   # today's Bruin Plate menu + nutrition
python -m app.cli scrape --hall bruin-plate --date 2027-01-06
python -m app.cli scrape --skip-nutrition  # menu only (faster)
python -m app.cli nutrition                # fetch nutrition for dishes still missing it
python -m app.cli load-html page.html --date 2027-01-06   # import a saved page
python -m app.cli load-sample              # demo data, no network needed
python -m app.cli estimates                # reload protein_estimates.json
"""

import argparse
import json
import time
from datetime import date
from pathlib import Path

import requests
from sqlalchemy import select

from app.db import SessionLocal, init_db
from app.ingest import (
    apply_estimates,
    items_missing_nutrition,
    save_menu,
    save_nutrition,
    sync_estimates,
    sync_halls,
)
from app.models import MenuItem
from app.scraper.fetch import fetch_nutrition, scrape_hall
from app.scraper.halls import HALLS, get_hall
from app.scraper.nutrition import NutritionFacts
from app.scraper.parser import ParsedItem, parse_menu

FIXTURES = Path(__file__).resolve().parent.parent / "tests" / "fixtures"
SAMPLE_PAGE = FIXTURES / "bruin_plate_sample.html"
SAMPLE_NUTRITION = FIXTURES / "sample_nutrition.json"

# Pause between nutrition page requests, to be polite to UCLA's server.
REQUEST_DELAY_SECONDS = 0.5


def _save(hall_slug: str, served_on: date, items: list[ParsedItem]) -> None:
    hall = get_hall(hall_slug)
    with SessionLocal.begin() as session:
        sync_estimates(session)
        count = save_menu(session, hall, served_on, items)
    vegetarian = sum(i.is_vegetarian for i in items)
    print(f"Saved {count} items ({vegetarian} vegetarian) for {hall.name} on {served_on}.")


def scrape_one(slug: str, served_on: date) -> None:
    hall = get_hall(slug)
    try:
        items = scrape_hall(hall, served_on)
    except requests.RequestException as exc:
        print(f"! {hall.name}: {exc}")
        return
    if not items:
        print(f"{hall.name}: no menu items found (it may be closed that day).")
        return
    _save(slug, served_on, items)


def fetch_missing_nutrition() -> None:
    with SessionLocal.begin() as session:
        pending = items_missing_nutrition(session)
        print(f"Fetching nutrition for {len(pending)} dishes...")
        for i, item in enumerate(pending, start=1):
            try:
                save_nutrition(session, item, fetch_nutrition(item.recipe_id))
            except requests.RequestException as exc:
                print(f"  ! {item.name}: {exc}")
            if i < len(pending):
                time.sleep(REQUEST_DELAY_SECONDS)


def load_sample(served_on: date) -> None:
    _save("bruin-plate", served_on, parse_menu(SAMPLE_PAGE.read_text()))
    demo = json.loads(SAMPLE_NUTRITION.read_text())["items"]
    with SessionLocal.begin() as session:
        for name, values in demo.items():
            for item in session.scalars(select(MenuItem).where(MenuItem.name == name)):
                save_nutrition(session, item, NutritionFacts(**values))
    print(f"Loaded demo nutrition for {len(demo)} dishes.")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="bruinbites")
    sub = parser.add_subparsers(dest="command", required=True)

    scrape = sub.add_parser("scrape", help="Scrape a hall's menu from dining.ucla.edu")
    scrape.add_argument("--hall", default="bruin-plate", choices=["all", *sorted(HALLS)])
    scrape.add_argument("--date", type=date.fromisoformat, default=date.today())
    scrape.add_argument("--skip-nutrition", action="store_true", help="Skip nutrition pages")

    sub.add_parser("nutrition", help="Fetch nutrition pages for dishes missing them")

    load_html = sub.add_parser("load-html", help="Import a saved hall page")
    load_html.add_argument("path", type=Path)
    load_html.add_argument("--hall", default="bruin-plate", choices=sorted(HALLS))
    load_html.add_argument("--date", type=date.fromisoformat, default=date.today())

    sample = sub.add_parser("load-sample", help="Load demo menu data (no network)")
    sample.add_argument("--date", type=date.fromisoformat, default=date.today())

    sub.add_parser("estimates", help="Reload protein estimates and re-match all dishes")

    args = parser.parse_args(argv)
    init_db()

    with SessionLocal.begin() as session:
        sync_halls(session)

    if args.command == "scrape":
        slugs = list(HALLS) if args.hall == "all" else [args.hall]
        for i, slug in enumerate(slugs):
            scrape_one(slug, args.date)
            if i < len(slugs) - 1:
                time.sleep(REQUEST_DELAY_SECONDS)
        if not args.skip_nutrition:
            fetch_missing_nutrition()
    elif args.command == "nutrition":
        fetch_missing_nutrition()
    elif args.command == "load-html":
        _save(args.hall, args.date, parse_menu(args.path.read_text()))
    elif args.command == "load-sample":
        load_sample(args.date)
    elif args.command == "estimates":
        with SessionLocal.begin() as session:
            sync_estimates(session)
            matched = apply_estimates(session)
        print(f"Matched protein estimates for {matched} dishes.")


if __name__ == "__main__":
    main()
