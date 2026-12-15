from pathlib import Path

import pytest

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def sample_html() -> str:
    return (FIXTURES / "bruin_plate_sample.html").read_text()


@pytest.fixture
def session():
    """A fresh in-memory SQLite database per test."""
    from sqlalchemy.orm import sessionmaker
    from sqlalchemy.pool import StaticPool

    from app.db import init_db, make_engine

    # StaticPool keeps one connection, so every session sees the same in-memory database.
    engine = make_engine("sqlite://", poolclass=StaticPool)
    init_db(engine)
    db = sessionmaker(bind=engine, expire_on_commit=False)()
    try:
        yield db
    finally:
        db.close()
        engine.dispose()
