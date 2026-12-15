from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app import auth
from app.db import get_session
from app.email import ConsoleSender
from app.main import app, get_email_sender
from app.models import VerificationCode

T0 = datetime(2027, 1, 6, 12, 0, 0)


# --- Rules -------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("email", "school", "ok"),
    [
        ("joe@ucla.edu", "ucla", True),
        ("Joe.Bruin@G.UCLA.EDU ", "ucla", True),  # subdomain, case and spaces
        ("joe@ucla.edu.evil.com", "ucla", False),
        ("joe@notucla.edu", "ucla", False),
        ("sammy@ucsc.edu", "ucla", False),
        ("stag@cmc.edu", "cmc", True),
    ],
)
def test_email_must_match_the_school(session, email, school, ok):
    if ok:
        assert auth.start_verification(session, email, school, T0).school.slug == school
    else:
        with pytest.raises(auth.AuthError):
            auth.start_verification(session, email, school, T0)


def test_rejects_unknown_school_and_bad_email(session):
    with pytest.raises(auth.AuthError, match="support"):
        auth.start_verification(session, "a@ucla.edu", "hogwarts", T0)
    with pytest.raises(auth.AuthError, match="email address"):
        auth.start_verification(session, "not-an-email", "ucla", T0)


def test_school_for_email():
    assert auth.school_for_email("x@g.ucla.edu").slug == "ucla"
    assert auth.school_for_email("x@pitzer.edu").slug == "pitzer"
    assert auth.school_for_email("x@gmail.com") is None


def test_code_is_six_digits_and_stored_hashed(session):
    started = auth.start_verification(session, "joe@ucla.edu", "ucla", T0)
    assert len(started.code) == 6 and started.code.isdigit()
    stored = session.scalars(select(VerificationCode)).one()
    assert started.code not in stored.code_hash
    assert stored.expires_at == T0 + timedelta(minutes=10)


def test_right_code_signs_in(session):
    code = auth.start_verification(session, "joe@ucla.edu", "ucla", T0).code
    student, token = auth.verify_code(session, "JOE@ucla.edu", code, T0 + timedelta(minutes=2))
    assert student.email == "joe@ucla.edu" and student.school_slug == "ucla"
    assert auth.student_for_token(session, token, T0) == student
    assert auth.student_for_token(session, "made-up", T0) is None
    assert auth.student_for_token(session, token, T0 + timedelta(days=31)) is None


def test_code_works_once(session):
    code = auth.start_verification(session, "joe@ucla.edu", "ucla", T0).code
    auth.verify_code(session, "joe@ucla.edu", code, T0)
    with pytest.raises(auth.AuthError):
        auth.verify_code(session, "joe@ucla.edu", code, T0)


def test_expired_code(session):
    code = auth.start_verification(session, "joe@ucla.edu", "ucla", T0).code
    with pytest.raises(auth.AuthError, match="expired"):
        auth.verify_code(session, "joe@ucla.edu", code, T0 + timedelta(minutes=11))


def test_wrong_guesses_are_limited(session):
    code = auth.start_verification(session, "joe@ucla.edu", "ucla", T0).code
    wrong = "000000" if code != "000000" else "111111"
    for message in ["4 tries left", "3 tries", "2 tries", "1 try left", "Ask for a new one"]:
        with pytest.raises(auth.AuthError, match=message):
            auth.verify_code(session, "joe@ucla.edu", wrong, T0)
    with pytest.raises(auth.AuthError, match="Too many"):
        auth.verify_code(session, "joe@ucla.edu", code, T0)


def test_new_code_needs_a_short_wait(session):
    auth.start_verification(session, "joe@ucla.edu", "ucla", T0)
    with pytest.raises(auth.AuthError) as exc:
        auth.start_verification(session, "joe@ucla.edu", "ucla", T0 + timedelta(seconds=20))
    assert exc.value.status == 429
    newer = auth.start_verification(session, "joe@ucla.edu", "ucla", T0 + timedelta(seconds=61))
    # Only the newest code counts.
    auth.verify_code(session, "joe@ucla.edu", newer.code, T0 + timedelta(seconds=70))


def test_a_student_cannot_claim_another_school(session):
    code = auth.start_verification(session, "x@pitzer.edu", "pitzer", T0).code
    auth.verify_code(session, "x@pitzer.edu", code, T0)
    with pytest.raises(auth.AuthError):
        auth.start_verification(session, "x@pitzer.edu", "cmc", T0 + timedelta(minutes=5))


# --- API ---------------------------------------------------------------------------------


@pytest.fixture
def mailbox():
    return ConsoleSender()


@pytest.fixture
def client(session, mailbox):
    app.dependency_overrides[get_session] = lambda: session
    app.dependency_overrides[get_email_sender] = lambda: mailbox
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_lists_schools(client):
    schools = {s["slug"]: s for s in client.get("/api/schools").json()}
    assert {"ucla", "ucsc", "ucr", "cmc", "scripps", "pitzer", "scu", "pepperdine"} <= set(schools)
    assert schools["ucla"]["email_domains"] == ["ucla.edu", "g.ucla.edu"]
    assert schools["pitzer"]["hall_count"] == 3
    assert schools["ucsc"]["menu_system"] == "foodpro"


def test_sign_in_flow(client, mailbox):
    started = client.post("/api/auth/start", json={"email": "joe@ucla.edu", "school": "ucla"})
    assert started.status_code == 202
    assert started.json() == {"email": "joe@ucla.edu", "school": "ucla", "expires_in_seconds": 600}
    assert "code" not in started.json()
    ((to, code),) = mailbox.sent
    assert to == "joe@ucla.edu"

    assert client.get("/api/me").status_code == 401
    bad = client.post("/api/auth/verify", json={"email": "joe@ucla.edu", "code": "abc"})
    assert bad.status_code == 400 and "4 tries left" in bad.json()["detail"]

    signed_in = client.post("/api/auth/verify", json={"email": "joe@ucla.edu", "code": code})
    assert signed_in.status_code == 200
    token = signed_in.json()["token"]
    headers = {"Authorization": f"Bearer {token}"}
    me = client.get("/api/me", headers=headers).json()
    assert me["email"] == "joe@ucla.edu" and me["school"]["short_name"] == "UCLA"

    assert client.post("/api/auth/logout", headers=headers).status_code == 204
    assert client.get("/api/me", headers=headers).status_code == 401


def test_sign_in_rejects_other_domains(client, mailbox):
    response = client.post("/api/auth/start", json={"email": "joe@gmail.com", "school": "ucla"})
    assert response.status_code == 400
    assert "@ucla.edu" in response.json()["detail"]
    assert mailbox.sent == []


def test_signed_in_students_see_their_own_school(client, mailbox, session):
    from app.ingest import sync_halls

    sync_halls(session)
    client.post("/api/auth/start", json={"email": "sage@pitzer.edu", "school": "pitzer"})
    code = mailbox.sent[-1][1]
    token = client.post("/api/auth/verify", json={"email": "sage@pitzer.edu", "code": code})
    headers = {"Authorization": f"Bearer {token.json()['token']}"}
    halls = client.get("/api/halls", headers=headers).json()
    assert halls[0]["slug"] == "pitzer-mcconnell" and len(halls) == 3
    # An explicit ?school= still wins.
    assert (
        client.get("/api/halls", params={"school": "ucla"}, headers=headers).json()[0]["school"]
        == "ucla"
    )
