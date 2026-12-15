"""ORM models.

The schema separates *what a dish is* (MenuItem) from *when and where it is served*
(MenuOffering). That keeps protein data attached to the dish, so it is entered once and
reused every day the dish appears, and makes adding more halls or dates a data change only.
"""

from datetime import date, datetime

from sqlalchemy import Date, DateTime, Float, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


class DiningHall(Base):
    __tablename__ = "dining_halls"

    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(128))
    url: Mapped[str] = mapped_column(String(256))
    kind: Mapped[str] = mapped_column(String(16), default="residential")
    school_slug: Mapped[str] = mapped_column(String(64), index=True, default="ucla")

    offerings: Mapped[list["MenuOffering"]] = relationship(back_populates="hall")

    @property
    def school(self) -> str:
        return self.school_slug


class MenuItem(Base):
    """A dish at one school. Identified by the menu system's dish id when it has one,
    else by name."""

    __tablename__ = "menu_items"
    __table_args__ = (UniqueConstraint("school_slug", "recipe_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    school_slug: Mapped[str] = mapped_column(String(64), index=True, default="ucla")
    name: Mapped[str] = mapped_column(String(256), index=True)
    recipe_id: Mapped[str | None] = mapped_column(String(128))
    is_vegetarian: Mapped[bool] = mapped_column(default=False)
    is_vegan: Mapped[bool] = mapped_column(default=False)
    # Comma-separated dietary/allergen tags as shown on the menu, e.g. "Vegan,Contains Soy".
    tags: Mapped[str] = mapped_column(String(512), default="")

    protein_g: Mapped[float | None] = mapped_column(Float)
    # Where protein_g came from: "nutrition" (UCLA's nutrition page for the dish) or
    # "estimate" (hand-entered table, used when there is no nutrition page). None if unknown.
    protein_source: Mapped[str | None] = mapped_column(String(32))

    # Full nutrition facts for one serving, from the dish's nutrition page.
    serving_size: Mapped[str | None] = mapped_column(String(64))
    calories: Mapped[float | None] = mapped_column(Float)
    carbs_g: Mapped[float | None] = mapped_column(Float)
    fat_g: Mapped[float | None] = mapped_column(Float)
    saturated_fat_g: Mapped[float | None] = mapped_column(Float)
    fiber_g: Mapped[float | None] = mapped_column(Float)
    sugar_g: Mapped[float | None] = mapped_column(Float)
    sodium_mg: Mapped[float | None] = mapped_column(Float)
    ingredients: Mapped[str] = mapped_column(Text, default="")  # newline-separated
    allergens: Mapped[str] = mapped_column(String(256), default="")  # comma-separated
    nutrition_fetched_at: Mapped[datetime | None] = mapped_column(DateTime)

    offerings: Mapped[list["MenuOffering"]] = relationship(back_populates="item")


class MenuOffering(Base):
    __tablename__ = "menu_offerings"
    __table_args__ = (
        UniqueConstraint("hall_id", "item_id", "served_on", "meal_period", "station"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    hall_id: Mapped[int] = mapped_column(ForeignKey("dining_halls.id"), index=True)
    item_id: Mapped[int] = mapped_column(ForeignKey("menu_items.id"), index=True)
    served_on: Mapped[date] = mapped_column(Date, index=True)
    meal_period: Mapped[str] = mapped_column(String(32))
    station: Mapped[str] = mapped_column(String(128))
    # True for sample menus from `cli load-sample`, so the site can label them as demo data.
    is_demo: Mapped[bool] = mapped_column(default=False)

    hall: Mapped[DiningHall] = relationship(back_populates="offerings")
    item: Mapped[MenuItem] = relationship(back_populates="offerings")


class ProteinEstimate(Base):
    """Hand-entered protein estimate, matched to dishes by keyword."""

    __tablename__ = "protein_estimates"

    id: Mapped[int] = mapped_column(primary_key=True)
    keyword: Mapped[str] = mapped_column(String(128), unique=True)
    protein_g: Mapped[float] = mapped_column(Float)
    serving: Mapped[str] = mapped_column(String(64), default="1 serving")


class Student(Base):
    """A student who proved they have an email address at their school."""

    __tablename__ = "students"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True, index=True)
    school_slug: Mapped[str] = mapped_column(String(64), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime)
    verified_at: Mapped[datetime] = mapped_column(DateTime)

    # Daily goals, used by the tracker calendar. Carbs and fat are optional.
    protein_target: Mapped[float | None] = mapped_column(Float, default=None)
    calories_target: Mapped[float | None] = mapped_column(Float, default=None)
    carbs_target: Mapped[float | None] = mapped_column(Float, default=None)
    fat_target: Mapped[float | None] = mapped_column(Float, default=None)


class VerificationCode(Base):
    """A one-time code emailed to a student. Only a hash of the code is stored."""

    __tablename__ = "verification_codes"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(254), index=True)
    school_slug: Mapped[str] = mapped_column(String(64))
    code_hash: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime)
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    attempts: Mapped[int] = mapped_column(default=0)
    used_at: Mapped[datetime | None] = mapped_column(DateTime, default=None)


class AuthSession(Base):
    """A signed-in browser. The token itself lives only in the browser; we keep its hash."""

    __tablename__ = "auth_sessions"

    id: Mapped[int] = mapped_column(primary_key=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime)
    expires_at: Mapped[datetime] = mapped_column(DateTime)

    student: Mapped[Student] = relationship()


class LogEntry(Base):
    """One food a student ate. Nutrition is copied per serving when it's logged, so the log
    stays correct even if the dining hall later changes the dish."""

    __tablename__ = "log_entries"

    id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id"), index=True)
    eaten_on: Mapped[date] = mapped_column(Date, index=True)
    meal: Mapped[str] = mapped_column(String(32))
    name: Mapped[str] = mapped_column(String(256))
    hall_slug: Mapped[str | None] = mapped_column(String(64), default=None)  # None = custom
    servings: Mapped[float] = mapped_column(Float, default=1.0)
    calories: Mapped[float] = mapped_column(Float, default=0.0)
    protein_g: Mapped[float] = mapped_column(Float, default=0.0)
    carbs_g: Mapped[float] = mapped_column(Float, default=0.0)
    fat_g: Mapped[float] = mapped_column(Float, default=0.0)
    fiber_g: Mapped[float] = mapped_column(Float, default=0.0)
    created_at: Mapped[datetime] = mapped_column(DateTime)
