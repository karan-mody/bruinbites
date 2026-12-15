import type { CombosResponse, Hall, MenuResponse } from "./types";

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

async function get<T>(path: string, params: Record<string, string | undefined> = {}): Promise<T> {
  const query = new URLSearchParams(
    Object.entries(params).filter((entry): entry is [string, string] => entry[1] !== undefined),
  ).toString();
  const response = await fetch(`${API_BASE}${path}${query ? `?${query}` : ""}`);
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new ApiError(body.detail ?? `Request failed (${response.status})`, response.status);
  }
  return response.json() as Promise<T>;
}

export const api = {
  halls: () => get<Hall[]>("/api/halls"),
  dates: (hall: string) => get<string[]>(`/api/halls/${hall}/dates`),
  combos: (hall: string, date?: string, meal?: string) =>
    get<CombosResponse>(`/api/halls/${hall}/combos`, { date, meal }),
  menu: (hall: string, date?: string) =>
    get<MenuResponse>(`/api/halls/${hall}/menu`, { date, vegetarian: "true" }),
};
