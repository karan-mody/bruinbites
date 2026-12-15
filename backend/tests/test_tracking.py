from datetime import date, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from app import main, tracking
from app.auth import _hash
from app.db import get_session
from app.main import app
from app.models import AuthSession, Student

TODAY = date(2027, 1, 13)  # a Wednesday


# --- Streaks (pure) ------------------------------------------------------------------------


def days(*offsets: int) -> set[date]:
    return {TODAY - timedelta(days=o) for o in offsets}


@pytest.mark.parametrize(
    ("on_target", "current", "longest"),
    [
        (set(), 0, 0),
        (days(0, 1, 2), 3, 3),
        (days(1, 2), 2, 2),  # today isn't over yet, so it doesn't break the streak
        (days(2, 3), 0, 2),  # missed yesterday
        (days(0, 5, 6, 7, 8), 1, 4),
    ],
)
def test_streaks(on_target, current, longest):
    assert tracking.streaks(on_target, TODAY) == tracking.Streaks(current, longest)


def test_on_target_rule():
    goals = tracking.Goals(protein_g=100, calories=2000)
    assert goals.on_target(tracking.DayTotals(calories=2200, protein_g=95))
    assert not goals.on_target(tracking.DayTotals(calories=2201, protein_g=120))
    assert not goals.on_target(tracking.DayTotals(calories=1500, protein_g=94))
    assert not tracking.Goals(None, None).on_target(tracking.DayTotals(protein_g=500))


# --- API -----------------------------------------------------------------------------------


@pytest.fixture
def client(session, monkeypatch):
    monkeypatch.setattr(main, "campus_today", lambda: TODAY)
    app.dependency_overrides[get_session] = lambda: session
    yield TestClient(app)
    app.dependency_overrides.clear()


def sign_in(session, email: str) -> dict[str, str]:
    now = datetime(2027, 1, 1)
    student = Student(email=email, school_slug="ucla", created_at=now, verified_at=now)
    session.add(student)
    session.flush()
    token = f"token-{email}"
    session.add(
        AuthSession(
            token_hash=_hash(token),
            student_id=student.id,
            created_at=now,
            expires_at=now + timedelta(days=365),
        )
    )
    session.commit()
    return {"Authorization": f"Bearer {token}"}


def food(day: date, name="Tofu Bowl", protein=30.0, calories=500.0, **extra):
    return {
        "date": day.isoformat(),
        "meal": "lunch",
        "name": name,
        "hall": "bruin-plate",
        "calories": calories,
        "protein_g": protein,
        "carbs_g": 50,
        "fat_g": 15,
        "fiber_g": 6,
        **extra,
    }


@pytest.fixture
def joe(client, session):
    headers = sign_in(session, "joe@ucla.edu")
    client.put("/api/me/goals", json={"protein_g": 100, "calories": 2000}, headers=headers)
    return headers


def test_log_needs_sign_in(client):
    assert client.get("/api/log").status_code == 401
    assert client.post("/api/log", json=[food(TODAY)]).status_code == 401


def test_goals_are_saved(client, joe):
    me = client.get("/api/me", headers=joe).json()
    assert me["goals"] == {"protein_g": 100, "calories": 2000, "carbs_g": None, "fat_g": None}


def test_log_a_meal_and_see_the_day(client, joe):
    created = client.post(
        "/api/log",
        json=[food(TODAY), food(TODAY, "Greek Yogurt", protein=15, calories=150, servings=2)],
        headers=joe,
    )
    assert created.status_code == 201
    assert [e["name"] for e in created.json()] == ["Tofu Bowl", "Greek Yogurt"]

    day = client.get("/api/log", headers=joe).json()  # defaults to today
    assert day["date"] == TODAY.isoformat()
    assert day["totals"]["protein_g"] == 60  # 30 + 2 x 15
    assert day["totals"]["calories"] == 800
    assert day["on_target"] is False


def test_custom_food_and_snack(client, joe):
    custom = food(TODAY, "Protein shake", protein=40, calories=200, meal="snack", hall=None)
    assert client.post("/api/log", json=[custom], headers=joe).json()[0]["hall"] is None
    bad = client.post("/api/log", json=[food(TODAY, meal="fourth meal")], headers=joe)
    assert bad.status_code == 422


def test_change_servings_and_delete(client, joe):
    entry = client.post("/api/log", json=[food(TODAY)], headers=joe).json()[0]
    patched = client.patch(f"/api/log/{entry['id']}", json={"servings": 1.5}, headers=joe)
    assert patched.json()["servings"] == 1.5
    assert client.get("/api/log", headers=joe).json()["totals"]["protein_g"] == 45
    assert client.delete(f"/api/log/{entry['id']}", headers=joe).status_code == 204
    assert client.get("/api/log", headers=joe).json()["entries"] == []


def test_students_only_see_their_own_log(client, session, joe):
    entry = client.post("/api/log", json=[food(TODAY)], headers=joe).json()[0]
    amy = sign_in(session, "amy@ucla.edu")
    assert client.get("/api/log", headers=amy).json()["entries"] == []
    assert client.delete(f"/api/log/{entry['id']}", headers=amy).status_code == 404
    assert (
        client.patch(f"/api/log/{entry['id']}", json={"servings": 2}, headers=amy).status_code
        == 404
    )


def test_calendar_with_weekly_averages_and_streaks(client, joe):
    # Mon Jan 4 to Wed Jan 13. On target: Jan 4, 11, 12 and today. Jan 5 is short on protein.
    on_target = [date(2027, 1, d) for d in (4, 11, 12, 13)]
    for day in on_target:
        client.post("/api/log", json=[food(day, protein=100, calories=1800)], headers=joe)
    client.post("/api/log", json=[food(date(2027, 1, 5), protein=50, calories=1000)], headers=joe)

    cal = client.get(
        "/api/log/calendar", params={"start": "2027-01-04", "end": "2027-01-13"}, headers=joe
    ).json()
    assert len(cal["days"]) == 10
    by_day = {d["date"]: d for d in cal["days"]}
    assert by_day["2027-01-04"]["on_target"] is True
    assert by_day["2027-01-05"]["on_target"] is False
    assert by_day["2027-01-06"]["entries"] == 0

    first_week, second_week = cal["weeks"]
    assert (first_week["start"], first_week["end"]) == ("2027-01-04", "2027-01-10")
    assert first_week["days_logged"] == 2
    assert first_week["average"]["protein_g"] == 75  # (100 + 50) / 2
    assert second_week["days_on_target"] == 3

    assert cal["summary"]["days_logged"] == 5
    assert cal["summary"]["average"]["calories"] == 1640  # (4 x 1800 + 1000) / 5
    assert cal["streaks"] == {"current": 3, "longest": 3}


def test_calendar_range_is_checked(client, joe):
    params = {"start": "2027-01-13", "end": "2027-01-01"}
    assert client.get("/api/log/calendar", params=params, headers=joe).status_code == 422
    params = {"start": "2025-01-01", "end": "2027-01-01"}
    assert client.get("/api/log/calendar", params=params, headers=joe).status_code == 422
