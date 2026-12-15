"""UC Santa Barbara dining commons: a week menu page per commons.

``apps.dining.ucsb.edu/menu/week?dc=<code>`` has, for each meal, a heading followed by a
table with one column per day (headers like "Mon 11/30"). A row whose day cells are all
empty names a station (in its first cell); the next rows hold that station's dishes, one
cell per day, separated by ``<br>``. Dishes carry tags in parentheses: "(v)" vegetarian,
"(vgn)" vegan, "(w/nuts)".

UCSB doesn't publish nutrition numbers, so protein comes from the hand-entered estimates.
"""

from __future__ import annotations

import re
from datetime import date
from typing import TYPE_CHECKING

from bs4 import BeautifulSoup, Tag

from app.sources.base import (
    NutritionFacts,
    ParsedItem,
    clean_text,
    http_get,
    meal_period_key,
    tags_from_labels,
)

if TYPE_CHECKING:
    from app.schools import HallConfig, SchoolConfig

WEEK_URL = "https://apps.dining.ucsb.edu/menu/week"
_TAG = re.compile(r"\(([^)]*)\)")
_TAG_LABELS = {"v": "vegetarian", "vgn": "vegan", "w/nuts": "w/ nuts"}


def _meal_for(table: Tag) -> str | None:
    heading = table.find_previous(["h1", "h2", "h3", "h4"])
    return meal_period_key(heading.get_text()) if heading else None


def _day_column(table: Tag, on: date) -> int | None:
    header = table.find("tr")
    if header is None:
        return None
    for i, cell in enumerate(header.find_all(["th", "td"])):
        match = re.search(r"(\d{1,2})/(\d{1,2})", cell.get_text())
        if match and (int(match.group(1)), int(match.group(2))) == (on.month, on.day):
            return i
    return None


def _dishes(cell: Tag) -> list[tuple[str, list[str]]]:
    lines = [clean_text(t) for t in cell.get_text("\n").split("\n")]
    dishes = []
    for line in filter(None, lines):
        labels = [_TAG_LABELS.get(t.strip().lower(), t) for t in _TAG.findall(line)]
        name = clean_text(_TAG.sub("", line))
        if name:
            dishes.append((name, tags_from_labels(labels)))
    return dishes


def parse_week(html: str, on: date) -> list[ParsedItem]:
    soup = BeautifulSoup(html, "html.parser")
    items: list[ParsedItem] = []
    for table in soup.find_all("table"):
        meal = _meal_for(table)
        column = _day_column(table, on)
        if not meal or column is None:
            continue
        station = "Menu"
        for row in table.find_all("tr")[1:]:
            cells = row.find_all(["th", "td"])
            day_cells = cells[1:]
            if (
                cells
                and clean_text(cells[0].get_text())
                and not any(clean_text(c.get_text()) for c in day_cells)
            ):
                station = clean_text(cells[0].get_text())
                continue
            if column < len(cells):
                for name, tags in _dishes(cells[column]):
                    items.append(ParsedItem(name, station, meal, tags))
    return items


class UCSBSource:
    name = "ucsb"

    def fetch_menu(self, school: SchoolConfig, hall: HallConfig, on: date) -> list[ParsedItem]:
        return parse_week(http_get(WEEK_URL, {"dc": hall.params["code"]}).text, on)

    def fetch_nutrition(self, school: SchoolConfig, recipe_id: str) -> NutritionFacts | None:
        return None  # not published
