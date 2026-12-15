import { dish } from "./test/fixtures";
import { entriesFor, isoDate, logMealFor, monthWeeks } from "./tracker";

test("maps menu periods onto log meals", () => {
  expect(logMealFor("breakfast")).toBe("breakfast");
  expect(logMealFor("lunch_dinner")).toBe("lunch");
  expect(logMealFor("late_night")).toBe("snack");
});

test("builds log entries with servings", () => {
  const [entry] = entriesFor([dish()], [1.5], { date: "2027-01-06", meal: "dinner", hall: "de-neve" });
  expect(entry).toMatchObject({
    date: "2027-01-06",
    meal: "dinner",
    hall: "de-neve",
    name: "Grilled Tempeh Skewers",
    servings: 1.5,
    protein_g: 22.5,
    calories: 310,
  });
});

test("month grid runs Monday to Sunday", () => {
  const weeks = monthWeeks(2027, 0); // January 2027 starts on a Friday
  expect(weeks[0][0]).toBe("2026-12-28");
  expect(weeks[0][4]).toBe("2027-01-01");
  expect(weeks.at(-1)!.at(-1)).toBe("2027-01-31");
  expect(weeks.every((w) => w.length === 7)).toBe(true);
  expect(isoDate(new Date(2027, 1, 3))).toBe("2027-02-03");
});
