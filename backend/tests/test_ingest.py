from datetime import date

from sqlalchemy import func, select

from app.ingest import items_missing_nutrition, save_menu, save_nutrition, sync_estimates
from app.models import MenuItem, MenuOffering
from app.scraper.halls import get_hall
from app.scraper.nutrition import NutritionFacts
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


def _tofu(session):
    return session.scalar(select(MenuItem).where(MenuItem.name == "Lemongrass Tofu Bowl"))


def test_dishes_are_matched_by_recipe_id(session, sample_html):
    _load(session, sample_html)
    renamed = sample_html.replace("Lemongrass Tofu Bowl", "Lemongrass Tofu Rice Bowl")
    _load(session, renamed, date(2027, 1, 7))
    # Same recipe id, so it's the same dish (renamed), not a new one.
    assert session.scalar(select(func.count(MenuItem.id))) == 27


def test_items_missing_nutrition(session, sample_html):
    _load(session, sample_html)
    assert len(items_missing_nutrition(session)) == 27
    save_nutrition(session, _tofu(session), NutritionFacts(protein_g=21.6, calories=412))
    assert len(items_missing_nutrition(session)) == 26


def test_nutrition_replaces_estimate(session, sample_html):
    _load(session, sample_html)
    facts = NutritionFacts(
        serving_size="1 1/2 cup",
        calories=412,
        protein_g=21.6,
        carbs_g=49.5,
        fat_g=14.2,
        ingredients=["Tofu", "Shiitake Mushrooms"],
        allergens=["Soy", "Wheat"],
    )
    save_nutrition(session, _tofu(session), facts)
    tofu = _tofu(session)
    assert (tofu.protein_g, tofu.protein_source) == (21.6, "nutrition")
    assert (tofu.calories, tofu.carbs_g, tofu.fat_g) == (412, 49.5, 14.2)
    assert tofu.serving_size == "1 1/2 cup"
    assert tofu.allergens == "Soy,Wheat"
    # Re-scraping the menu keeps the real value.
    _load(session, sample_html)
    assert _tofu(session).protein_g == 21.6


def test_nutrition_without_protein_keeps_estimate(session, sample_html):
    _load(session, sample_html)
    save_nutrition(session, _tofu(session), NutritionFacts(calories=400))
    assert (_tofu(session).protein_g, _tofu(session).protein_source) == (14, "estimate")
