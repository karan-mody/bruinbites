"""ORM models.

The schema separates *what a dish is* (MenuItem) from *when and where it is served*
(MenuOffering). That keeps protein data attached to the dish, so it is entered once and
reused every day the dish appears, and makes adding more halls or dates a data change only.
"""

from datetime import date

from sqlalchemy import Date, Float, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


class DiningHall(Base):
    __tablename__ = "dining_halls"

    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(128))
    url: Mapped[str] = mapped_column(String(256))

    offerings: Mapped[list["MenuOffering"]] = relationship(back_populates="hall")


class MenuItem(Base):
    __tablename__ = "menu_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(256), unique=True, index=True)
    recipe_id: Mapped[str | None] = mapped_column(String(32))
    is_vegetarian: Mapped[bool] = mapped_column(default=False)
    is_vegan: Mapped[bool] = mapped_column(default=False)
    # Comma-separated dietary/allergen tags as shown on the menu, e.g. "Vegan,Contains Soy".
    tags: Mapped[str] = mapped_column(String(512), default="")

    protein_g: Mapped[float | None] = mapped_column(Float)
    # Where protein_g came from: "estimate" (hand-entered table) or, later, "nutrition"
    # (scraped from the item's nutrition page). None when unknown.
    protein_source: Mapped[str | None] = mapped_column(String(32))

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

    hall: Mapped[DiningHall] = relationship(back_populates="offerings")
    item: Mapped[MenuItem] = relationship(back_populates="offerings")


class ProteinEstimate(Base):
    """Hand-entered protein estimate, matched to dishes by keyword."""

    __tablename__ = "protein_estimates"

    id: Mapped[int] = mapped_column(primary_key=True)
    keyword: Mapped[str] = mapped_column(String(128), unique=True)
    protein_g: Mapped[float] = mapped_column(Float)
    serving: Mapped[str] = mapped_column(String(64), default="1 serving")
