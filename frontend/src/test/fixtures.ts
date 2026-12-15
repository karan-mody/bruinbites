import type { Combo, CombosResponse, Dish, HallSummary, MenuItem, MenuResponse } from "../types";

export const hall: HallSummary = {
  slug: "bruin-plate",
  name: "Bruin Plate",
  url: "https://dining.ucla.edu/bruin-plate/",
  kind: "residential",
  latest_menu_date: "2027-01-06",
};

export const deNeve: HallSummary = {
  slug: "de-neve",
  name: "De Neve",
  url: "https://dining.ucla.edu/de-neve-dining/",
  kind: "residential",
  latest_menu_date: null,
};

export function dish(overrides: Partial<Dish> = {}): Dish {
  return {
    name: "Grilled Tempeh Skewers",
    station: "Simply Grilled",
    protein_g: 22.5,
    protein_source: "nutrition",
    is_vegan: true,
    serving_size: "2 skewers",
    calories: 310,
    carbs_g: 18,
    fat_g: 16.4,
    fiber_g: 6,
    sugar_g: 5.2,
    sodium_mg: 450,
    ...overrides,
  };
}

export const tempeh = dish();
export const paneer = dish({
  name: "Paneer Tikka Salad",
  station: "Farmstand",
  protein_g: 17.8,
  is_vegan: false,
  serving_size: "1 1/2 cup",
  calories: 330,
  carbs_g: 14,
  fat_g: 22.5,
  fiber_g: 3.9,
});
export const pizza = dish({
  name: "Margherita Pizza",
  station: "Stone Fired",
  protein_g: 11.6,
  is_vegan: false,
  serving_size: "1 slice",
  calories: 270,
  carbs_g: 33,
  fat_g: 9.9,
  fiber_g: 1.8,
});

export const combo: Combo = {
  total_protein_g: 51.9,
  is_vegan: false,
  protein_per_100_kcal: 5.7,
  macros: {
    calories: 910,
    protein_g: 51.9,
    carbs_g: 65,
    fat_g: 48.8,
    fiber_g: 11.7,
    sugar_g: 0,
    sodium_mg: 0,
    complete: true,
  },
  calorie_split: { protein: 23.1, carbs: 28.9, fat: 48.9 },
  dishes: [tempeh, paneer, pizza],
};

export const combos: CombosResponse = {
  hall,
  date: "2027-01-06",
  meal: "dinner",
  available_meals: ["lunch", "dinner"],
  combos: [combo],
};

function menuItem(d: Dish): MenuItem {
  return { ...d, is_vegetarian: true, tags: [], allergens: [] };
}

export const menu: MenuResponse = {
  hall,
  date: "2027-01-06",
  meals: {
    dinner: [
      menuItem(dish({ name: "Brown Rice", station: "Harvest", protein_g: 3.8, calories: 165 })),
      menuItem(tempeh),
    ],
  },
};
