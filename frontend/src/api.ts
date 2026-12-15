import { type Preferences, preferenceParams } from "./preferences";
import type { Targets } from "./targets";
import { loadToken } from "./account";
import type {
  CombosResponse,
  HallSummary,
  MenuResponse,
  PlanResponse,
  School,
  SignedIn,
  SignInStarted,
  Student,
} from "./types";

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

async function request<T>(path: string, params: Params = {}, body?: unknown): Promise<T> {
  const query = new URLSearchParams(
    Object.entries(params).filter((entry): entry is [string, string] => entry[1] !== undefined),
  ).toString();
  const headers: Record<string, string> = {};
  const token = loadToken();
  if (token) headers.Authorization = `Bearer ${token}`;
  if (body !== undefined) headers["Content-Type"] = "application/json";
  const response = await fetch(`${API_BASE}${path}${query ? `?${query}` : ""}`, {
    method: body === undefined ? "GET" : "POST",
    headers,
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (!response.ok) {
    const payload = await response.json().catch(() => ({}));
    const detail = typeof payload.detail === "string" ? payload.detail : undefined;
    throw new ApiError(detail ?? `Request failed (${response.status})`, response.status);
  }
  return (response.status === 204 ? undefined : response.json()) as Promise<T>;
}

const get = <T>(path: string, params: Params = {}) => request<T>(path, params);
const post = <T>(path: string, body: unknown = {}) => request<T>(path, {}, body);

export const api = {
  schools: () => get<School[]>("/api/schools"),
  halls: (school: string) => get<HallSummary[]>("/api/halls", { school }),
  dates: (hall: string) => get<string[]>(`/api/halls/${hall}/dates`),
  combos: (hall: string, prefs: Preferences, date?: string, meal?: string) =>
    get<CombosResponse>(`/api/halls/${hall}/combos`, {
      date,
      meal,
      ...preferenceParams(prefs),
      rank_by: prefs.rankBy,
      max_calories: prefs.maxCalories ? String(prefs.maxCalories) : undefined,
    }),
  plan: (targets: Targets, prefs: Preferences, school: string, date?: string) =>
    get<PlanResponse>("/api/plan", {
      date,
      school,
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
  startSignIn: (email: string, school: string) =>
    post<SignInStarted>("/api/auth/start", { email, school }),
  verify: (email: string, code: string) => post<SignedIn>("/api/auth/verify", { email, code }),
  me: () => get<Student>("/api/me"),
  logout: () => post<void>("/api/auth/logout"),
};
