import { DEFAULT_TARGETS, loadTargets, percentOf, saveTargets } from "./targets";

beforeEach(() => localStorage.clear());

test("defaults and round-trips through localStorage", () => {
  expect(loadTargets()).toEqual(DEFAULT_TARGETS);
  const targets = { ...DEFAULT_TARGETS, protein: 180, halls: ["de-neve"] };
  saveTargets(targets);
  expect(loadTargets()).toEqual(targets);
});

test("percentOf rounds to whole percent", () => {
  expect(percentOf(138, 140)).toBe(99);
  expect(percentOf(2420, 2200)).toBe(110);
});
