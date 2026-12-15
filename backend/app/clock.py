"""Campus-local dates. Servers (and GitHub runners) often run in UTC, which is a day
ahead of Los Angeles every evening, so "today" must be computed in campus time."""

from datetime import date, datetime
from zoneinfo import ZoneInfo

CAMPUS_TZ = ZoneInfo("America/Los_Angeles")


def campus_today() -> date:
    return datetime.now(CAMPUS_TZ).date()
