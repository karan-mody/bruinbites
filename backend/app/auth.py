"""Student sign-in by school email.

1. The student picks a school and enters their email. The address must be at one of the
   school's domains (or a subdomain, like ``g.ucla.edu``).
2. We email a 6-digit code. Only an HMAC of the code is stored, it expires after
   10 minutes, and it allows 5 guesses. A new code can be requested after 60 seconds.
3. The right code creates the student (first time) and a session token valid for 30 days.
   The browser keeps the token; we store only its hash.
"""

from __future__ import annotations

import hashlib
import hmac
import re
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import config
from app.models import AuthSession, Student, VerificationCode
from app.schools import SCHOOLS, SchoolConfig, get_school

CODE_TTL = timedelta(minutes=10)
RESEND_AFTER = timedelta(seconds=60)
MAX_ATTEMPTS = 5
SESSION_TTL = timedelta(days=30)

_EMAIL = re.compile(r"^[^@\s]+@([a-z0-9-]+(\.[a-z0-9-]+)+)$")


class AuthError(Exception):
    """A problem the student can fix; the message is shown to them."""

    def __init__(self, message: str, status: int = 400) -> None:
        super().__init__(message)
        self.status = status


@dataclass
class StartedVerification:
    email: str
    school: SchoolConfig
    code: str  # handed to the email sender, never returned by the API
    expires_at: datetime


def now() -> datetime:
    # Naive UTC, which compares the same way in SQLite and Postgres.
    return datetime.now(UTC).replace(tzinfo=None, microsecond=0)


def _hash(value: str) -> str:
    return hmac.new(config.SECRET_KEY.encode(), value.encode(), hashlib.sha256).hexdigest()


def normalize_email(email: str) -> str:
    email = email.strip().lower()
    if not _EMAIL.match(email):
        raise AuthError("That doesn't look like an email address.")
    return email


def domain_matches(email: str, school: SchoolConfig) -> bool:
    domain = email.rsplit("@", 1)[1]
    return any(domain == d or domain.endswith("." + d) for d in school.email_domains)


def school_for_email(email: str) -> SchoolConfig | None:
    """The school an address belongs to, if any (used to suggest a school)."""
    email = normalize_email(email)
    return next((s for s in SCHOOLS.values() if domain_matches(email, s)), None)


def start_verification(
    session: Session, email: str, school_slug: str, at: datetime | None = None
) -> StartedVerification:
    at = at or now()
    try:
        school = get_school(school_slug)
    except ValueError:
        raise AuthError("We don't support that school yet.") from None
    email = normalize_email(email)
    if not domain_matches(email, school):
        domains = " or ".join("@" + d for d in school.email_domains)
        raise AuthError(f"Use your {school.short_name} email ({domains}).")

    latest = session.scalars(
        select(VerificationCode)
        .where(VerificationCode.email == email)
        .order_by(VerificationCode.created_at.desc(), VerificationCode.id.desc())
    ).first()
    if latest and latest.used_at is None and at - latest.created_at < RESEND_AFTER:
        wait = int((RESEND_AFTER - (at - latest.created_at)).total_seconds())
        raise AuthError(f"We just sent a code. Try again in {wait} seconds.", status=429)

    code = f"{secrets.randbelow(1_000_000):06d}"
    session.add(
        VerificationCode(
            email=email,
            school_slug=school.slug,
            code_hash=_hash(code),
            created_at=at,
            expires_at=at + CODE_TTL,
        )
    )
    session.flush()
    return StartedVerification(email, school, code, at + CODE_TTL)


def verify_code(
    session: Session, email: str, code: str, at: datetime | None = None
) -> tuple[Student, str]:
    """Check a code. Returns the student and a new session token."""
    at = at or now()
    email = normalize_email(email)
    pending = session.scalars(
        select(VerificationCode)
        .where(VerificationCode.email == email, VerificationCode.used_at.is_(None))
        .order_by(VerificationCode.created_at.desc(), VerificationCode.id.desc())
    ).first()
    if pending is None or pending.expires_at <= at:
        raise AuthError("That code has expired. Ask for a new one.")
    if pending.attempts >= MAX_ATTEMPTS:
        raise AuthError("Too many wrong guesses. Ask for a new code.", status=429)

    pending.attempts += 1
    if not hmac.compare_digest(pending.code_hash, _hash(code.strip())):
        left = MAX_ATTEMPTS - pending.attempts
        session.flush()
        raise AuthError(
            f"Wrong code. {left} {'try' if left == 1 else 'tries'} left."
            if left
            else "Wrong code. Ask for a new one."
        )

    pending.used_at = at
    student = session.scalars(select(Student).where(Student.email == email)).first()
    if student is None:
        student = Student(
            email=email, school_slug=pending.school_slug, created_at=at, verified_at=at
        )
        session.add(student)
    else:
        student.school_slug = pending.school_slug
        student.verified_at = at
    session.flush()
    token = secrets.token_urlsafe(32)
    session.add(
        AuthSession(
            token_hash=_hash(token),
            student_id=student.id,
            created_at=at,
            expires_at=at + SESSION_TTL,
        )
    )
    session.flush()
    return student, token


def student_for_token(session: Session, token: str, at: datetime | None = None) -> Student | None:
    at = at or now()
    auth = session.scalars(
        select(AuthSession).where(AuthSession.token_hash == _hash(token))
    ).first()
    if auth is None or auth.expires_at <= at:
        return None
    return auth.student


def sign_out(session: Session, token: str) -> None:
    auth = session.scalars(
        select(AuthSession).where(AuthSession.token_hash == _hash(token))
    ).first()
    if auth is not None:
        session.delete(auth)
        session.flush()
