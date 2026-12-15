import type { Dish, NewLogEntry } from "./types";
import type { Targets } from "./targets";

export const LOG_MEALS = ["breakfast", "lunch", "dinner", "snack"];

// Menu periods mapped onto the four meals of the log.
const LOG_MEAL_FOR: Record<string, string> = {
  breakfast: "breakfast",
  brunch: "lunch",
  lunch: "lunch",
  lunch_dinner: "lunch",
  dinner: "dinner",
  late_night: "snack",
  all_day: "snack",
};

export const logMealFor = (menuPeriod: string) => LOG_MEAL_FOR[menuPeriod] ?? "snack";

/** Log entries for dishes eaten together, each with its own number of servings. */
export function entriesFor(
  dishes: Dish[],
  servings: number[],
  context: { date: string; meal: string; hall: string },
): NewLogEntry[] {
  return dishes.map((dish, i) => ({
    date: context.date,
    meal: logMealFor(context.meal),
    name: dish.name,
    hall: context.hall,
    servings: servings[i] ?? 1,
    calories: dish.calories ?? 0,
    protein_g: dish.protein_g,
    carbs_g: dish.carbs_g ?? 0,
    fat_g: dish.fat_g ?? 0,
    fiber_g: dish.fiber_g ?? 0,
  }));
}

export const goalsFromTargets = (t: Targets) => ({
  protein_g: t.protein,
  calories: t.calories,
  carbs_g: t.carbs,
  fat_g: t.fat,
});

/** "2027-01-06" for a local date. */
export function isoDate(d: Date): string {
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
}

export function parseIsoDate(iso: string): Date {
  const [y, m, d] = iso.split("-").map(Number);
  return new Date(y, m - 1, d);
}

/** The weeks (Monday to Sunday) covering a month, as ISO dates. */
export function monthWeeks(year: number, month: number): string[][] {
  const first = new Date(year, month, 1);
  const start = new Date(year, month, 1 - ((first.getDay() + 6) % 7));
  const last = new Date(year, month + 1, 0);
  const weeks: string[][] = [];
  for (let day = start; day <= last; ) {
    const week: string[] = [];
    for (let i = 0; i < 7; i++) {
      week.push(isoDate(day));
      day = new Date(day.getFullYear(), day.getMonth(), day.getDate() + 1);
    }
    weeks.push(week);
  }
  return weeks;
}
