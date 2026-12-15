import type { School } from "./types";

// The session token from email verification, and the school a visitor picked.
const TOKEN_KEY = "bruinbites.token";
const SCHOOL_KEY = "bruinbites.school";
export const DEFAULT_SCHOOL = "ucla";

export const loadToken = (): string | null => localStorage.getItem(TOKEN_KEY);

export function saveToken(token: string | null) {
  if (token) localStorage.setItem(TOKEN_KEY, token);
  else localStorage.removeItem(TOKEN_KEY);
}

export const loadSchool = (): string => localStorage.getItem(SCHOOL_KEY) ?? DEFAULT_SCHOOL;

export const saveSchool = (slug: string) => localStorage.setItem(SCHOOL_KEY, slug);

/** The school whose email domains include this address (subdomains count), if any. */
export function schoolForEmail(email: string, schools: School[]): School | undefined {
  const domain = email.trim().toLowerCase().split("@")[1];
  if (!domain) return undefined;
  return schools.find((s) => s.email_domains.some((d) => domain === d || domain.endsWith(`.${d}`)));
}
