export interface Targets {
  protein: number;
  calories: number;
  carbs: number | null;
  fat: number | null;
  meals: string[];
  halls: string[]; // empty = every hall
}

export const PLAN_MEALS = ["breakfast", "lunch", "dinner"];

export const DEFAULT_TARGETS: Targets = {
  protein: 140,
  calories: 2200,
  carbs: null,
  fat: null,
  meals: PLAN_MEALS,
  halls: [],
};

const STORAGE_KEY = "bruinbites.targets";

export function loadTargets(storage: Storage = localStorage): Targets {
  try {
    const saved = JSON.parse(storage.getItem(STORAGE_KEY) ?? "null");
    return saved ? { ...DEFAULT_TARGETS, ...saved } : DEFAULT_TARGETS;
  } catch {
    return DEFAULT_TARGETS;
  }
}

export function saveTargets(targets: Targets, storage: Storage = localStorage): void {
  storage.setItem(STORAGE_KEY, JSON.stringify(targets));
}

/** How close a total is to its target, as a percentage (100 = exactly on target). */
export function percentOf(value: number, target: number): number {
  return Math.round((100 * value) / target);
}
