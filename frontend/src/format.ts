const MEAL_LABELS: Record<string, string> = {
  breakfast: "Breakfast",
  brunch: "Brunch",
  lunch: "Lunch",
  lunch_dinner: "Lunch / Dinner",
  dinner: "Dinner",
  late_night: "Late Night",
  all_day: "All Day",
};

export const mealLabel = (meal: string) => MEAL_LABELS[meal] ?? meal;

export function formatDate(isoDate: string): string {
  // Parse as a local date; new Date("2027-01-06") would be UTC midnight and can shift a day.
  const [year, month, day] = isoDate.split("-").map(Number);
  return new Date(year, month - 1, day).toLocaleDateString("en-US", {
    weekday: "short",
    month: "short",
    day: "numeric",
  });
}

export const grams = (value: number) => `${Math.round(value)}g`;

export const optionalGrams = (value: number | null) => (value === null ? "—" : grams(value));

export const kcal = (value: number | null) => (value === null ? "—" : `${Math.round(value)}`);

export function servingsLabel(servings: number): string {
  return `${servings}×`;
}
