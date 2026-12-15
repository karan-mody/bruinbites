import pytest

from app.schools import HALLS, SCHOOLS, get_hall, get_school, hall_slugs_for
from app.sources import SOURCES, get_source
from app.sources.base import meal_period_key, to_number


def test_every_school_uses_a_known_source():
    for school in SCHOOLS.values():
        assert school.source in SOURCES
        assert school.email_domains


def test_halls_know_their_school():
    assert get_hall("bruin-plate").school == "ucla"
    assert all(h.school in SCHOOLS for h in HALLS.values())


def test_hall_slugs_for_lists_own_halls_first():
    slugs = hall_slugs_for("ucla")
    assert slugs[0] == "bruin-plate"
    assert set(slugs) == {h.slug for h in HALLS.values() if h.school == "ucla"}


def test_unknown_school_and_source():
    with pytest.raises(ValueError):
        get_school("hogwarts")
    with pytest.raises(ValueError):
        get_source("carrier-pigeon")


@pytest.mark.parametrize(
    ("label", "key"),
    [
        ("Breakfast", "breakfast"),
        ("LUNCH / DINNER", "lunch_dinner"),
        ("Weekday Brunch", "brunch"),
        ("Late Night", "late_night"),
        ("Dinner Menu", "dinner"),
        ("Icon Legend", None),
    ],
)
def test_meal_period_key(label, key):
    assert meal_period_key(label) == key


def test_strict_meal_period_key_ignores_partial_matches():
    assert meal_period_key("Dinner Menu", strict=True) is None


@pytest.mark.parametrize(
    ("raw", "value"), [("12.5g", 12.5), (7, 7.0), ("< 1", 0.5), ("", None), (None, None)]
)
def test_to_number(raw, value):
    assert to_number(raw) == value
