"""Network access for the scraper, kept separate from parsing so parsing stays testable."""

from datetime import date

import requests

from app.scraper.halls import HallConfig
from app.scraper.nutrition import NutritionFacts, parse_nutrition
from app.scraper.parser import ParsedItem, parse_menu

USER_AGENT = "BruinBites/0.1 (student project; menu scraper)"
TIMEOUT_SECONDS = 15


def fetch_hall_html(hall: HallConfig, on: date) -> str:
    response = requests.get(
        hall.url,
        params={"date": on.isoformat()},
        headers={"User-Agent": USER_AGENT},
        timeout=TIMEOUT_SECONDS,
    )
    response.raise_for_status()
    return response.text


def scrape_hall(hall: HallConfig, on: date) -> list[ParsedItem]:
    return parse_menu(fetch_hall_html(hall, on))


NUTRITION_URL = "https://dining.ucla.edu/menu-item/"


def fetch_nutrition(recipe_id: str) -> NutritionFacts:
    response = requests.get(
        NUTRITION_URL,
        params={"recipe": recipe_id},
        headers={"User-Agent": USER_AGENT},
        timeout=TIMEOUT_SECONDS,
    )
    response.raise_for_status()
    return parse_nutrition(response.text)
