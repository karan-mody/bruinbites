import json
from datetime import date
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.db import get_session
from app.ingest import save_menu, save_nutrition, sync_estimates, sync_halls
from app.main import app
from app.models import MenuItem
from app.schools import get_hall
from app.sources import bonappetit
from app.sources.base import NutritionFacts
from app.sources.ucla import parse_menu

DAY = date(2027, 1, 6)
FIXTURES = Path(__file__).parent / "fixtures"
SAMPLE_NUTRITION = FIXTURES / "sample_nutrition.json"
BON_APPETIT_HTML = (FIXTURES / "sources" / "bonappetit_day.html").read_text()

DE_NEVE_HTML = """
<main>
  <h2>Lunch</h2>
  <div class="meal-station"><h2>The Kitchen</h2>
    <section class="recipe-card">
      <h3><a href="/menu-item/?recipe=9001">Seitan Power Bowl</a></h3>
      <img class="nutrition-icon" alt="Vegan Menu Option">
    </section>
  </div>
</main>
"""


@pytest.fixture
def client(session, sample_html):
    sync_estimates(session)
    sync_halls(session)
    save_menu(session, get_hall("bruin-plate"), DAY, parse_menu(sample_html))
    save_menu(session, get_hall("de-neve"), DAY, parse_menu(DE_NEVE_HTML))
    # A Claremont hall with inline nutrition, to check plans stay within a student's school.
    save_menu(session, get_hall("cmc-collins"), DAY, bonappetit.parse_day(BON_APPETIT_HTML))
    demo = json.loads(SAMPLE_NUTRITION.read_text())["items"]
    demo["Seitan Power Bowl"] = dict(
        serving_size="1 bowl", calories=420, protein_g=38, carbs_g=40, fat_g=10
    )
    for name, values in demo.items():
        for item in session.scalars(select(MenuItem).where(MenuItem.name == name)):
            save_nutrition(session, item, NutritionFacts(**values))
    session.commit()
    app.dependency_overrides[get_session] = lambda: session
    yield TestClient(app)
    app.dependency_overrides.clear()


def plan(client, **params):
    return client.get("/api/plan", params={"protein": 120, "calories": 2000, **params})


def test_plans_breakfast_lunch_and_dinner(client):
    body = plan(client).json()
    assert body["date"] == DAY.isoformat()
    assert [m["meal"] for m in body["meals"]] == ["breakfast", "lunch", "dinner"]
    assert body["missing_meals"] == []
    for meal in body["meals"]:
        assert meal["dishes"]
        assert all(0.5 <= d["servings"] <= 2 for d in meal["dishes"])


def test_totals_match_the_meals(client):
    body = plan(client).json()
    assert body["totals"]["protein_g"] == pytest.approx(
        sum(m["totals"]["protein_g"] for m in body["meals"]), abs=0.2
    )
    assert body["totals"]["protein_g"] >= 100


def test_mixes_halls_to_reach_a_high_protein_target(client):
    # De Neve's seitan bowl is the leanest protein source, so a demanding target uses it.
    body = plan(client, protein=170, calories=2000).json()
    lunch = next(m for m in body["meals"] if m["meal"] == "lunch")
    assert lunch["hall"]["slug"] == "de-neve"
    assert "Seitan Power Bowl" in {d["name"] for d in lunch["dishes"]}
    assert {m["hall"]["slug"] for m in body["meals"]} == {"bruin-plate", "de-neve"}


def test_plans_stay_within_the_school(client):
    ucla = plan(client).json()
    assert all(m["hall"]["school"] == "ucla" for m in ucla["meals"])

    pitzer = plan(client, school="pitzer", meals="dinner", protein=30, calories=600).json()
    # Pitzer students can eat at Collins (CMC), the only Claremont hall with a menu here.
    assert [m["hall"]["slug"] for m in pitzer["meals"]] == ["cmc-collins"]
    assert pitzer["meals"][0]["dishes"][0]["name"] == "Tofu Banh Mi Bowl"


def test_cannot_plan_with_another_schools_hall(client):
    response = plan(client, halls="cmc-collins")
    assert response.status_code == 422
    assert "Not a UCLA dining hall" in response.json()["detail"]


def test_halls_filter(client):
    body = plan(client, halls="bruin-plate").json()
    assert {m["hall"]["slug"] for m in body["meals"]} == {"bruin-plate"}


def test_preferences_apply(client):
    body = plan(client, diet="vegan", avoid="soy").json()
    names = {d["name"] for m in body["meals"] for d in m["dishes"]}
    assert names
    assert not names & {"Greek Yogurt Parfait", "Lemongrass Tofu Bowl", "Grilled Tempeh Skewers"}


def test_only_some_meals(client):
    body = plan(client, meals="lunch,dinner").json()
    assert [m["meal"] for m in body["meals"]] == ["lunch", "dinner"]


@pytest.mark.parametrize(
    "params",
    [{"meals": "second-breakfast"}, {"halls": "hogwarts"}, {"protein": 0}, {"diet": "keto"}],
)
def test_invalid_input_is_422(client, params):
    assert plan(client, **params).status_code == 422


def test_requires_targets(client):
    assert client.get("/api/plan").status_code == 422


def test_plan_says_when_it_uses_demo_menus(client, session):
    assert plan(client).json()["is_demo"] is False
    from sqlalchemy import update

    from app.models import MenuOffering

    session.execute(update(MenuOffering).values(is_demo=True))
    session.commit()
    assert plan(client).json()["is_demo"] is True
