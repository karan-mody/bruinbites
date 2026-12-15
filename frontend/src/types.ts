// Mirrors the response models in backend/app/schemas.py.

export interface Hall {
  slug: string;
  name: string;
  url: string;
}

export interface Dish {
  name: string;
  station: string;
  protein_g: number;
  is_vegan: boolean;
}

export interface Combo {
  total_protein_g: number;
  is_vegan: boolean;
  dishes: Dish[];
}

export interface CombosResponse {
  hall: Hall;
  date: string;
  meal: string;
  available_meals: string[];
  combos: Combo[];
}

export interface MenuItem {
  name: string;
  station: string;
  is_vegetarian: boolean;
  is_vegan: boolean;
  protein_g: number | null;
  protein_source: string | null;
  tags: string[];
}

export interface MenuResponse {
  hall: Hall;
  date: string;
  meals: Record<string, MenuItem[]>;
}
