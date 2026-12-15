import { type Preferences, preferenceParams } from "./preferences";
import type { Targets } from "./targets";
import type { CombosResponse, HallSummary, MenuResponse, PlanResponse } from "./types";

// Empty in development (Vite proxies /api); set VITE_API_URL to the deployed API in production.
const API_BASE = import.meta.env.VITE_API_URL ?? "";

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message);
  }
}

type Params = Record<string, string | undefined>;

async function get<T>(path: string, params: Params = {}): Promise<T> {
  const query = new URLSearchParams(
    Object.entries(params).filter((entry): entry is [string, string] => entry[1] !== undefined),
  ).toString();
  const response = await fetch(`${API_BASE}${path}${query ? `?${query}` : ""}`);
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    const detail = typeof body.detail === "string" ? body.detail : undefined;
    throw new ApiError(detail ?? `Request failed (${response.status})`, response.status);
  }
  return response.json() as Promise<T>;
}

export const api = {
  halls: () => get<HallSummary[]>("/api/halls"),
  dates: (hall: string) => get<string[]>(`/api/halls/${hall}/dates`),
  combos: (hall: string, prefs: Preferences, date?: string, meal?: string) =>
    get<CombosResponse>(`/api/halls/${hall}/combos`, {
      date,
      meal,
      ...preferenceParams(prefs),
      rank_by: prefs.rankBy,
      max_calories: prefs.maxCalories ? String(prefs.maxCalories) : undefined,
    }),
  plan: (targets: Targets, prefs: Preferences, date?: string) =>
    get<PlanResponse>("/api/plan", {
      date,
      protein: String(targets.protein),
      calories: String(targets.calories),
      carbs: targets.carbs ? String(targets.carbs) : undefined,
      fat: targets.fat ? String(targets.fat) : undefined,
      meals: targets.meals.join(","),
      halls: targets.halls.length ? targets.halls.join(",") : undefined,
      ...preferenceParams(prefs),
    }),
  menu: (hall: string, prefs: Preferences, date?: string) =>
    get<MenuResponse>(`/api/halls/${hall}/menu`, { date, ...preferenceParams(prefs) }),
};
