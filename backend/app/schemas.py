"""Response models for the HTTP API."""

from datetime import date

from pydantic import BaseModel


class HallOut(BaseModel):
    slug: str
    name: str
    url: str
    kind: str


class HallSummaryOut(HallOut):
    latest_menu_date: date | None


class MenuItemOut(BaseModel):
    name: str
    station: str
    is_vegetarian: bool
    is_vegan: bool
    protein_g: float | None
    protein_source: str | None
    tags: list[str]


class MenuOut(BaseModel):
    hall: HallOut
    date: date
    meals: dict[str, list[MenuItemOut]]


class DishOut(BaseModel):
    name: str
    station: str
    protein_g: float
    is_vegan: bool


class ComboOut(BaseModel):
    total_protein_g: float
    is_vegan: bool
    dishes: list[DishOut]


class CombosOut(BaseModel):
    hall: HallOut
    date: date
    meal: str
    available_meals: list[str]
    combos: list[ComboOut]
