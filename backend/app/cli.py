"""Command-line entry points.

python -m app.cli scrape                   # today's Bruin Plate menu + nutrition
python -m app.cli scrape --hall bruin-plate --date 2027-01-06
python -m app.cli scrape --skip-nutrition  # menu only (faster)
python -m app.cli nutrition                # fetch nutrition for dishes still missing it
python -m app.cli daily                    # scheduled job: every hall, today + tomorrow
python -m app.cli load-html page.html --date 2027-01-06   # import a saved page
python -m app.cli load-sample              # demo data, no network needed
python -m app.cli estimates                # reload protein_estimates.json
"""

import argparse
import json
from datetime import date
from pathlib import Path

from sqlalchemy import select

from app.clock import campus_today
from app.db import SessionLocal, init_db
from app.ingest import apply_estimates, save_nutrition, sync_estimates, sync_halls
from app.jobs import (
    HallResult,
    fetch_missing_nutrition,
    run_daily,
    save_parsed,
    scrape_halls,
)
from app.models import MenuItem
from app.schools import HALLS, SCHOOLS
from app.sources import bonappetit
from app.sources.base import NutritionFacts, ParsedItem
from app.sources.ucla import parse_menu

FIXTURES = Path(__file__).resolve().parent.parent / "tests" / "fixtures"
SAMPLE_PAGES = {
    "bruin-plate": FIXTURES / "bruin_plate_sample.html",
    "de-neve": FIXTURES / "de_neve_sample.html",
}
SAMPLE_NUTRITION = FIXTURES / "sample_nutrition.json"
# A Claremont café page (Bon Appétit), so switching to CMC, Scripps or Pitzer shows a menu.
SAMPLE_CLAREMONT = ("cmc-collins", FIXTURES / "sources" / "bonappetit_day.html")


def _save(hall_slug: str, served_on: date, items: list[ParsedItem], demo: bool = False) -> None:
    count = save_parsed(SessionLocal, hall_slug, served_on, items, demo)
    vegetarian = sum(i.is_vegetarian for i in items)
    print(f"Saved {count} items ({vegetarian} vegetarian) for {hall_slug} on {served_on}.")


def _print_results(results: list[HallResult]) -> None:
    for r in results:
        status = (
            f"error: {r.error}" if r.error else f"{r.items} items" if r.items else "no menu posted"
        )
        print(f"  {r.served_on}  {r.slug:<20} {status}")


def load_sample(served_on: date) -> None:
    for slug, page in SAMPLE_PAGES.items():
        _save(slug, served_on, parse_menu(page.read_text()), demo=True)
    claremont_slug, claremont_page = SAMPLE_CLAREMONT
    _save(claremont_slug, served_on, bonappetit.parse_day(claremont_page.read_text()), demo=True)
    demo = json.loads(SAMPLE_NUTRITION.read_text())["items"]
    with SessionLocal.begin() as session:
        for name, values in demo.items():
            for item in session.scalars(select(MenuItem).where(MenuItem.name == name)):
                save_nutrition(session, item, NutritionFacts(**values))
    print(f"Loaded demo nutrition for {len(demo)} dishes.")
    print("These are sample menus, labeled 'Demo data' on the site. A real scrape of the")
    print("same hall and day replaces them; delete bruinbites.db to remove them entirely.")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="bruinbites")
    sub = parser.add_subparsers(dest="command", required=True)

    scrape = sub.add_parser("scrape", help="Scrape a hall's menu from dining.ucla.edu")
    scrape.add_argument("--hall", default="bruin-plate", choices=["all", *sorted(HALLS)])
    scrape.add_argument("--date", type=date.fromisoformat, default=campus_today())
    scrape.add_argument("--skip-nutrition", action="store_true", help="Skip nutrition pages")

    sub.add_parser("nutrition", help="Fetch nutrition pages for dishes missing them")

    daily = sub.add_parser("daily", help="Scheduled job: every hall, today and upcoming days")
    daily.add_argument("--days-ahead", type=int, default=1)
    daily.add_argument("--skip-nutrition", action="store_true")
    daily.add_argument("--school", action="append", choices=sorted(SCHOOLS), help="Repeatable")

    load_html = sub.add_parser("load-html", help="Import a saved hall page")
    load_html.add_argument("path", type=Path)
    load_html.add_argument("--hall", default="bruin-plate", choices=sorted(HALLS))
    load_html.add_argument("--date", type=date.fromisoformat, default=campus_today())

    sample = sub.add_parser("load-sample", help="Load demo menu data (no network)")
    sample.add_argument("--date", type=date.fromisoformat, default=campus_today())

    sub.add_parser("estimates", help="Reload protein estimates and re-match all dishes")

    args = parser.parse_args(argv)
    init_db()

    with SessionLocal.begin() as session:
        sync_halls(session)

    if args.command == "scrape":
        slugs = list(HALLS) if args.hall == "all" else [args.hall]
        _print_results(scrape_halls(SessionLocal, slugs, args.date))
        if not args.skip_nutrition:
            fetched, failed = fetch_missing_nutrition(SessionLocal)
            print(f"Nutrition: {fetched} fetched, {failed} failed.")
    elif args.command == "nutrition":
        fetched, failed = fetch_missing_nutrition(SessionLocal)
        print(f"Nutrition: {fetched} fetched, {failed} failed.")
    elif args.command == "daily":
        report = run_daily(
            SessionLocal,
            days_ahead=args.days_ahead,
            with_nutrition=not args.skip_nutrition,
            schools=args.school,
        )
        _print_results(report.halls)
        print(
            f"Saved {report.total_items} menu entries. Nutrition: "
            f"{report.nutrition_fetched} fetched, {report.nutrition_failed} failed."
        )
        if report.all_failed:
            # Non-zero exit makes the scheduled GitHub Action show as failed.
            raise SystemExit("Every hall request failed; check the network or the site layout.")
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
