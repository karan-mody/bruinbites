// Mirrors the response models in backend/app/schemas.py.

export interface Hall {
  slug: string;
  name: string;
  url: string;
  kind: "residential" | "takeout";
  school: string; // slug of the school that runs the hall
}

export interface HallSummary extends Hall {
  latest_menu_date: string | null;
  /** The latest menu is sample data from `cli load-sample`, not a real scraped menu. */
  latest_menu_is_demo: boolean;
}

/** Nutrition for one serving. null when the dining hall doesn't list a value. */
export interface Nutrition {
  serving_size: string | null;
  calories: number | null;
  carbs_g: number | null;
  fat_g: number | null;
  fiber_g: number | null;
  sugar_g: number | null;
  sodium_mg: number | null;
}

export interface Dish extends Nutrition {
  name: string;
  station: string;
  protein_g: number;
  protein_source: "nutrition" | "estimate" | null;
  is_vegan: boolean;
}

export interface Macros {
  calories: number;
  protein_g: number;
  carbs_g: number;
  fat_g: number;
  fiber_g: number;
  sugar_g: number;
  sodium_mg: number;
  complete: boolean;
}

export interface CalorieSplit {
  protein: number;
  carbs: number;
  fat: number;
}

export interface Combo {
  total_protein_g: number;
  is_vegan: boolean;
  protein_per_100_kcal: number | null;
  macros: Macros;
  calorie_split: CalorieSplit | null;
  dishes: Dish[];
}

export interface CombosResponse {
  hall: Hall;
  date: string;
  meal: string;
  is_demo: boolean;
  available_meals: string[];
  combos: Combo[];
}

export interface MenuItem extends Nutrition {
  name: string;
  station: string;
  is_vegetarian: boolean;
  is_vegan: boolean;
  protein_g: number | null;
  protein_source: string | null;
  tags: string[];
  allergens: string[];
}

export interface MenuResponse {
  hall: Hall;
  date: string;
  is_demo: boolean;
  meals: Record<string, MenuItem[]>;
}

export interface PlanTotals {
  calories: number;
  protein_g: number;
  carbs_g: number;
  fat_g: number;
  fiber_g: number;
}

export interface PlannedDish extends Dish {
  servings: number;
}

export interface PlannedMeal {
  meal: string;
  hall: Hall;
  dishes: PlannedDish[];
  totals: PlanTotals;
}

export interface PlanResponse {
  date: string;
  is_demo: boolean;
  targets: { protein_g: number; calories: number; carbs_g: number | null; fat_g: number | null };
  meals: PlannedMeal[];
  missing_meals: string[];
  totals: PlanTotals;
}

export interface School {
  slug: string;
  name: string;
  short_name: string;
  email_domains: string[];
  color: string;
  menu_system: string;
  hall_count: number;
}

export interface Goals {
  protein_g: number | null;
  calories: number | null;
  carbs_g: number | null;
  fat_g: number | null;
}

export interface Student {
  email: string;
  school: School;
  goals: Goals;
}

/** A food to log. Nutrition is per serving. */
export interface NewLogEntry {
  date: string;
  meal: string;
  name: string;
  hall: string | null;
  servings: number;
  calories: number;
  protein_g: number;
  carbs_g: number;
  fat_g: number;
  fiber_g: number;
}

export interface LogEntry extends NewLogEntry {
  id: number;
}

export interface DayTotals {
  calories: number;
  protein_g: number;
  carbs_g: number;
  fat_g: number;
  fiber_g: number;
}

export interface LogDay {
  date: string;
  goals: Goals;
  entries: LogEntry[];
  totals: DayTotals;
  on_target: boolean;
}

export interface CalendarDay {
  date: string;
  entries: number;
  totals: DayTotals;
  on_target: boolean;
}

export interface Period {
  start: string;
  end: string;
  days_logged: number;
  days_on_target: number;
  average: DayTotals;
}

export interface CalendarResponse {
  start: string;
  end: string;
  goals: Goals;
  days: CalendarDay[];
  weeks: Period[];
  summary: Period;
  streaks: { current: number; longest: number };
}

export interface SignedIn {
  token: string;
  student: Student;
}

export interface SignInStarted {
  email: string;
  school: string;
  expires_in_seconds: number;
}
