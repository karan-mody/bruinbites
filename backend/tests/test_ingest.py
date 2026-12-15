from datetime import date

from sqlalchemy import func, select

from app.ingest import save_menu, sync_estimates
from app.models import MenuItem, MenuOffering
from app.scraper.halls import get_hall
from app.scraper.parser import parse_menu

DAY = date(2027, 1, 6)


def _load(session, html, day=DAY):
    sync_estimates(session)
    return save_menu(session, get_hall("bruin-plate"), day, parse_menu(html))


def test_saves_items_and_offerings(session, sample_html):
    assert _load(session, sample_html) == 27
    assert session.scalar(select(func.count(MenuOffering.id))) == 27


def test_rescraping_same_day_replaces_instead_of_duplicating(session, sample_html):
    _load(session, sample_html)
    _load(session, sample_html)
    assert session.scalar(select(func.count(MenuOffering.id))) == 27


def test_dishes_are_shared_across_days(session, sample_html):
    _load(session, sample_html, date(2027, 1, 6))
    _load(session, sample_html, date(2027, 1, 7))
    assert session.scalar(select(func.count(MenuOffering.id))) == 54
    assert session.scalar(select(func.count(MenuItem.id))) == 27


def test_protein_estimates_are_applied(session, sample_html):
    _load(session, sample_html)
    tofu = session.scalar(select(MenuItem).where(MenuItem.name == "Lemongrass Tofu Bowl"))
    assert tofu.protein_g == 14
    assert tofu.protein_source == "estimate"


def test_real_nutrition_data_is_never_overwritten(session, sample_html):
    _load(session, sample_html)
    tofu = session.scalar(select(MenuItem).where(MenuItem.name == "Lemongrass Tofu Bowl"))
    tofu.protein_g, tofu.protein_source = 22.0, "nutrition"
    _load(session, sample_html)
    assert tofu.protein_g == 22.0
