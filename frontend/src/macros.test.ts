import { plateTotals, stepServings } from "./macros";
import { dish, paneer, tempeh } from "./test/fixtures";

test("adds up macros for one serving of each dish", () => {
  const totals = plateTotals([tempeh, paneer], [1, 1]);
  expect(totals).toMatchObject({ calories: 640, protein_g: 40.3, carbs_g: 32, fat_g: 38.9 });
  expect(totals.complete).toBe(true);
});

test("scales each dish by its own number of servings", () => {
  const totals = plateTotals([tempeh, paneer], [2, 0.5]);
  expect(totals.calories).toBe(310 * 2 + 330 * 0.5);
  expect(totals.protein_g).toBe(53.9);
});

test("calorie split sums to 100%", () => {
  const { split } = plateTotals([tempeh, paneer], [1, 1]);
  expect(split).not.toBeNull();
  expect(split!.protein + split!.carbs + split!.fat).toBeCloseTo(100, 0);
});

test("missing nutrition makes totals partial and hides the split", () => {
  const estimated = dish({ name: "Mystery", calories: null, carbs_g: null, fat_g: null });
  const totals = plateTotals([tempeh, estimated], [1, 1]);
  expect(totals.complete).toBe(false);
  expect(totals.split).toBeNull();
});

test("servings step by half and stay within bounds", () => {
  expect(stepServings(1, 1)).toBe(1.5);
  expect(stepServings(0.5, -1)).toBe(0.5);
  expect(stepServings(4, 1)).toBe(4);
});
