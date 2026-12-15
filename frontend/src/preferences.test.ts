import {
  DEFAULT_PREFERENCES,
  loadPreferences,
  preferenceParams,
  savePreferences,
} from "./preferences";

beforeEach(() => localStorage.clear());

test("defaults to vegetarian with no filters", () => {
  expect(loadPreferences()).toEqual(DEFAULT_PREFERENCES);
});

test("round-trips through localStorage", () => {
  const prefs = { ...DEFAULT_PREFERENCES, diet: "vegan" as const, avoid: ["soy"] };
  savePreferences(prefs);
  expect(loadPreferences()).toEqual(prefs);
});

test("ignores corrupted saved preferences", () => {
  localStorage.setItem("bruinbites.preferences", "{not json");
  expect(loadPreferences()).toEqual(DEFAULT_PREFERENCES);
});

test("builds API params, omitting empty lists", () => {
  expect(preferenceParams(DEFAULT_PREFERENCES)).toEqual({
    diet: "vegetarian",
    avoid: undefined,
    exclude: undefined,
  });
  expect(
    preferenceParams({ ...DEFAULT_PREFERENCES, avoid: ["milk", "soy"], exclude: ["mushroom"] }),
  ).toMatchObject({ avoid: "milk,soy", exclude: "mushroom" });
});
