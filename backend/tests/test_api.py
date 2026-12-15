from datetime import date

import pytest
from fastapi.testclient import TestClient

from app.db import get_session
from app.ingest import save_menu, sync_estimates, sync_halls
from app.main import app
from app.schools import HALLS, get_hall
from app.sources.ucla import parse_menu

DAY = date(2027, 1, 6)


@pytest.fixture
def client(session, sample_html):
    sync_estimates(session)
    sync_halls(session)
    save_menu(session, get_hall("bruin-plate"), DAY, parse_menu(sample_html))
    session.commit()
    app.dependency_overrides[get_session] = lambda: session
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_health(client):
    assert client.get("/api/health").json() == {"status": "ok"}


def test_lists_ucla_halls_residential_first_by_default(client):
    halls = client.get("/api/halls").json()
    assert len(halls) == len([h for h in HALLS.values() if h.school == "ucla"])
    assert {h["school"] for h in halls} == {"ucla"}
    assert halls[0]["slug"] == "bruin-plate"
    kinds = [h["kind"] for h in halls]
    assert kinds == sorted(kinds, key=lambda k: k != "residential")


def test_hall_list_shows_which_halls_have_menus(client):
    halls = {h["slug"]: h for h in client.get("/api/halls").json()}
    assert halls["bruin-plate"]["latest_menu_date"] == DAY.isoformat()
    assert halls["de-neve"]["latest_menu_date"] is None


def test_hall_without_menus_is_404(client):
    response = client.get("/api/halls/de-neve/combos")
    assert response.status_code == 404
    assert "No menus saved" in response.json()["detail"]


def test_lists_menu_dates(client):
    assert client.get("/api/halls/bruin-plate/dates").json() == [DAY.isoformat()]


def test_menu_defaults_to_latest_date_and_groups_by_meal(client):
    body = client.get("/api/halls/bruin-plate/menu").json()
    assert body["date"] == DAY.isoformat()
    assert list(body["meals"]) == ["breakfast", "lunch", "dinner"]


def _menu_items(client, **params):
    body = client.get("/api/halls/bruin-plate/menu", params=params).json()
    return [i for meal in body["meals"].values() for i in meal]


def test_menu_is_vegetarian_by_default(client):
    items = _menu_items(client)
    assert items and all(i["is_vegetarian"] for i in items)
    assert len(_menu_items(client, diet="any")) == 27


def test_vegan_preference(client):
    items = _menu_items(client, diet="vegan")
    assert items and all(i["is_vegan"] for i in items)


def test_avoid_allergens_and_exclude_words(client):
    names = {i["name"] for i in _menu_items(client, avoid=["milk", "soy"], exclude="pizza")}
    assert "Cheese Pizza" not in names  # milk, and excluded word
    assert "Lemongrass Tofu Bowl" not in names  # soy
    assert "Chana Masala" in names


def test_combos_respect_preferences(client):
    body = client.get(
        "/api/halls/bruin-plate/combos", params={"meal": "dinner", "avoid": "milk,soy"}
    ).json()
    names = {d["name"] for c in body["combos"] for d in c["dishes"]}
    assert names and not names & {
        "Paneer Tikka Salad",
        "Grilled Tempeh Skewers",
        "Margherita Pizza",
    }


def test_invalid_preference_is_422(client):
    assert client.get("/api/halls/bruin-plate/combos", params={"diet": "keto"}).status_code == 422


def test_top_combos_for_dinner(client):
    body = client.get(
        "/api/halls/bruin-plate/combos", params={"date": DAY.isoformat(), "meal": "dinner"}
    ).json()
    assert body["meal"] == "dinner"
    assert body["available_meals"] == ["breakfast", "lunch", "dinner"]
    assert len(body["combos"]) == 3
    best = body["combos"][0]
    assert best["total_protein_g"] == 42  # tempeh 17 + paneer 14 + margherita pizza 11
    assert all(len(c["dishes"]) == 3 for c in body["combos"])


def test_combos_default_to_first_meal(client):
    assert client.get("/api/halls/bruin-plate/combos").json()["meal"] == "breakfast"


def test_unknown_hall_is_404(client):
    assert client.get("/api/halls/nope/combos").status_code == 404


def test_unknown_meal_is_404(client):
    response = client.get("/api/halls/bruin-plate/combos", params={"meal": "brunch"})
    assert response.status_code == 404


def test_date_without_menu_is_404(client):
    response = client.get("/api/halls/bruin-plate/combos", params={"date": "2027-02-01"})
    assert response.status_code == 404


def test_combos_include_macros_and_serving_sizes(client, session):
    from sqlalchemy import select

    from app.ingest import save_nutrition
    from app.models import MenuItem
    from app.sources.base import NutritionFacts

    values = {
        "Grilled Tempeh Skewers": (22.5, 310, 18.0, 16.4),
        "Paneer Tikka Salad": (17.8, 330, 14.0, 22.5),
        "Margherita Pizza": (11.6, 270, 33.0, 9.9),
    }
    for name, (protein, kcal, carbs, fat) in values.items():
        item = session.scalar(select(MenuItem).where(MenuItem.name == name))
        facts = NutritionFacts(
            serving_size="1 serving", calories=kcal, protein_g=protein, carbs_g=carbs, fat_g=fat
        )
        save_nutrition(session, item, facts)
    session.commit()

    best = client.get("/api/halls/bruin-plate/combos", params={"meal": "dinner"}).json()["combos"][
        0
    ]
    assert {d["name"] for d in best["dishes"]} == set(values)
    assert best["macros"]["calories"] == 910
    assert best["macros"]["complete"] is True
    assert round(sum(best["calorie_split"].values())) == 100
    assert best["dishes"][0]["serving_size"] == "1 serving"


def test_combos_rank_by_and_max_calories_params(client):
    response = client.get(
        "/api/halls/bruin-plate/combos",
        params={"meal": "dinner", "rank_by": "lean", "max_calories": 800},
    )
    assert response.status_code == 200
    assert (
        client.get("/api/halls/bruin-plate/combos", params={"rank_by": "tastiest"}).status_code
        == 422
    )


def test_lists_another_schools_halls(client):
    halls = client.get("/api/halls", params={"school": "scripps"}).json()
    # Scripps' own hall first, then the other Claremont halls students can use.
    assert [h["slug"] for h in halls] == ["scripps-malott", "cmc-collins", "pitzer-mcconnell"]
    assert halls[1]["school"] == "cmc"
    assert client.get("/api/halls", params={"school": "hogwarts"}).status_code == 422


def test_real_menus_are_not_demo(client):
    halls = {h["slug"]: h for h in client.get("/api/halls").json()}
    assert halls["bruin-plate"]["latest_menu_is_demo"] is False
    assert client.get("/api/halls/bruin-plate/combos").json()["is_demo"] is False


def test_sample_menus_are_labeled_demo(client, session, sample_html):
    save_menu(session, get_hall("de-neve"), DAY, parse_menu(sample_html), demo=True)
    session.commit()
    halls = {h["slug"]: h for h in client.get("/api/halls").json()}
    assert halls["de-neve"]["latest_menu_is_demo"] is True
    assert client.get("/api/halls/de-neve/combos").json()["is_demo"] is True
    assert client.get("/api/halls/de-neve/menu").json()["is_demo"] is True

    # A real scrape of the same hall and day replaces the demo menu.
    save_menu(session, get_hall("de-neve"), DAY, parse_menu(sample_html))
    session.commit()
    assert client.get("/api/halls/de-neve/combos").json()["is_demo"] is False
