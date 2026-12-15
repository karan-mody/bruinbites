"""Meal log and long-term macro stats.

A day is "on target" when protein reaches at least 95% of the goal and calories stay at
or under 110% of it. Streaks count consecutive on-target days; today doesn't break a
streak until it's over, since the student may still be eating.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import LogEntry, Student

NUTRIENTS = ("calories", "protein_g", "carbs_g", "fat_g", "fiber_g")
LOG_MEALS = ("breakfast", "lunch", "dinner", "snack")
PROTEIN_MIN_SHARE = 0.95
CALORIES_MAX_SHARE = 1.10
MAX_RANGE_DAYS = 400


@dataclass
class DayTotals:
    calories: float = 0.0
    protein_g: float = 0.0
    carbs_g: float = 0.0
    fat_g: float = 0.0
    fiber_g: float = 0.0

    def add(self, entry: LogEntry) -> None:
        for name in NUTRIENTS:
            setattr(self, name, getattr(self, name) + getattr(entry, name) * entry.servings)

    def rounded(self) -> DayTotals:
        return DayTotals(*(round(getattr(self, n), 1) for n in NUTRIENTS))


@dataclass
class Goals:
    protein_g: float | None
    calories: float | None
    carbs_g: float | None = None
    fat_g: float | None = None

    @classmethod
    def of(cls, student: Student) -> Goals:
        return cls(
            student.protein_target,
            student.calories_target,
            student.carbs_target,
            student.fat_target,
        )

    @property
    def is_set(self) -> bool:
        return self.protein_g is not None and self.calories is not None

    def on_target(self, totals: DayTotals) -> bool:
        if not self.is_set:
            return False
        return (
            totals.protein_g >= PROTEIN_MIN_SHARE * self.protein_g
            and totals.calories <= CALORIES_MAX_SHARE * self.calories
        )


@dataclass
class DayStats:
    date: date
    entries: int
    totals: DayTotals
    on_target: bool


@dataclass
class PeriodStats:
    """Averages over the days in a period that have anything logged."""

    start: date
    end: date
    days_logged: int
    days_on_target: int
    average: DayTotals


@dataclass
class Streaks:
    current: int
    longest: int


@dataclass
class Calendar:
    start: date
    end: date
    goals: Goals
    days: list[DayStats]
    weeks: list[PeriodStats]
    summary: PeriodStats
    streaks: Streaks = field(default_factory=lambda: Streaks(0, 0))


# --- Log ---------------------------------------------------------------------------------


def entries_between(session: Session, student: Student, start: date, end: date) -> list[LogEntry]:
    return list(
        session.scalars(
            select(LogEntry)
            .where(
                LogEntry.student_id == student.id,
                LogEntry.eaten_on >= start,
                LogEntry.eaten_on <= end,
            )
            .order_by(LogEntry.eaten_on, LogEntry.id)
        )
    )


def add_entry(session: Session, student: Student, **fields) -> LogEntry:
    if fields.get("meal") not in LOG_MEALS:
        raise ValueError(f"meal must be one of: {', '.join(LOG_MEALS)}")
    entry = LogEntry(student_id=student.id, created_at=datetime.now().replace(microsecond=0))
    for key, value in fields.items():
        setattr(entry, key, value)
    session.add(entry)
    session.flush()
    return entry


def get_entry(session: Session, student: Student, entry_id: int) -> LogEntry | None:
    entry = session.get(LogEntry, entry_id)
    return entry if entry is not None and entry.student_id == student.id else None


def day_totals(entries: list[LogEntry]) -> DayTotals:
    totals = DayTotals()
    for entry in entries:
        totals.add(entry)
    return totals.rounded()


# --- Stats -------------------------------------------------------------------------------


def _period(start: date, end: date, days: list[DayStats]) -> PeriodStats:
    logged = [d for d in days if start <= d.date <= end and d.entries]
    average = DayTotals()
    for day in logged:
        for name in NUTRIENTS:
            setattr(average, name, getattr(average, name) + getattr(day.totals, name))
    if logged:
        for name in NUTRIENTS:
            setattr(average, name, getattr(average, name) / len(logged))
    return PeriodStats(start, end, len(logged), sum(d.on_target for d in logged), average.rounded())


def streaks(on_target_days: set[date], today: date) -> Streaks:
    """Current streak (ending today, or yesterday if today isn't on target yet) and the
    longest streak ever, from the set of on-target days."""
    longest = run = 0
    previous: date | None = None
    for day in sorted(on_target_days):
        run = run + 1 if previous is not None and day - previous == timedelta(days=1) else 1
        longest = max(longest, run)
        previous = day
    current = 0
    day = today if today in on_target_days else today - timedelta(days=1)
    while day in on_target_days:
        current += 1
        day -= timedelta(days=1)
    return Streaks(current, longest)


def calendar(session: Session, student: Student, start: date, end: date, today: date) -> Calendar:
    if end < start:
        raise ValueError("end must be on or after start")
    if (end - start).days >= MAX_RANGE_DAYS:
        raise ValueError(f"Ask for at most {MAX_RANGE_DAYS} days at a time")
    goals = Goals.of(student)

    by_day: dict[date, list[LogEntry]] = defaultdict(list)
    for entry in entries_between(session, student, start, end):
        by_day[entry.eaten_on].append(entry)
    days = []
    day = start
    while day <= end:
        totals = day_totals(by_day.get(day, []))
        entries = len(by_day.get(day, []))
        days.append(DayStats(day, entries, totals, entries > 0 and goals.on_target(totals)))
        day += timedelta(days=1)

    # Weeks run Monday to Sunday, clipped to the requested range.
    weeks = []
    week_start = start
    while week_start <= end:
        week_end = min(week_start + timedelta(days=6 - week_start.weekday()), end)
        weeks.append(_period(week_start, week_end, days))
        week_start = week_end + timedelta(days=1)

    return Calendar(
        start,
        end,
        goals,
        days,
        weeks,
        _period(start, end, days),
        streaks(_on_target_days(session, student, goals), today),
    )


def _on_target_days(session: Session, student: Student, goals: Goals) -> set[date]:
    """Every on-target day in the student's whole history (for streaks)."""
    by_day: dict[date, list[LogEntry]] = defaultdict(list)
    for entry in session.scalars(select(LogEntry).where(LogEntry.student_id == student.id)):
        by_day[entry.eaten_on].append(entry)
    return {day for day, entries in by_day.items() if goals.on_target(day_totals(entries))}
