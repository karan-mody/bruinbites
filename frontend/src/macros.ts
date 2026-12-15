import type { CalorieSplit, Dish } from "./types";

// Calories per gram (Atwater factors), same as the backend.
const KCAL_PER_G = { protein: 4, carbs: 4, fat: 9 };

export interface PlateTotals {
  calories: number;
  protein_g: number;
  carbs_g: number;
  fat_g: number;
  fiber_g: number;
  sodium_mg: number;
  /** False when a dish has no nutrition data, so totals only count protein for it. */
  complete: boolean;
  split: CalorieSplit | null;
}

const round1 = (n: number) => Math.round(n * 10) / 10;

/**
 * Totals for a plate where each dish can have a different number of servings,
 * e.g. 2 servings of tofu and half a serving of rice.
 */
export function plateTotals(dishes: Dish[], servings: number[]): PlateTotals {
  const sum = (pick: (d: Dish) => number | null) =>
    round1(dishes.reduce((total, dish, i) => total + (pick(dish) ?? 0) * (servings[i] ?? 1), 0));

  const totals = {
    calories: sum((d) => d.calories),
    protein_g: sum((d) => d.protein_g),
    carbs_g: sum((d) => d.carbs_g),
    fat_g: sum((d) => d.fat_g),
    fiber_g: sum((d) => d.fiber_g),
    sodium_mg: sum((d) => d.sodium_mg),
    complete: dishes.every((d) => d.calories !== null && d.carbs_g !== null && d.fat_g !== null),
  };

  const kcal = {
    protein: totals.protein_g * KCAL_PER_G.protein,
    carbs: totals.carbs_g * KCAL_PER_G.carbs,
    fat: totals.fat_g * KCAL_PER_G.fat,
  };
  const macroKcal = kcal.protein + kcal.carbs + kcal.fat;
  const split =
    totals.complete && macroKcal > 0
      ? {
          protein: round1((100 * kcal.protein) / macroKcal),
          carbs: round1((100 * kcal.carbs) / macroKcal),
          fat: round1((100 * kcal.fat) / macroKcal),
        }
      : null;

  return { ...totals, split };
}

export const SERVING_STEP = 0.5;
export const MIN_SERVINGS = 0.5;
export const MAX_SERVINGS = 4;

export function stepServings(current: number, direction: 1 | -1): number {
  const next = current + direction * SERVING_STEP;
  return Math.min(MAX_SERVINGS, Math.max(MIN_SERVINGS, next));
}
