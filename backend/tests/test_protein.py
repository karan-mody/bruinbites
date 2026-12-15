import pytest

from app.protein import Estimate, load_estimates, match_estimate

ESTIMATES = [
    Estimate("tofu", 14, "1/2 cup"),
    Estimate("tofu scramble", 16, "1 cup"),
    Estimate("lentil", 12, "3/4 cup"),
    Estimate("egg", 12, "2 eggs"),
    Estimate("mac and cheese", 11, "1 cup"),
]


@pytest.mark.parametrize(
    ("dish", "keyword"),
    [
        ("Lemongrass Tofu Bowl", "tofu"),
        ("Tofu Scramble with Peppers", "tofu scramble"),  # most specific keyword wins
        ("Red Lentils with Spinach", "lentil"),  # plural still matches
        ("Cage-Free Scrambled Eggs", "egg"),
        ("Mac & Cheese", "mac and cheese"),  # "&" is normalized to "and"
    ],
)
def test_matches_expected_keyword(dish, keyword):
    match = match_estimate(dish, ESTIMATES)
    assert match is not None
    assert match.keyword == keyword


def test_does_not_match_inside_other_words():
    assert match_estimate("Roasted Eggplant", ESTIMATES) is None


def test_no_match_returns_none():
    assert match_estimate("Fruit Cup", ESTIMATES) is None


def test_bundled_estimates_file_is_valid():
    estimates = load_estimates()
    keywords = [e.keyword for e in estimates]
    assert len(keywords) == len(set(keywords)), "duplicate keywords"
    assert all(0 < e.protein_g < 60 for e in estimates)
