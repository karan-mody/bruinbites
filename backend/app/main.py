"""FastAPI application: the HTTP API behind the BruinBites frontend."""

from contextlib import asynccontextmanager
from datetime import date
from typing import Annotated

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Response
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import auth, queries, tracking
from app.clock import campus_today
from app.combos import RankBy, top_combos
from app.config import CORS_ORIGINS
from app.db import SessionLocal, get_session, init_db
from app.email import EmailSender, make_sender
from app.ingest import sync_halls
from app.models import DiningHall, LogEntry, Student
from app.planner import MEAL_SOURCES, Targets, plan_day
from app.preferences import Preferences, parse_preferences
from app.schemas import (
    CalendarOut,
    ComboOut,
    CombosOut,
    DishOut,
    GoalsIn,
    GoalsOut,
    HallOut,
    HallSummaryOut,
    LogDayOut,
    LogEntryIn,
    LogEntryOut,
    LogEntryUpdate,
    MacrosOut,
    MenuItemOut,
    MenuOut,
    PlannedDishOut,
    PlannedMealOut,
    PlanOut,
    PlanTotalsOut,
    SchoolOut,
    SignedInOut,
    StartSignInIn,
    StartSignInOut,
    StudentOut,
    TargetsOut,
    VerifyIn,
)
from app.schools import DEFAULT_SCHOOL, HALLS, SCHOOLS, SchoolConfig, get_school, hall_slugs_for


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    with SessionLocal.begin() as session:
        sync_halls(session)
    yield


app = FastAPI(title="BruinBites API", version="0.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["*"],
)

SessionDep = Annotated[Session, Depends(get_session)]


def get_preferences(
    diet: Annotated[str, Query(description="vegetarian, vegan or any")] = "vegetarian",
    avoid: Annotated[
        list[str] | None, Query(description="Allergens to avoid, e.g. milk,soy")
    ] = None,
    exclude: Annotated[
        list[str] | None, Query(description="Words to exclude, e.g. mushroom")
    ] = None,
) -> Preferences:
    try:
        return parse_preferences(diet, avoid or [], exclude or [])
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None


PreferencesDep = Annotated[Preferences, Depends(get_preferences)]


def _hall_or_404(session: Session, slug: str) -> DiningHall:
    hall = queries.get_hall(session, slug)
    if hall is None:
        raise HTTPException(status_code=404, detail=f"Unknown dining hall {slug!r}")
    return hall


def _date_or_404(session: Session, hall: DiningHall, requested: date | None) -> date:
    served_on = queries.resolve_date(session, hall, requested)
    if served_on is None:
        raise HTTPException(status_code=404, detail=f"No menus saved for {hall.name} yet")
    return served_on


_email_sender: EmailSender | None = None


def get_email_sender() -> EmailSender:
    global _email_sender
    if _email_sender is None:
        _email_sender = make_sender()
    return _email_sender


def _bearer(authorization: str | None) -> str | None:
    if authorization and authorization.lower().startswith("bearer "):
        return authorization[7:].strip() or None
    return None


def get_student(
    session: SessionDep, authorization: Annotated[str | None, Header()] = None
) -> Student | None:
    """The signed-in student, or None for visitors."""
    token = _bearer(authorization)
    return auth.student_for_token(session, token) if token else None


StudentDep = Annotated[Student | None, Depends(get_student)]


def get_current_school(
    student: StudentDep,
    school: Annotated[
        str | None, Query(description="School slug. Defaults to the signed-in student's school.")
    ] = None,
) -> SchoolConfig:
    """The school a request is about: ?school=, else the student's school, else UCLA."""
    slug = school or (student.school_slug if student else DEFAULT_SCHOOL)
    try:
        return get_school(slug)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None


SchoolDep = Annotated[SchoolConfig, Depends(get_current_school)]


def _school_out(school: SchoolConfig) -> SchoolOut:
    return SchoolOut(
        slug=school.slug,
        name=school.name,
        short_name=school.short_name,
        email_domains=list(school.email_domains),
        color=school.color,
        menu_system=school.source,
        hall_count=len(school.halls) + len(school.shared_halls),
    )


def _auth_error(exc: auth.AuthError) -> HTTPException:
    return HTTPException(status_code=exc.status, detail=str(exc))


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/halls", response_model=list[HallSummaryOut])
def list_halls(session: SessionDep, school: SchoolDep):
    """The school's halls (residential first, then takeout, then halls shared with other
    schools), with the date of each hall's latest saved menu."""
    order = {slug: i for i, slug in enumerate(hall_slugs_for(school.slug))}
    rows = session.scalars(select(DiningHall).where(DiningHall.slug.in_(order)))
    halls = sorted(
        rows,
        key=lambda h: (h.school_slug != school.slug, h.kind != "residential", order[h.slug]),
    )
    latest = queries.latest_menu_dates(session)
    demo = queries.demo_menus(session)
    return [
        HallSummaryOut(
            slug=h.slug,
            name=h.name,
            url=h.url,
            kind=h.kind,
            school=h.school_slug,
            latest_menu_date=latest.get(h.id),
            latest_menu_is_demo=(h.id, latest.get(h.id)) in demo,
        )
        for h in halls
    ]


@app.get("/api/halls/{slug}/dates", response_model=list[date])
def list_menu_dates(slug: str, session: SessionDep):
    return queries.menu_dates(session, _hall_or_404(session, slug))


@app.get("/api/halls/{slug}/menu", response_model=MenuOut)
def get_menu(
    slug: str,
    session: SessionDep,
    prefs: PreferencesDep,
    on: Annotated[date | None, Query(alias="date")] = None,
):
    hall = _hall_or_404(session, slug)
    served_on = _date_or_404(session, hall, on)
    offerings = queries.offerings_for(session, hall, served_on)

    meals: dict[str, list[MenuItemOut]] = {meal: [] for meal in queries.meals_in(offerings)}
    for o in offerings:
        if not prefs.allows(o.item):
            continue
        meals[o.meal_period].append(
            MenuItemOut(
                name=o.item.name,
                station=o.station,
                is_vegetarian=o.item.is_vegetarian,
                is_vegan=o.item.is_vegan,
                protein_g=o.item.protein_g,
                protein_source=o.item.protein_source,
                tags=[t for t in o.item.tags.split(",") if t],
                allergens=[a for a in o.item.allergens.split(",") if a],
                serving_size=o.item.serving_size,
                calories=o.item.calories,
                carbs_g=o.item.carbs_g,
                fat_g=o.item.fat_g,
                fiber_g=o.item.fiber_g,
                sugar_g=o.item.sugar_g,
                sodium_mg=o.item.sodium_mg,
            )
        )
    return MenuOut(
        hall=HallOut.model_validate(hall, from_attributes=True),
        date=served_on,
        is_demo=any(o.is_demo for o in offerings),
        meals=meals,
    )


@app.get("/api/halls/{slug}/combos", response_model=CombosOut)
def get_combos(
    slug: str,
    session: SessionDep,
    prefs: PreferencesDep,
    on: Annotated[date | None, Query(alias="date")] = None,
    meal: str | None = None,
    size: Annotated[int, Query(ge=1, le=4)] = 3,
    limit: Annotated[int, Query(ge=1, le=10)] = 3,
    rank_by: RankBy = RankBy.PROTEIN,
    max_calories: Annotated[float | None, Query(gt=0)] = None,
):
    hall = _hall_or_404(session, slug)
    served_on = _date_or_404(session, hall, on)
    offerings = queries.offerings_for(session, hall, served_on)
    available = queries.meals_in(offerings)
    if not available:
        raise HTTPException(status_code=404, detail=f"No menu for {hall.name} on {served_on}")

    chosen_meal = meal or available[0]
    if chosen_meal not in available:
        raise HTTPException(
            status_code=404, detail=f"{hall.name} has no {chosen_meal} menu on {served_on}"
        )

    combos = top_combos(
        queries.eligible_dishes(offerings, chosen_meal, prefs),
        size=size,
        limit=limit,
        rank_by=rank_by,
        max_calories=max_calories,
    )
    return CombosOut(
        hall=HallOut.model_validate(hall, from_attributes=True),
        date=served_on,
        meal=chosen_meal,
        is_demo=any(o.is_demo for o in offerings),
        available_meals=available,
        combos=[
            ComboOut(
                total_protein_g=c.total_protein_g,
                is_vegan=c.is_vegan,
                protein_per_100_kcal=c.protein_per_100_kcal,
                macros=MacrosOut(**vars(c.macros)),
                calorie_split=c.macros.calorie_split(),
                dishes=[DishOut(**vars(d)) for d in c.dishes],
            )
            for c in combos
        ],
    )


@app.get("/api/plan", response_model=PlanOut)
def get_plan(
    session: SessionDep,
    prefs: PreferencesDep,
    school: SchoolDep,
    protein: Annotated[float, Query(gt=0, le=500, description="Daily protein target (g)")],
    calories: Annotated[float, Query(gt=0, le=10000, description="Daily calorie target")],
    carbs: Annotated[float | None, Query(gt=0, le=1000)] = None,
    fat: Annotated[float | None, Query(gt=0, le=500)] = None,
    on: Annotated[date | None, Query(alias="date")] = None,
    meals: Annotated[str, Query(description="Comma-separated meals")] = "breakfast,lunch,dinner",
    halls: Annotated[str | None, Query(description="Comma-separated hall slugs")] = None,
):
    """Propose breakfast, lunch and dinner across the school's halls that best hit the
    targets."""
    meal_list = [m.strip() for m in meals.split(",") if m.strip()]
    unknown = [m for m in meal_list if m not in MEAL_SOURCES]
    if not meal_list or unknown:
        raise HTTPException(422, f"meals must be from: {', '.join(MEAL_SOURCES)}")
    allowed = hall_slugs_for(school.slug)
    hall_list = [h.strip() for h in halls.split(",") if h.strip()] if halls else allowed
    if bad := [h for h in hall_list if h not in HALLS]:
        raise HTTPException(422, f"Unknown dining hall(s): {', '.join(bad)}")
    if other := [h for h in hall_list if h not in allowed]:
        raise HTTPException(422, f"Not a {school.short_name} dining hall: {', '.join(other)}")

    served_on = on or queries.latest_campus_date(session, hall_list)
    if served_on is None:
        raise HTTPException(404, "No menus saved yet")

    targets = Targets(protein, calories, carbs, fat)
    plan = plan_day(queries.planner_menus(session, served_on, prefs, hall_list), targets, meal_list)
    hall_rows = {h.slug: h for h in session.scalars(select(DiningHall))}
    demo = queries.demo_menus(session)
    return PlanOut(
        date=served_on,
        is_demo=any((hall_rows[m.hall_slug].id, served_on) in demo for m in plan.meals),
        targets=TargetsOut(**vars(targets)),
        missing_meals=plan.missing_meals,
        totals=PlanTotalsOut(**vars(plan.totals)),
        meals=[
            PlannedMealOut(
                meal=m.meal,
                hall=HallOut.model_validate(hall_rows[m.hall_slug], from_attributes=True),
                totals=PlanTotalsOut(**vars(m.totals)),
                dishes=[PlannedDishOut(**vars(d), servings=s) for d, s in m.portions],
            )
            for m in plan.meals
        ],
    )


@app.get("/api/schools", response_model=list[SchoolOut])
def list_schools():
    """Every supported school, alphabetically."""
    return [_school_out(s) for s in sorted(SCHOOLS.values(), key=lambda s: s.name)]


@app.post("/api/auth/start", response_model=StartSignInOut, status_code=202)
def start_sign_in(
    body: StartSignInIn,
    session: SessionDep,
    sender: Annotated[EmailSender, Depends(get_email_sender)],
):
    """Email a 6-digit code to a school address."""
    try:
        started = auth.start_verification(session, body.email, body.school)
    except auth.AuthError as exc:
        raise _auth_error(exc) from None
    sender.send_code(started.email, started.code, started.school.name)
    session.commit()
    return StartSignInOut(
        email=started.email,
        school=started.school.slug,
        expires_in_seconds=int(auth.CODE_TTL.total_seconds()),
    )


@app.post("/api/auth/verify", response_model=SignedInOut)
def verify_sign_in(body: VerifyIn, session: SessionDep):
    """Trade the emailed code for a session token."""
    try:
        student, token = auth.verify_code(session, body.email, body.code)
    except auth.AuthError as exc:
        session.commit()  # keep the failed attempt count
        raise _auth_error(exc) from None
    session.commit()
    return SignedInOut(token=token, student=_student_out(student))


def _goals_out(goals: tracking.Goals) -> GoalsOut:
    return GoalsOut(**vars(goals))


def _student_out(student: Student) -> StudentOut:
    return StudentOut(
        email=student.email,
        school=_school_out(get_school(student.school_slug)),
        goals=_goals_out(tracking.Goals.of(student)),
    )


@app.get("/api/me", response_model=StudentOut)
def me(student: StudentDep):
    if student is None:
        raise HTTPException(status_code=401, detail="Not signed in")
    return _student_out(student)


@app.post("/api/auth/logout", status_code=204)
def logout(session: SessionDep, authorization: Annotated[str | None, Header()] = None):
    if token := _bearer(authorization):
        auth.sign_out(session, token)
        session.commit()
    return Response(status_code=204)


# --- Meal log and tracker (signed-in students only) ----------------------------------------


def require_student(student: StudentDep) -> Student:
    if student is None:
        raise HTTPException(status_code=401, detail="Verify your school email to use the log")
    return student


SignedInDep = Annotated[Student, Depends(require_student)]


def _entry_out(entry: LogEntry) -> LogEntryOut:
    return LogEntryOut(
        id=entry.id,
        date=entry.eaten_on,
        meal=entry.meal,
        name=entry.name,
        hall=entry.hall_slug,
        servings=entry.servings,
        calories=entry.calories,
        protein_g=entry.protein_g,
        carbs_g=entry.carbs_g,
        fat_g=entry.fat_g,
        fiber_g=entry.fiber_g,
    )


@app.put("/api/me/goals", response_model=GoalsOut)
def set_goals(body: GoalsIn, session: SessionDep, student: SignedInDep):
    """Save daily protein and calorie goals (carbs and fat optional) for the tracker."""
    student.protein_target = body.protein_g
    student.calories_target = body.calories
    student.carbs_target = body.carbs_g
    student.fat_target = body.fat_g
    session.commit()
    return _goals_out(tracking.Goals.of(student))


@app.get("/api/log", response_model=LogDayOut)
def get_log_day(
    session: SessionDep,
    student: SignedInDep,
    on: Annotated[date | None, Query(alias="date")] = None,
):
    """Everything logged on one day (default today), with totals against the goals."""
    day = on or campus_today()
    entries = tracking.entries_between(session, student, day, day)
    totals = tracking.day_totals(entries)
    goals = tracking.Goals.of(student)
    return LogDayOut(
        date=day,
        goals=_goals_out(goals),
        entries=[_entry_out(e) for e in entries],
        totals=vars(totals),
        on_target=bool(entries) and goals.on_target(totals),
    )


@app.post("/api/log", response_model=list[LogEntryOut], status_code=201)
def add_log_entries(body: list[LogEntryIn], session: SessionDep, student: SignedInDep):
    """Log one or more foods, e.g. every dish of a combo or a planned meal."""
    if not body or len(body) > 20:
        raise HTTPException(422, "Log between 1 and 20 foods at a time")
    try:
        entries = [
            tracking.add_entry(
                session,
                student,
                eaten_on=item.date,
                meal=item.meal,
                name=item.name.strip(),
                hall_slug=item.hall,
                servings=item.servings,
                calories=item.calories,
                protein_g=item.protein_g,
                carbs_g=item.carbs_g,
                fat_g=item.fat_g,
                fiber_g=item.fiber_g,
            )
            for item in body
        ]
    except ValueError as exc:
        session.rollback()
        raise HTTPException(422, str(exc)) from None
    session.commit()
    return [_entry_out(e) for e in entries]


@app.patch("/api/log/{entry_id}", response_model=LogEntryOut)
def update_log_entry(
    entry_id: int, body: LogEntryUpdate, session: SessionDep, student: SignedInDep
):
    entry = tracking.get_entry(session, student, entry_id)
    if entry is None:
        raise HTTPException(404, "No such log entry")
    entry.servings = body.servings
    session.commit()
    return _entry_out(entry)


@app.delete("/api/log/{entry_id}", status_code=204)
def delete_log_entry(entry_id: int, session: SessionDep, student: SignedInDep):
    entry = tracking.get_entry(session, student, entry_id)
    if entry is None:
        raise HTTPException(404, "No such log entry")
    session.delete(entry)
    session.commit()
    return Response(status_code=204)


@app.get("/api/log/calendar", response_model=CalendarOut)
def get_calendar(
    session: SessionDep,
    student: SignedInDep,
    start: date,
    end: date,
):
    """Daily totals between two dates, with weekly and overall averages and streaks."""
    try:
        cal = tracking.calendar(session, student, start, end, campus_today())
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None

    def period(p: tracking.PeriodStats) -> dict:
        return {**vars(p), "average": vars(p.average)}

    return CalendarOut(
        start=cal.start,
        end=cal.end,
        goals=_goals_out(cal.goals),
        days=[{**vars(d), "totals": vars(d.totals)} for d in cal.days],
        weeks=[period(w) for w in cal.weeks],
        summary=period(cal.summary),
        streaks=vars(cal.streaks),
    )
