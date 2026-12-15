export type Diet = "vegetarian" | "vegan" | "any";
export type RankBy = "protein" | "lean";

export interface Preferences {
  diet: Diet;
  avoid: string[]; // allergen keys understood by the API
  exclude: string[]; // words to keep out of dish names and ingredients
  rankBy: RankBy;
  maxCalories: number | null;
}

export const ALLERGENS: { key: string; label: string }[] = [
  { key: "milk", label: "Dairy" },
  { key: "eggs", label: "Eggs" },
  { key: "soy", label: "Soy" },
  { key: "wheat", label: "Wheat" },
  { key: "gluten", label: "Gluten" },
  { key: "peanuts", label: "Peanuts" },
  { key: "tree_nuts", label: "Tree nuts" },
  { key: "sesame", label: "Sesame" },
  { key: "fish", label: "Fish" },
  { key: "shellfish", label: "Shellfish" },
];

export const DEFAULT_PREFERENCES: Preferences = {
  diet: "vegetarian",
  avoid: [],
  exclude: [],
  rankBy: "protein",
  maxCalories: null,
};

const STORAGE_KEY = "bruinbites.preferences";

export function loadPreferences(storage: Storage = localStorage): Preferences {
  try {
    const saved = JSON.parse(storage.getItem(STORAGE_KEY) ?? "null");
    return saved ? { ...DEFAULT_PREFERENCES, ...saved } : DEFAULT_PREFERENCES;
  } catch {
    return DEFAULT_PREFERENCES;
  }
}

export function savePreferences(prefs: Preferences, storage: Storage = localStorage): void {
  storage.setItem(STORAGE_KEY, JSON.stringify(prefs));
}

/** Query parameters the API understands, omitting defaults to keep URLs short. */
export function preferenceParams(prefs: Preferences): Record<string, string | undefined> {
  return {
    diet: prefs.diet,
    avoid: prefs.avoid.length ? prefs.avoid.join(",") : undefined,
    exclude: prefs.exclude.length ? prefs.exclude.join(",") : undefined,
  };
}
