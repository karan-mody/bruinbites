from datetime import date

import pytest
import requests
from sqlalchemy import func, select
from sqlalchemy.orm import sessionmaker

from app.jobs import run_daily
from app.models import MenuItem, MenuOffering
from app.schools import HALLS
from app.sources.base import NutritionFacts
from app.sources.ucla import parse_menu

TODAY = date(2027, 1, 6)


@pytest.fixture
def session_factory(session):
    return sessionmaker(bind=session.get_bind(), expire_on_commit=False)


def fake_scraper(sample_html, failing=()):
    """Bruin Plate serves the sample menu, halls in `failing` error, the rest are closed."""

    def scrape(hall, served_on):
        if hall.slug in failing:
            raise requests.ConnectionError("connection refused")
        return parse_menu(sample_html) if hall.slug == "bruin-plate" else []

    return scrape


def fake_fetcher(school, recipe_id):
    return NutritionFacts(serving_size="1 cup", calories=200, protein_g=10)


def test_scrapes_every_hall_for_today_and_tomorrow(session_factory, sample_html):
    calls = []

    def scraper(hall, served_on):
        calls.append((hall.slug, served_on))
        return fake_scraper(sample_html)(hall, served_on)

    report = run_daily(
        session_factory, days_ahead=1, scraper=scraper, fetcher=fake_fetcher, delay=0, today=TODAY
    )
    assert len(calls) == 2 * len(HALLS)
    assert {d for _, d in calls} == {TODAY, date(2027, 1, 7)}
    assert report.total_items == 2 * 27
    with session_factory() as s:
        assert s.scalar(select(func.count(MenuOffering.id))) == 54


def test_fetches_nutrition_once_per_dish(session_factory, sample_html):
    fetched = []

    def fetcher(school, recipe_id):
        fetched.append((school, recipe_id))
        return fake_fetcher(school, recipe_id)

    kwargs = dict(scraper=fake_scraper(sample_html), fetcher=fetcher, delay=0, today=TODAY)
    report = run_daily(session_factory, **kwargs)
    assert report.nutrition_fetched == 27
    run_daily(session_factory, **kwargs)  # second run: nothing new to fetch
    assert len(fetched) == 27
    with session_factory() as s:
        assert s.scalar(select(func.count()).where(MenuItem.protein_source == "nutrition")) == 27


def test_one_failing_hall_does_not_stop_the_others(session_factory, sample_html):
    report = run_daily(
        session_factory,
        days_ahead=0,
        scraper=fake_scraper(sample_html, failing={"de-neve"}),
        fetcher=fake_fetcher,
        delay=0,
        today=TODAY,
    )
    errors = {r.slug for r in report.halls if r.error}
    assert errors == {"de-neve"}
    assert report.total_items == 27
    assert not report.all_failed


def test_all_halls_failing_is_reported(session_factory, sample_html):
    report = run_daily(
        session_factory,
        days_ahead=0,
        scraper=fake_scraper(sample_html, failing=set(HALLS)),
        fetcher=fake_fetcher,
        delay=0,
        today=TODAY,
    )
    assert report.all_failed
    assert report.nutrition_fetched == 0
