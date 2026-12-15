"""Command-line entry points.

python -m app.cli scrape                   # today's Bruin Plate menu
python -m app.cli scrape --hall bruin-plate --date 2027-01-06
python -m app.cli load-html page.html --date 2027-01-06   # import a saved page
python -m app.cli load-sample              # demo data, no network needed
python -m app.cli estimates                # reload protein_estimates.json
"""

import argparse
from datetime import date
from pathlib import Path

from app.db import SessionLocal, init_db
from app.ingest import apply_estimates, save_menu, sync_estimates
from app.scraper.fetch import scrape_hall
from app.scraper.halls import HALLS, get_hall
from app.scraper.parser import parse_menu

SAMPLE_PAGE = (
    Path(__file__).resolve().parent.parent / "tests" / "fixtures" / "bruin_plate_sample.html"
)


def _save(hall_slug: str, served_on: date, items) -> None:
    hall = get_hall(hall_slug)
    with SessionLocal.begin() as session:
        sync_estimates(session)
        count = save_menu(session, hall, served_on, items)
    vegetarian = sum(i.is_vegetarian for i in items)
    print(f"Saved {count} items ({vegetarian} vegetarian) for {hall.name} on {served_on}.")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="bruinbites")
    sub = parser.add_subparsers(dest="command", required=True)

    scrape = sub.add_parser("scrape", help="Scrape a hall's menu from dining.ucla.edu")
    scrape.add_argument("--hall", default="bruin-plate", choices=sorted(HALLS))
    scrape.add_argument("--date", type=date.fromisoformat, default=date.today())

    load_html = sub.add_parser("load-html", help="Import a saved hall page")
    load_html.add_argument("path", type=Path)
    load_html.add_argument("--hall", default="bruin-plate", choices=sorted(HALLS))
    load_html.add_argument("--date", type=date.fromisoformat, default=date.today())

    sample = sub.add_parser("load-sample", help="Load demo menu data (no network)")
    sample.add_argument("--date", type=date.fromisoformat, default=date.today())

    sub.add_parser("estimates", help="Reload protein estimates and re-match all dishes")

    args = parser.parse_args(argv)
    init_db()

    if args.command == "scrape":
        items = scrape_hall(get_hall(args.hall), args.date)
        if not items:
            print("No menu items found (the hall may be closed that day).")
            return
        _save(args.hall, args.date, items)
    elif args.command == "load-html":
        _save(args.hall, args.date, parse_menu(args.path.read_text()))
    elif args.command == "load-sample":
        _save("bruin-plate", args.date, parse_menu(SAMPLE_PAGE.read_text()))
    elif args.command == "estimates":
        with SessionLocal.begin() as session:
            sync_estimates(session)
            matched = apply_estimates(session)
        print(f"Matched protein estimates for {matched} dishes.")


if __name__ == "__main__":
    main()
