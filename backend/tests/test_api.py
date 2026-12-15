from datetime import date

import pytest
from fastapi.testclient import TestClient

from app.db import get_session
from app.ingest import save_menu, sync_estimates
from app.main import app
from app.scraper.halls import get_hall
from app.scraper.parser import parse_menu

DAY = date(2027, 1, 6)


@pytest.fixture
def client(session, sample_html):
    sync_estimates(session)
    save_menu(session, get_hall("bruin-plate"), DAY, parse_menu(sample_html))
    session.commit()
    app.dependency_overrides[get_session] = lambda: session
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_health(client):
    assert client.get("/api/health").json() == {"status": "ok"}


def test_lists_halls(client):
    assert [h["slug"] for h in client.get("/api/halls").json()] == ["bruin-plate"]


def test_lists_menu_dates(client):
    assert client.get("/api/halls/bruin-plate/dates").json() == [DAY.isoformat()]


def test_menu_defaults_to_latest_date_and_groups_by_meal(client):
    body = client.get("/api/halls/bruin-plate/menu").json()
    assert body["date"] == DAY.isoformat()
    assert list(body["meals"]) == ["breakfast", "lunch", "dinner"]


def test_vegetarian_filter(client):
    body = client.get("/api/halls/bruin-plate/menu", params={"vegetarian": True}).json()
    items = [i for meal in body["meals"].values() for i in meal]
    assert items and all(i["is_vegetarian"] for i in items)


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
