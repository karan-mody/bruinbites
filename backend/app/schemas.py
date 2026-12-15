"""Response models for the HTTP API."""

from datetime import date

from pydantic import BaseModel


class HallOut(BaseModel):
    slug: str
    name: str
    url: str
    kind: str
    school: str  # the school that runs the hall


class HallSummaryOut(HallOut):
    latest_menu_date: date | None


class NutritionOut(BaseModel):
    """Nutrition for one serving. Values are None when UCLA doesn't list them."""

    serving_size: str | None = None
    calories: float | None = None
    carbs_g: float | None = None
    fat_g: float | None = None
    fiber_g: float | None = None
    sugar_g: float | None = None
    sodium_mg: float | None = None


class MenuItemOut(NutritionOut):
    name: str
    station: str
    is_vegetarian: bool
    is_vegan: bool
    protein_g: float | None
    protein_source: str | None
    tags: list[str]
    allergens: list[str]


class MenuOut(BaseModel):
    hall: HallOut
    date: date
    meals: dict[str, list[MenuItemOut]]


class DishOut(NutritionOut):
    name: str
    station: str
    protein_g: float
    protein_source: str | None
    is_vegan: bool


class MacrosOut(BaseModel):
    calories: float
    protein_g: float
    carbs_g: float
    fat_g: float
    fiber_g: float
    sugar_g: float
    sodium_mg: float
    complete: bool


class CalorieSplitOut(BaseModel):
    protein: float
    carbs: float
    fat: float


class ComboOut(BaseModel):
    total_protein_g: float
    is_vegan: bool
    protein_per_100_kcal: float | None
    macros: MacrosOut
    calorie_split: CalorieSplitOut | None
    dishes: list[DishOut]


class CombosOut(BaseModel):
    hall: HallOut
    date: date
    meal: str
    available_meals: list[str]
    combos: list[ComboOut]


class PlannedDishOut(DishOut):
    servings: float


class PlanTotalsOut(BaseModel):
    calories: float
    protein_g: float
    carbs_g: float
    fat_g: float
    fiber_g: float


class PlannedMealOut(BaseModel):
    meal: str
    hall: HallOut
    dishes: list[PlannedDishOut]
    totals: PlanTotalsOut


class TargetsOut(BaseModel):
    protein_g: float
    calories: float
    carbs_g: float | None
    fat_g: float | None


class PlanOut(BaseModel):
    date: date
    targets: TargetsOut
    meals: list[PlannedMealOut]
    missing_meals: list[str]
    totals: PlanTotalsOut


class SchoolOut(BaseModel):
    slug: str
    name: str
    short_name: str
    email_domains: list[str]
    color: str
    menu_system: str
    hall_count: int


class StartSignInIn(BaseModel):
    email: str
    school: str


class StartSignInOut(BaseModel):
    email: str
    school: str
    expires_in_seconds: int


class VerifyIn(BaseModel):
    email: str
    code: str


class StudentOut(BaseModel):
    email: str
    school: SchoolOut


class SignedInOut(BaseModel):
    token: str
    student: StudentOut
